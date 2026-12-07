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

    def hook(self, pane, event):
        env = dict(self.env, TMUX=f'{self.socket},0,0', TMUX_PANE=pane)
        subprocess.run(['sh', str(PLUGIN / 'notify.sh'), event], env=env,
                       check=True, timeout=5)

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

    def test_click_acknowledgement(self):
        master, slave = pty.openpty()
        self.addCleanup(os.close, master)
        try:
            fcntl.ioctl(slave, termios.TIOCSWINSZ, struct.pack('HHHH', 24, 80, 0, 0))
            client = subprocess.Popen(self.server + ['attach', '-t', 'blink'],
                                      stdin=slave, stdout=slave, stderr=slave, env=self.env)
        finally:
            os.close(slave)
        self.addCleanup(self.close_client, client)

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

        output = b''
        deadline = time.monotonic() + 5
        while b'1:second' not in output and time.monotonic() < deadline:
            if select.select([master], [], [], .1)[0]:
                output += os.read(master, 65536)
        self.assertIn(b'1:second', output, 'tmux client did not draw the tab bar')
        for pane in (self.first, self.split, self.second):
            self.hook(pane, 'done')
        click(3, 3)  # first pane body
        wait_for_states(['', 'done', 'done'])
        click(12, 24)  # second tab
        wait_for_states(['', 'done', ''])
        self.assertEqual(self.tmux('display', '-pt', 'blink', '#{window_name}'), 'second')
        self.hook(self.first, 'waiting')
        click(3, 24)  # first tab clears both panes
        wait_for_states(['', '', ''])
        self.assertEqual(self.tmux('display', '-pt', 'blink', '#{window_name}'), 'first')
        self.hook(self.split, 'waiting')
        click(3, 23)  # bottom title of the split pane
        wait_for_states(['', '', ''])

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
