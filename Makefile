# Drop-Monitor - developer commands
#
# Everything runs from the source tree; nothing is installed system-wide
# unless you explicitly ask for it (`make install`, `make package`).

PYTHON ?= python3
export PYTHONPATH := $(CURDIR)/src$(if $(PYTHONPATH),:$(PYTHONPATH))

.DEFAULT_GOAL := help
.PHONY: help run dev test lint typecheck clean install install-deps uninstall dist package

help: ## Show this help
	@grep -hE '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) \
		| awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-14s\033[0m %s\n", $$1, $$2}'

run: ## Start the panel from source (legacy Python)
	$(PYTHON) -m sysmon_panel

core-test: ## Run Rust core tests
	cargo test -p drop-core

core-dump: ## Print a JSON sensor snapshot from Rust core
	cargo run -p drop-core --bin drop-dump

ui-gtk: ## Build/run GTK4 Rust UI (needs libgtk-4-dev)
	cargo run -p drop-monitor-gtk

dev: ## Start the panel with debug logging + log tail
	./scripts/dev.sh

test: ## Run the unit tests
	$(PYTHON) -m pytest

lint: ## Lint with ruff (pip install ruff)
	$(PYTHON) -m ruff check src tests

typecheck: ## Type-check with pyright (pip install pyright)
	$(PYTHON) -m pyright

install-deps: ## Install distro packages needed to run the panel
	./scripts/install.sh --deps-only

install: ## Install desktop launcher (user scope)
	./scripts/install.sh --no-deps

uninstall: ## Remove launcher/autostart entries and the pip package
	./scripts/install.sh --uninstall

dist: ## Build sdist + wheel into dist/
	$(PYTHON) -m build

package: dist ## Alias for `make dist`

clean: ## Remove build artifacts and caches
	rm -rf build dist .pytest_cache .ruff_cache .mypy_cache
	find . -name '__pycache__' -type d -prune -exec rm -rf {} +
