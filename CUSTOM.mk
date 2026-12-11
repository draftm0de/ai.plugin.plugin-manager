# Own targets of the Manager; the Makefile includes this file.
CASE ?=
BEHAVIOR_OUTPUT ?=
OUTPUT ?=
LANGUAGES ?=
DEFAULT_LANGUAGE ?=
TITLE ?=

.PHONY: test-native test-behavior-skills scaffold sync-templates
# setup rolls out a copy of the modules in skills/_plugins/plugin-manager. Edit the original, then run this; a test fails when the copy differs.
MODULES := skills/_plugins/plugin-manager
MODULES_COPY := skills/setup/templates/sync/$(MODULES)
sync-templates:
	rm -rf $(MODULES_COPY)
	set -e; for module in messages ensure; do \
		mkdir -p $(MODULES_COPY)/$$module/texts; \
		cp $(MODULES)/$$module/*.py $(MODULES)/$$module/README.md $(MODULES_COPY)/$$module/; \
		cp $(MODULES)/$$module/texts/*.json $(MODULES_COPY)/$$module/texts/; \
	done
test-native:
	$(PYTHON) -B scripts/run_tests.py --kind native $(if $(TEST_GROUP),--group "$(TEST_GROUP)",)
test-behavior-skills:
	$(PYTHON) -B tests/behavior/run_skills.py --cli "$(CLI)" $(if $(CASE),--case "$(CASE)",) $(if $(BEHAVIOR_OUTPUT),--output-dir "$(BEHAVIOR_OUTPUT)",)
scaffold:
	@test -n "$(OUTPUT)" || (echo "OUTPUT is required" >&2; exit 2)
	$(PYTHON) -B skills/_shared/scripts/documentation.py scaffold --source "$(SOURCE)" --output "$(OUTPUT)" $(if $(TITLE),--title "$(TITLE)",) $(if $(LANGUAGES),--languages $(LANGUAGES),) $(if $(DEFAULT_LANGUAGE),--default-language $(DEFAULT_LANGUAGE),)
