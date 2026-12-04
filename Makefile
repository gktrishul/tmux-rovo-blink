PYTHON ?= python3
PLUGIN := tmux-rovo-blink
ARCHIVE := dist/$(PLUGIN).zip
RELEASE_FILES := README.md rovo-blink.conf rovo-blink-core.conf rovo-blink.tmux notify.sh

.PHONY: all test zip
all: zip

test:
	sh -n rovo-blink.tmux
	sh -n notify.sh
	$(PYTHON) test_plugin.py

zip: test
	@mkdir -p dist
	@set -e; tmp="$(ARCHIVE).tmp.zip"; \
	  trap 'rm -f "$$tmp"' 0; \
	  rm -f "$$tmp"; \
	  $(PYTHON) -c 'import sys, zipfile; out, prefix, *files = sys.argv[1:]; z = zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED); [z.write(f, prefix + "/" + f) for f in files]; z.close()' "$$tmp" "$(PLUGIN)" $(RELEASE_FILES); \
	  $(PYTHON) -m zipfile -t "$$tmp"; \
	  mv "$$tmp" "$(ARCHIVE)"
	@echo "Built $(ARCHIVE)"
