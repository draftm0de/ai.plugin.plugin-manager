"""End-to-end creation/configuration using fictional repositories and isolated hosts."""

from pathlib import Path

from tests.support.workflow_fixture import WorkflowFixture

ROOT = next(p for p in Path(__file__).resolve().parents if (p / "Makefile").is_file())


class IntegrationWorkflowTestsFixture(WorkflowFixture):
    pass
