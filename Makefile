PY ?= python3
SKILL_DIR ?= $(HOME)/.cc-switch/skills/insight-distiller

.PHONY: verify test arch example install drift

verify: arch test example

arch:
	$(PY) scripts/arch_check.py

test:
	$(PY) -m unittest discover -s tests -v

example:
	$(PY) scripts/check_report.py examples/example-report.md --strict

drift:
	$(PY) scripts/check_install_drift.py --target "$(SKILL_DIR)"

install:
	@test -d "$(SKILL_DIR)" || mkdir -p "$(SKILL_DIR)"
	@tmp=$$(mktemp); \
	$(PY) scripts/check_install_drift.py --print-excludes > "$$tmp"; \
	rsync -a --delete --exclude-from="$$tmp" ./ "$(SKILL_DIR)/"; \
	status=$$?; rm -f "$$tmp"; exit $$status
	@echo "已安装到 $(SKILL_DIR)"
