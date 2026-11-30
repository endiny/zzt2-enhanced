# Contributing

Read `AGENTS.md`, `docs/current-state.md`, `docs/translation-workflow.md`, the
glossary and relevant scene card before starting. Technical documentation is
maintained in Russian; the root README and these instructions are in English.

Work on one scene or related group per branch/PR. Include its item names,
descriptions, examination text and notifications. Coordinate shared terminology
and technical profile changes separately.

## Text changes

1. Edit the corresponding file under `translation/catalogs/en/`.
2. Preserve IDs, Japanese originals, placeholders and command order.
3. Explain substantial departures from US wording using the JP original.
4. Run `python -X utf8 scripts/en_catalog.py check`.
5. For a unit in the current build, run
   `python -X utf8 scripts/build.py --lang en --target iso --preflight`.
6. Request JP meaning review and English editorial review. Passing checks does
   not approve meaning or establish in-game behavior.

Do not edit old JSON `target_en` fields as an alternative translation source.
They are retained for context and historical evidence. Such a change requires
an explicit catalog rebase. Legacy tools are not all PO-aware; use the new
commands or generated materialized cards.

## Constraints and evidence

PO metadata displays the profile budget when known. Generated metadata comes
from `translation/layout/en_profiles.json`; update it with
`python -X utf8 scripts/en_catalog.py sync-metadata` after a profile change.
The legacy 39-column budget is not a universal game limit. Do not remove meaning,
add pages, alter timing or reduce font size automatically to make a check pass.
Record and resolve the placement issue.

Source review, layout, resource/ISO checks and gameplay checks are separate
evidence. Include the build SHA and tested scene/branch in gameplay reports.
Keep EN and RU evidence separate.

## Local inputs and outputs

Supply matching images using `scripts/setup_sources.py`. Do not add images,
extracted resources, proprietary fonts, local configuration or `build/` to Git.
`build/` is ignored in full; recipes/manual changes belong under `translation/`.
New research belongs in `docs/`, with index/progress updates per `AGENTS.md`.
