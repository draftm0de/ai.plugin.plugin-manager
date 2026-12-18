# skills

Describes the five skills as their own instruction files state them. Whether helper scripts behind them behave exactly so was not read.

- status: approved

<a id="setup-flows"></a>
## setup chooses its flow by the folder

- status: approved
- realised: yes
- evidence: skills/setup/SKILL.md; skills/setup/flows/existing.md; tests/contracts/test_handover_communication_standard.py

setup follows the flow existing for a folder with plugin.json, marketplace for a folder with marketplace.json and no plugin.json, and new for neither. It adds what is missing and replaces nothing the person wrote. The regular flows hold no module question. A differing style.md (standard-outdated or standard-changed) is replaced only after its own approval question that says own changes in the file are lost and that the differences can be shown first; a newer one is reported and not offered. On the request to add a module, setup runs ensure.py with --module and the exact path in --only, first without and then with --apply.

<a id="docs-generates"></a>
## docs writes generated pages and reports gaps

- status: approved
- realised: yes
- evidence: skills/docs/SKILL.md

docs creates the documentation structure in the selected languages, writes the generated pages anew and reports what is still missing as warnings. It writes no texts of its own.

<a id="modify-confirms"></a>
## modify shows consequences and writes only after a yes

- status: approved
- realised: yes
- evidence: skills/modify/SKILL.md

modify changes name, display name and description of a plugin, or name and display name of a marketplace. It first shows the consequences by a dry run and writes only after an explicit yes to exactly those values. It does not rewrite documentation, tests or the repository URL.

<a id="skill-adds-or-describes"></a>
## skill adds a skill or changes its description

- status: approved
- realised: yes
- evidence: skills/skill/SKILL.md; skills/skill/scripts/skill.py; tests/integration/skill/test_skill_standard.py

skill works only in a plugin repository. It adds a skill or changes the description of one, writes only through its helper and writes no text about what the new skill does. Every new SKILL.md refers to the communication standard under "Read first" and skill add writes the standard file when it is missing. skill list shows per skill whether it refers to the standard. The command standard (dry run first, write only after an explicit yes) creates a missing style.md from the source, also for a skill that already refers to it, and inserts or appends the one reference line to a skill that lacks it; it plans nothing for a skill that refers to it when style.md exists too. It is reached only on request: neither the menu skill_task nor the short description names it (known potential for improvement).

<a id="verify-read-only"></a>
## verify is read-only

- status: approved
- realised: yes
- evidence: skills/verify/SKILL.md

verify detects from the folder whether it is a plugin or a marketplace, runs the structure and documentation checks, writes nothing and reports host acceptance as unverified, separate from the structural result. The skills setup, docs, modify, skill and verify refer to the communication standard under "Read first" (contract test); their wording of questions and approvals is unchanged.

<a id="no-commit-no-publish"></a>
## No skill commits, pushes, installs or publishes

- status: approved
- kind: boundary

The skill files state that setup, docs, modify, skill and verify never commit, push, install or publish; the person does that.

<a id="limits"></a>
## Limits

- status: approved
- kind: boundary

Helper scripts and tests were read and run only for the communication standard change (make test, 502 tests, 2026-12-17); the rest of the helper scripts is not re-read; goals beyond the skill files and the README are unconfirmed. Whether a model assigns a request to the new command was not measured (no model test).
