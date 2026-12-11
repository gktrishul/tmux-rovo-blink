PYTHON ?= python3
PLUGIN := tmux-rovo-blink
ARCHIVE := dist/$(PLUGIN).zip
RELEASE_FILES := LICENSE README.md rovo-blink.conf rovo-blink.tmux notify.sh scripts/notify.sh scripts/inbox.sh scripts/rovo-blink-core.conf

.PHONY: all test zip
all: zip

test:
	sh -n rovo-blink.tmux
	sh -n notify.sh
	sh -n scripts/notify.sh
	sh -n scripts/inbox.sh
	$(PYTHON) tests/test_plugin.py

zip: test
	@mkdir -p dist
	@set -e; tmp="$(ARCHIVE).tmp.zip"; \
	  trap 'rm -f "$$tmp"' 0; \
	  rm -f "$$tmp"; \
	  $(PYTHON) -c 'import sys, zipfile; out, prefix, *files = sys.argv[1:]; z = zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED); [z.write(f, prefix + "/" + f) for f in files]; z.close()' "$$tmp" "$(PLUGIN)" $(RELEASE_FILES); \
	  $(PYTHON) -m zipfile -t "$$tmp"; \
	  mv "$$tmp" "$(ARCHIVE)"
	@echo "Built $(ARCHIVE)"
