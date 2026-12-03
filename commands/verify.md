---
description: Detect from the folder whether a repository is a plugin or a marketplace (never a call argument) and verify it read-only: report structural and production-readiness gaps, write nothing, and keep host acceptance marked as unverified. Reject ambiguous roots; never default to the installed manager directory.
argument-hint: repository-path
---

Follow `${CLAUDE_PLUGIN_ROOT}/skills/verify/SKILL.md` and its shared rules. Target the user project or explicit path, never the installed plugin directory. Do not invent verification results. Arguments: $ARGUMENTS
