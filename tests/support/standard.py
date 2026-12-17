"""The communication standard as the tests see it: its source and copy, and the decision whether a SKILL.md refers to it.

The decision is the function of the skill helper itself (`refers_to_standard` in skills/skill/scripts/skill.py), so
that the contract tests and the helper cannot differ."""

from tests.support.workflow_fixture import ROOT, load

STANDARD = "skills/_shared/references/style.md"
SOURCE = ROOT / STANDARD
COPY = ROOT / "skills/setup/templates/sync" / STANDARD
TOKEN = "../_shared/references/style.md"

skill_script = load(ROOT / "skills/skill/scripts/skill.py", "skill_for_standard")
refers_to_standard = skill_script.refers_to_standard
with_standard_line = skill_script.with_standard_line

# The list item the command inserts: the line of the template of a new skill, without its bullet.
ITEM = "`../_shared/references/style.md` for how this plugin talks with its user."
