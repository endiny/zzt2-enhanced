# Zettai Zetsumei Toshi 2 — translation tools

English translation work for the Japanese PS2 release **SLPS-25606**, checked
against the Japanese original. Raw Danger Undub v1.0 (**SLUS-21501**) is a
secondary reference and a donor for selected resources. Russian work remains
separate and has not been migrated to the EN PO workflow.

This is a work in progress. Prepared translations cover more content than the
current playable ISO. A successful build does not establish correct in-game
layout, timing, branching or item availability.

## Requirements

- Python 3.11+; current migration validation used Python 3.14.
- Dependencies from `requirements-translation.txt`.
- Your own matching JP and Undub images for extraction and ISO builds.
  Supported sizes and SHA-256 hashes: `manifests/source_versions.json`.

Images, extracted game files, local fonts and build outputs are excluded from
Git. The tools do not download game images. Translators can edit PO files and
run text checks without an ISO; resource checks and builds need local inputs.

## Getting started

Run commands from the repository root:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements-translation.txt
python -X utf8 scripts/setup_sources.py --jp "D:\Games\ZZT 2.iso" --undub "D:\Games\Raw Danger Undub v1.0.iso"
```

Setup validates both images before extraction. Original images and extracted
resources are never patched. Local paths go in the ignored `project.local.json`;
`project.example.json` documents the configuration. Use `--check-only` to validate
the images without writing configuration or resources.

## Translate

Editable English text lives in **`translation/catalogs/en/`**, in standard
GNU gettext PO files. Use a PO editor or a text editor:

```text
translation/catalogs/en/
├── scenes/                       # Opening and initial chapter dialogue
├── chapter1/                     # Items, notifications and shared initial text
├── segments/
│   ├── S01/ ... S23/             # Prepared story segments
│   ├── T01/                     # Tutorial sources
│   ├── U01/ ... U04/            # Unmarked source groups
│   └── G*/                      # Shared items, messages and names
├── ui/
├── dialogue/                    # Preserved initial probe source
└── current_build.po             # Explicit current-build wording exceptions
```

Edit `msgstr`; preserve `msgctxt`, the Japanese `msgid`, commands and placeholders.
Read the scene context and glossary first. Keep valid US wording when it agrees
with JP. Review connected sentences together; never silently shorten meaning
to fit a window.

```powershell
python -X utf8 scripts/en_catalog.py check
python -X utf8 scripts/en_catalog.py check --resolve
```

The first command checks catalogs without game inputs. `--resolve` also rebuilds
source bindings from verified extracted JP resources. Reports go under
`build/en_catalog/`. Known encoding blockers are reported separately.

Technical metadata lives in `translation/bindings/en_catalog.json` and
`translation/layout/en_profiles.json`. After a deliberate profile change:

```powershell
python -X utf8 scripts/en_catalog.py sync-metadata
```

This refreshes generated PO hints and flags, preserving translations, translator
comments and review flags. Unknown profiles are labelled explicitly; changing
an active string with an unknown profile blocks integration.

Original JSON cards and review receipts remain historical/context evidence.
Their `target_en` fields are no longer the editable input for the new build
command. Legacy tools reading those cards directly still see historical text.
For inspection and adapter work, create JSON copies with current PO text:

```powershell
python -X utf8 scripts/en_catalog.py materialize
```

Copies go under `build/en_catalog/materialized/`; source cards are not rewritten.

## Build the current English ISO

```powershell
# Reconstruct bindings, compile PO and validate the current recipe
python -X utf8 scripts/build.py --lang en --target iso --preflight

# Replace the current EN ISO and update its report/specification
python -X utf8 scripts/build.py --lang en --target iso
```

Close the image in your emulator before rebuilding. Output:
`build/ZZT2_JP_English_Intro_Probe.iso`, `build/build_report.json` and
`build/build_spec.json`.

The versioned recipe, **`translation/recipes/en_current.json`**, recreates the
current 2,073-entry selection without reading an old `build/` or `analysis/`.
It does **not** automatically add all prepared segments to the game. Expanding
the selection requires window, encoding, buffer, timing and runtime checks.
Input offsets are reconstructed from original MES structures or explicit
source-version-locked pointer selectors. Translated-bank addresses are computed
on every build.

## Build an xdelta patch

Install `xdelta3` in `tools/bin/xdelta3.exe` or put it on `PATH` (or pass
`--xdelta PATH`). See [tool download, checks and application](docs/iso-patch.md).

```powershell
# Rebuild the current EN ISO, then generate and verify the patch
python -X utf8 scripts/build.py --lang en --target patch

# Package the existing ISO without rebuilding it
python -X utf8 scripts/build.py --lang en --target patch --reuse-iso
```

Outputs: `build/ZZT2_JP_English.xdelta` and `build/en_patch_report.json`.
The patch applies to the matching original JP image. Both ISO hashes are
validated, then decoded output is compared byte-for-byte with the translated
ISO without storing another image. Add `--preflight` to validate inputs without
writing an ISO or patch. Reusing an ISO does not incorporate later PO changes.

## Tests

Catalog/resolver tests do not need game images:

```powershell
python -m unittest discover -s tests -p test_en_catalog.py
```

The broader existing suite also uses extracted resources, generated analysis
and legacy preparation results; it is not an ISO-free clean-clone test suite:

```powershell
python -m unittest discover -s tests
python -m unittest discover -s tests/ru
```

Start the game afresh when testing changed code or text. An old savestate can
restore an earlier executable and text bank. File checks and gameplay checks
are tracked separately; EN results do not certify RU.

## Repository layout

| Path | Purpose |
| --- | --- |
| `translation/catalogs/en/` | Editable EN PO catalogs |
| `translation/bindings/`, `translation/layout/`, `translation/recipes/` | Source selectors, window budgets and current build selection |
| `translation/glossary/`, `translation/reviews/` | Terminology, review evidence and migration receipts |
| `translation/scenes/`, `translation/chapter1/`, `translation/segments/` | Preserved cards, context, manifests and historical checks |
| `translation/graphics/`, `translation/ui/` | Graphic/UI patch recipes and metadata |
| `scripts/`, `tests/` | Shared/EN tools and checks |
| `translation/ru/`, `assets/ru/`, `scripts/ru/`, `tests/ru/`, `docs/ru/` | Separate RU work |
| `manifests/source_versions.json` | Portable supported-image fingerprints |
| `docs/` | Technical documentation in Russian |
| `extracted/`, `analysis/`, `build/` | Local resources/generated outputs; ignored by Git |
| `tools/` | Local tools; binaries and installed packages ignored |

The migration includes 9,596 source units in 133 catalogs, preserving separate
contexts and shared definitions. This is not a count of unique game pointers
or runtime-tested lines. The prepared inventory has 53 named groups; X01 remains
outside the completed work.

See [contribution rules](CONTRIBUTING.md), [current state](docs/current-state.md),
[catalog migration](docs/en-catalog-migration.md), [translation workflow](docs/translation-workflow.md),
[gameplay checklist](docs/playtest-checklist.md) and [documentation index](docs/README.md).
