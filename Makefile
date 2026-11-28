PY ?= python3
SKILL_DIR ?= $(HOME)/.cc-switch/skills/insight-distiller

.PHONY: verify test arch example install

verify: arch test example

arch:
	$(PY) scripts/arch_check.py

test:
	$(PY) -m unittest discover -s tests -v

example:
	$(PY) scripts/check_report.py examples/example-report.md --strict

install:
	@test -d "$(SKILL_DIR)" || mkdir -p "$(SKILL_DIR)"
	rsync -a --delete \
		--exclude '.git' --exclude 'tests' --exclude 'docs' \
		--exclude '.github' --exclude '__pycache__' \
		./ "$(SKILL_DIR)/"
	@echo "已安装到 $(SKILL_DIR)"
