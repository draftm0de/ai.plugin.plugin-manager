# skills

Describes the five skills as their own instruction files state them. Whether helper scripts behind them behave exactly so was not read.

- status: approved

<a id="setup-flows"></a>
## setup chooses its flow by the folder

- status: approved
- realised: yes
- evidence: skills/setup/SKILL.md

setup follows the flow existing for a folder with plugin.json, marketplace for a folder with marketplace.json and no plugin.json, and new for neither. It adds what is missing and replaces nothing the person wrote.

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
- evidence: skills/skill/SKILL.md

skill works only in a plugin repository. It adds a skill or changes the description of one, writes only through its helper and writes no text about what the new skill does.

<a id="verify-read-only"></a>
## verify is read-only

- status: approved
- realised: yes
- evidence: skills/verify/SKILL.md

verify detects from the folder whether it is a plugin or a marketplace, runs the structure and documentation checks, writes nothing and reports host acceptance as unverified, separate from the structural result.

<a id="no-commit-no-publish"></a>
## No skill commits, pushes, installs or publishes

- status: approved
- kind: boundary

The skill files state that setup, docs, modify, skill and verify never commit, push, install or publish; the person does that.

<a id="limits"></a>
## Limits

- status: approved
- kind: boundary

Source of the helper scripts and the tests not read; tests not run; goals beyond the skill files and the README are unconfirmed.
