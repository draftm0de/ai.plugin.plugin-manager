# engine-pin: version=2 hash=8e24c5f20d617437b187a1e9cb9e5a9ba6bdabcca58126f82f6555fc516ec852
# Interface of coding-agent to the central engine; every target only calls Python.
# The engine lies where .plugins/coding-agent/local.json says; coding-agent setup writes it.
# case=<id>, jobs=<n> and progress=<0|1> are passed on as given and validated by the engine.
# check first runs the layout check as its own step (layout-coding-agent); it only reports and never fails make.
# Values reach the shell only as exported variables inside double quotes, never as text of the recipe.
# PYTHON and RUFF (make variables or environment) name other tools than the .venv of the repository.
BOOTSTRAP_PYTHON ?= python3
export CODING_AGENT_ROOT := $(CURDIR)
export CODING_AGENT_CASE := $(case)
export CODING_AGENT_JOBS := $(jobs)
export CODING_AGENT_PROGRESS := $(progress)
coding_agent_folder = "$$CODING_AGENT_ROOT"/.plugins/coding-agent
coding_agent_engine = $(BOOTSTRAP_PYTHON) -c 'import json,os,sys;exec("try:\n e=json.load(open(sys.argv[1]))[\"engine\"]\n g=os.path.join(e,\"skills/_shared/scripts/runner/gate_cli.py\")\n assert os.path.isfile(g)\nexcept Exception:\n print(sys.argv[2],file=sys.stderr)\n sys.exit(2)\nos.execv(sys.executable,[sys.executable,\"-B\",g,*sys.argv[3:]])")' $(coding_agent_folder)/local.json 'BLOCKED: engine not found; run coding-agent setup (/coding-agent:setup or $$coding-agent:setup)'
coding_agent_arguments = --root "$$CODING_AGENT_ROOT" --make-mk $(coding_agent_folder)/make.mk $(if $(case),--case="$$CODING_AGENT_CASE") $(if $(jobs),--jobs="$$CODING_AGENT_JOBS") $(if $(progress),--progress="$$CODING_AGENT_PROGRESS")
.PHONY: local-setup test test-unit test-integration test-contracts test-coding-agent check check-coding-agent layout-coding-agent engine-pin
local-setup:
	@$(coding_agent_engine) local-setup $(coding_agent_arguments)
test: test-coding-agent
test-coding-agent:
	@$(coding_agent_engine) run --kind test $(coding_agent_arguments)
test-unit test-integration test-contracts:
	@$(coding_agent_engine) run --kind $(patsubst test-%,%,$@) $(coding_agent_arguments)
check: check-coding-agent
layout-coding-agent:
	-@$(coding_agent_engine) layout $(coding_agent_arguments)
check-coding-agent: layout-coding-agent
	@$(coding_agent_engine) gate $(coding_agent_arguments)
engine-pin:
	@$(coding_agent_engine) engine-pin $(coding_agent_arguments)
