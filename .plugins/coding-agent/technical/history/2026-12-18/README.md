# Scope migration on 2026-12-18

The [original project scope](scope.md) and four target scopes here are unchanged historical snapshots. Their approval labels, relative paths, results and limitations refer to the original repository state. Use the [current index](../../../index.json) for active targets. The setup receipt points to the archived files and retains their original SHA-256 revisions.

| Original section | Current location or evidence boundary |
| --- | --- |
| [Skill flows](skills.md) | [Setup](../../../scopes/setup.md), [docs](../../../scopes/docs.md), [modify](../../../scopes/modify.md), [skill](../../../scopes/skill.md) and [verify](../../../scopes/verify.md) retain their original anchors. The [project boundary](../../../scope.md#core-sentence) applies to all five. |
| [Module dependency](shared-modules.md#ensure-uses-messages) | [Provisioning](../../../scopes/provisioning.md#ensure-uses-messages) and [optional delivery](../../../scopes/plugin.md#module-rules) |
| [Module rules](shared-modules.md#module-rules) and [catalogs](shared-modules.md#texts-in-catalogues) | [Plugin rules](../../../scopes/plugin.md#module-rules) and [message ownership](../../../scopes/messages.md#texts-in-catalogues) |
| [Copies](delivery.md#delivered-copies) | [Plugin delivery](../../../scopes/plugin.md#delivered-copies) and [marketplace delivery](../../../scopes/marketplace.md#marketplace-files) |
| [Standard](delivery.md#communication-standard) and [limits](delivery.md#optional-delivery-limits) | [Communication](../../../scopes/messages.md#communication-standard), [delivery](../../../scopes/plugin.md#standard-delivery), [protection](../../../scopes/provisioning.md#standard-protection), [setup](../../../scopes/setup.md#setup-requests) and [skill](../../../scopes/skill.md#skill-standard) |
| [Development commands](delivery.md#make-targets), runner and CI removal, engine, documentation and Ruff | [Development references](../../development.md). The old search and execution results describe their own checkout only. |
| [Test layers](tests.md#test-layers), default run and sandbox | [Development references](../../development.md). No independent product target. |

The four “Limits” sections record the extent of earlier reading and execution. The [handover](../../../../../docs/handover/communication-standard.md) distinguishes the 502-test run from the 500-test final state after snapshot tests were removed. The separate engine count of 1,018 is a recorded claim in the former delivery scope. None of these counts establishes current coverage, test strength or host behaviour. The earlier catalog comparison and its exceptions remain in [module limits](shared-modules.md#limits). The [skill limits](skills.md#limits) do not confirm further product goals.

## Consolidation into nine targets

The intermediate plugin-delivery and plugin-metadata scopes now belong to [plugin](../../../scopes/plugin.md#delivered-copies). Marketplace-delivery, marketplace-catalog and local-installation now belong to [marketplace](../../../scopes/marketplace.md#marketplace-files). The section anchors and their evidence are unchanged. Former target IDs remain search terms.
