"""Integration tests against a private tmux server and a real PTY client."""

import fcntl
import os
from pathlib import Path
import pty
import select
import struct
import subprocess
import tempfile
import termios
import time
import unittest

PLUGIN = Path(__file__).resolve().parents[1]
THEME = '#[fg=white,bg=blue] PANE #P: #T'
WAITING_STYLE = 'fg=black,bg=yellow,bold'
DONE_STYLE = 'fg=white,bg=green,bold'


class PluginTest(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory(prefix='tmp_rovo_', dir=PLUGIN)
        self.addCleanup(directory.cleanup)
        self.socket = str(Path(directory.name) / 's')
        self.env = dict(os.environ, TERM='xterm-256color')
        for name in ('TMUX', 'TMUX_PANE'):
            self.env.pop(name, None)
        self.server = ['tmux', '-S', self.socket]
        self.addCleanup(self.stop_server)
        self.tmux('-f', '/dev/null', 'new-session', '-d', '-x', '80', '-y', '24',
                  '-s', 'blink', '-n', 'first', 'sleep 60')
        self.first = self.tmux('display', '-pt', 'blink:first', '#{pane_id}')
        self.split = self.tmux('split-window', '-d', '-P', '-F', '#{pane_id}',
                               '-t', 'blink:first', 'sleep 60')
        self.second = self.tmux('new-window', '-d', '-P', '-F', '#{pane_id}',
                                '-t', 'blink', '-n', 'second', 'sleep 60')
        self.tmux('set', '-g', 'mouse', 'on')
        self.tmux('set', '-gw', 'pane-border-status', 'bottom')
        self.tmux('set', '-g', 'status-left', '')
        self.tmux('set', '-g', 'status-right', '')
        self.tmux('run-shell', f'"{PLUGIN / "rovo-blink.tmux"}"')
        self.assertEqual(self.tmux('show', '-gv', '@rovo_blink_loaded'), '1')

    def stop_server(self):
        subprocess.run(self.server + ['kill-server'], env=self.env, timeout=5,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def tmux(self, *args):
        return subprocess.check_output(self.server + list(args), env=self.env,
                                       text=True, timeout=5).strip()

    def hook(self, pane, event, *args):
        env = dict(self.env, TMUX=f'{self.socket},0,0', TMUX_PANE=pane)
        subprocess.run(['sh', str(PLUGIN / 'notify.sh'), event, *args], env=env,
                       check=True, timeout=5)

    def test_title_targets_origin_without_clearing_alert(self):
        self.tmux('set', '-g', '@rovo-blink-sync-titles', 'off')
        self.hook(self.second, 'waiting')
        pane_title = self.tmux('display', '-pt', self.second, '#{pane_title}')
        title = '- Rovo: café #{window_name} #(false) ##;'
        self.hook(self.second, 'title', title)
        self.assertEqual(self.tmux('display', '-pt', self.second, '#{pane_title}'), pane_title)
        self.assertEqual(self.tmux('display', '-pt', self.second, '#{window_name}'), title)
        self.assertEqual(self.tmux('display', '-pt', self.first, '#{window_name}'), 'first')
        self.assertEqual(self.states(), ['', '', 'waiting'])
        self.hook(self.second, 'title', '\t\n')
        self.assertEqual(self.tmux('display', '-pt', self.second, '#{window_name}'), title)
        self.hook(self.second, 'title', 'Follow-up\nchat')
        self.assertEqual(self.tmux('display', '-pt', self.second, '#{pane_title}'), pane_title)
        self.assertEqual(self.tmux('display', '-pt', self.second, '#{window_name}'), 'Follow-up chat')

    def test_native_title_changes_only_rename_the_target_tab_when_unsplit(self):
        for pane in (self.second, self.split):
            self.tmux('respawn-pane', '-k', '-t', pane, '/bin/sh')

        def publish(pane, title, display_title=None):
            self.tmux('send-keys', '-t', pane, '-l', f"printf '\\033]0;{title}\\007'")
            self.tmux('send-keys', '-t', pane, 'Enter')
            expected = display_title if display_title is not None else title
            deadline = time.monotonic() + 4
            while time.monotonic() < deadline:
                if self.tmux('display', '-pt', pane, '#{pane_title}') == expected:
                    break
                time.sleep(.05)
            self.assertEqual(self.tmux('display', '-pt', pane, '#{pane_title}'), expected)
            # The synchronous hook may still be running when the pane changes.
            self.tmux('run-shell', 'true')

        option = '@rovo-blink-sync-titles'
        self.assertEqual(self.tmux('show', '-gv', option), 'on')
        self.tmux('set', '-g', option, 'off')
        self.tmux('run-shell', f'"{PLUGIN / "rovo-blink.tmux"}"')
        self.assertEqual(self.tmux('show', '-gv', option), 'off')
        publish(self.second, 'Rovo: Disabled chat')
        self.assertEqual(self.tmux('display', '-pt', self.second, '#{window_name}'), 'second')
        publish(self.split, 'Rovo: Disabled split chat')
        self.assertEqual(self.tmux('display', '-pt', self.split, '#{window_name}'), 'first')
        self.tmux('set', '-g', option, 'on')
        publish(self.second, 'Unrelated terminal title')
        self.assertEqual(self.tmux('display', '-pt', self.second, '#{window_name}'), 'second')
        self.hook(self.second, 'waiting')
        for title in ('First chat', 'Renamed #{window_name};'):
            publish(self.second, f'Rovo: {title}')
            deadline = time.monotonic() + 4
            while time.monotonic() < deadline:
                if self.tmux('display', '-pt', self.second, '#{window_name}') == title:
                    break
                time.sleep(.05)
            self.assertEqual(self.tmux('display', '-pt', self.second, '#{window_name}'), title)
        other_title = self.tmux('display', '-pt', self.first, '#{pane_title}')
        publish(self.split, 'Rovo: Split chat', 'Split chat')
        self.assertEqual(self.tmux('display', '-pt', self.split, '#{window_name}'), 'first')
        self.assertEqual(self.tmux('display', '-pt', self.first, '#{pane_title}'), other_title)
        self.assertEqual(self.states(), ['', '', 'waiting'])

    def test_title_leaves_split_window_name_unchanged(self):
        other_title = self.tmux('display', '-pt', self.first, '#{pane_title}')
        self.hook(self.split, 'title', 'Split chat')
        self.assertEqual(self.tmux('display', '-pt', self.split, '#{pane_title}'), 'Split chat')
        self.assertEqual(self.tmux('display', '-pt', self.first, '#{pane_title}'), other_title)
        self.assertEqual(self.tmux('display', '-pt', self.split, '#{window_name}'), 'first')

    def states(self):
        return [self.tmux('show', '-pqv', '-t', p, '@rovo_blink_state')
                for p in (self.first, self.split, self.second)]

    def test_formats_and_hook_state(self):
        self.tmux('set', '-gw', 'pane-border-format', THEME)
        for _ in range(2):
            self.tmux('run-shell', f'"{PLUGIN / "rovo-blink.tmux"}"')
        self.assertEqual(self.tmux('show', '-gv', '@rovo_blink_pane_format'), THEME)
        self.hook(self.first, 'waiting')
        self.hook(self.second, 'done')
        self.assertEqual(self.states(), ['waiting', '', 'done'])
        self.check_phases(custom=False)
        self.tmux('set', '-g', '@rovo-blink-waiting-style', WAITING_STYLE)
        self.tmux('set', '-g', '@rovo-blink-done-style', DONE_STYLE)
        self.hook(self.split, 'done')
        self.assertEqual(self.tmux('display', '-pt', self.split, '#{E:@rovo_blink_pane_style}'), DONE_STYLE)
        self.assertEqual(self.tmux('display', '-pt', self.split, '#{E:@rovo_blink_tab_style}'), WAITING_STYLE)
        self.check_phases(custom=True)
        self.hook(self.first, 'clear')
        self.assertEqual(self.tmux('display', '-pt', self.split, '#{E:@rovo_blink_tab_style}'), DONE_STYLE)
        self.hook(self.split, 'clear')
        self.assertEqual(self.states(), ['', '', 'done'])
        subprocess.run(['sh', str(PLUGIN / 'notify.sh'), 'done'], env=self.env,
                       check=True, timeout=5)
        self.assertEqual(self.states(), ['', '', 'done'])

    def test_user_styles_survive_loading_and_reload(self):
        waiting = '@rovo-blink-waiting-style'
        done = '@rovo-blink-done-style'
        self.assertEqual(self.tmux('show', '-gv', waiting), 'reverse')
        self.assertEqual(self.tmux('show', '-gv', done), 'reverse')
        self.tmux('set', '-gu', done)
        self.tmux('set', '-g', waiting, WAITING_STYLE)
        for _ in range(2):
            self.tmux('run-shell', f'"{PLUGIN / "rovo-blink.tmux"}"')
            self.assertEqual(self.tmux('show', '-gv', waiting), WAITING_STYLE)
            self.assertEqual(self.tmux('show', '-gv', done), 'reverse')

    def check_phases(self, custom):
        waiting_label = f'#[{WAITING_STYLE}]' if custom else '#[reverse]'
        done_label = f'#[{DONE_STYLE}]' if custom else '#[reverse]'
        elapsed = time.monotonic() + 4
        phases = set()
        while time.monotonic() < elapsed and len(phases) < 2:
            stamp, pane, tabs = self.tmux(
                'display', '-pt', self.first,
                '%S~#{E:pane-border-format}~'
                '#{W:#{E:window-status-format}|,#{E:window-status-current-format}|}',
            ).split('~')
            phase = int(stamp) % 2
            phases.add(phase)
            if phase == 0:
                self.assertTrue(pane.startswith(waiting_label), pane)
                if custom:
                    self.assertEqual(tabs.count(waiting_label), 1, tabs)
                    self.assertEqual(tabs.count(done_label), 1, tabs)
                    self.assertNotIn('bg=blue', pane)
                else:
                    self.assertEqual(tabs.count(waiting_label), 2, tabs)
            else:
                self.assertTrue(pane.startswith('#[fg=white,bg=blue]'), pane)
                self.assertNotIn(waiting_label, tabs)
                self.assertNotIn(done_label, tabs)
            time.sleep(.1)
        self.assertEqual(phases, {0, 1})

    def attach_client(self, height=24):
        master, slave = pty.openpty()
        self.addCleanup(os.close, master)
        try:
            fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack('HHHH', height, 80, 0, 0))
            client = subprocess.Popen(self.server + ['attach', '-t', 'blink'],
                                      stdin=slave, stdout=slave, stderr=slave, env=self.env)
        finally:
            os.close(slave)
        self.addCleanup(self.close_client, client)
        self.read_client_until(master, b'1:second')
        return master

    def read_client_until(self, master, marker):
        output = b''
        deadline = time.monotonic() + 4
        while marker not in output and time.monotonic() < deadline:
            if select.select([master], [], [], .08)[0]:
                output += os.read(master, 65536)
        self.assertIn(marker, output)
        return output

    def wait_for(self, master, check, expected):
        deadline = time.monotonic() + 4
        while time.monotonic() < deadline:
            if check() == expected:
                return
            if select.select([master], [], [], .08)[0]:
                os.read(master, 65536)
        self.assertEqual(check(), expected)

    def test_inbox_and_next_across_sessions(self):
        master = self.attach_client()
        remote = self.tmux('new-session', '-d', '-P', '-F', '#{pane_id}',
                           '-s', 'remote', '-n', 'remote-chat', 'sleep 60')
        self.tmux('link-window', '-s', 'blink:first', '-t', 'remote:2')
        self.hook(self.first, 'done')
        self.hook(remote, 'waiting')
        self.hook(self.second, 'waiting')

        def active():
            return self.tmux('list-clients', '-F', '#{pane_id}')

        def state(pane):
            return self.tmux('show', '-pqv', '-t', pane, '@rovo_blink_state')

        for pane, expected in ((remote, 'waiting-seen'), (self.second, 'waiting-seen'),
                               (self.first, '')):
            os.write(master, b'\x02\x1br')
            self.wait_for(master, active, pane)
            self.wait_for(master, lambda: state(pane), expected)

        self.hook(self.first, 'done')
        os.write(master, b'\x02R')
        output = self.read_client_until(master, b'Unread reply')
        self.assertEqual(output.count(b'Unread reply'), 1)
        self.assertIn(b'Approval requested (seen)', output)
        os.write(master, b'\r')
        self.wait_for(master, active, remote)
        self.assertEqual(state(remote), 'waiting-seen')
        self.hook(remote, 'done')
        self.assertEqual(state(remote), 'done')
        self.hook(remote, 'clear')
        self.assertEqual(state(remote), '')

    def test_inbox_paginates_and_closed_pane_is_safe(self):
        master = self.attach_client(height=9)
        remote = self.tmux('new-session', '-d', '-P', '-F', '#{pane_id}',
                           '-s', 'remote', 'sleep 60')
        extra = self.tmux('new-window', '-d', '-P', '-F', '#{pane_id}',
                          '-t', 'remote', 'sleep 60')
        for pane in (self.first, self.split, self.second, remote, extra):
            self.hook(pane, 'waiting')
        os.write(master, b'\x02R')
        self.read_client_until(master, b'Next page')
        os.write(master, b'n')
        self.read_client_until(master, b'Previous page')
        self.tmux('kill-pane', '-t', extra)
        os.write(master, b'\x1bOB\r')  # Down from Previous page, then Enter
        self.wait_for(master, lambda: self.tmux('list-clients', '-F', '#{pane_id}'), self.first)
        os.write(master, b'\x02R')
        self.read_client_until(master, b'Rovo inbox (1/1)')

    def test_opt_in_badge_counts_unique_panes_and_seen_approvals(self):
        fmt = '#{E:@rovo-blink-badge}'
        self.assertEqual(self.tmux('show', '-gv', 'status-right'), '')
        env = dict(self.env, TMUX=f'{self.socket},0,0')
        inbox = ['sh', str(PLUGIN / 'scripts/inbox.sh')]
        self.assertEqual(subprocess.check_output(inbox + ['badge'], env=env), b'')
        self.tmux('new-session', '-d', '-s', 'remote', 'sleep 60')
        self.tmux('link-window', '-s', 'blink:first', '-t', 'remote:2')
        self.hook(self.first, 'waiting')
        subprocess.run(inbox + ['ack-window', 'blink:first'], env=env, check=True, timeout=5)
        self.hook(self.second, 'done')
        self.tmux('set', '-g', 'status-right', fmt)
        master = self.attach_client()
        self.read_client_until(master, 'Rovo: 1 approval · 1 unread'.encode())
        self.hook(self.second, 'clear')
        self.assertEqual(subprocess.check_output(inbox + ['badge'], env=env), b'Rovo: 1 approval\n')
        self.hook(self.first, 'clear')
        self.assertEqual(subprocess.check_output(inbox + ['badge'], env=env), b'')

    def test_steady_alerts_restore_and_respect_theme_interval(self):
        loader = f'"{PLUGIN / "rovo-blink.tmux"}"'
        self.tmux('set', '-g', 'status-interval', '0')
        self.tmux('run-shell', loader)
        self.assertEqual(self.tmux('show', '-gv', 'status-interval'), '1')
        self.tmux('set', '-g', '@rovo-blink-alert-mode', 'steady')
        self.tmux('run-shell', loader)
        self.assertEqual(self.tmux('show', '-gv', 'status-interval'), '0')
        self.tmux('set', '-g', 'status-interval', '9')
        self.tmux('run-shell', loader)
        self.assertEqual(self.tmux('show', '-gv', 'status-interval'), '9')
        self.hook(self.second, 'waiting')
        fmt = '#{E:window-status-format}'
        self.assertIn('#[reverse]', self.tmux('display', '-pt', self.second, fmt))
        self.hook(self.second, 'clear')
        self.assertNotIn('#[reverse]', self.tmux('display', '-pt', self.second, fmt))

    def test_existing_prefix_binding_is_not_overwritten(self):
        self.tmux('unbind-key', '-T', 'prefix', 'R')
        self.tmux('bind-key', '-T', 'prefix', 'R', 'display-message', 'custom-binding')
        self.tmux('run-shell', f'"{PLUGIN / "rovo-blink.tmux"}"')
        self.assertIn('custom-binding', self.tmux('list-keys', '-T', 'prefix'))

    def test_click_acknowledgement(self):
        master = self.attach_client()
        last_click = 0.0

        def click(x, y):
            nonlocal last_click
            # These are distinct clicks, not tmux double/triple-click gestures.
            time.sleep(max(0, .6 - (time.monotonic() - last_click)))
            last_click = time.monotonic()
            os.write(master, f'\x1b[<0;{x};{y}M\x1b[<0;{x};{y}m'.encode())

        def wait_for_states(expected):
            deadline = time.monotonic() + 4
            while time.monotonic() < deadline:
                if self.states() == expected:
                    return
                if select.select([master], [], [], .08)[0]:
                    os.read(master, 65536)
            self.assertEqual(self.states(), expected)

        for pane in (self.first, self.split, self.second):
            self.hook(pane, 'done')
        click(3, 3)  # first pane body
        wait_for_states(['', 'done', 'done'])
        click(12, 24)  # second tab
        wait_for_states(['', 'done', ''])
        self.assertEqual(self.tmux('display', '-pt', 'blink', '#{window_name}'), 'second')
        self.hook(self.first, 'waiting')
        click(3, 24)  # first tab acknowledges both panes
        wait_for_states(['waiting-seen', '', ''])
        self.assertEqual(self.tmux('display', '-pt', 'blink', '#{window_name}'), 'first')
        self.hook(self.split, 'waiting')
        click(3, 23)  # bottom title of the split pane
        wait_for_states(['waiting-seen', 'waiting-seen', ''])
        self.assertEqual(self.tmux('display', '-pt', self.split, '#{E:@rovo_blink_tab_style}'), '')

    @staticmethod
    def close_client(client):
        if client.poll() is None:
            client.terminate()
            try:
                client.wait(timeout=5)
            except subprocess.TimeoutExpired:
                client.kill()
                client.wait(timeout=5)


if __name__ == '__main__':
    unittest.main(verbosity=2)
