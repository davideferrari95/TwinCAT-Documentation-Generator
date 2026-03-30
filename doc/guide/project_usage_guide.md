# Project Usage Guide

## Overview

This guide describes the current command-line workflow for the TwinCAT Structured Text documentation generator.

The current repository is still in a development and validation phase. The final product direction is a standalone executable that must work on the user's machine through built-in parsers and analyzers, without depending on Codex runtime interpretation during normal use.

## Current Status

The repository now contains a working command-line baseline with persistence, review, and publishing support.

What the MVP currently does:

- detects a TwinCAT project root
- extracts a lightweight TwinCAT file inventory
- supports declaration-carrying `.TcPOU`, `.TcDUT`, `.TcGVL`, and `.TcTLEO` TwinCAT source files
- classifies unsupported TwinCAT-related files and reports them explicitly
- builds a minimal intermediate project model
- parses first-pass Structured Text declaration headers and declaration sections
- attaches supported Structured Text comments to program elements and declaration members
- builds a first normalized top-level program-element model across the extracted files
- preserves the folder scope of extracted files and top-level program elements so project-level containers remain distinct from submodule-local containers
- inventories methods and actions inside supported `.TcPOU` files
- generates dedicated program-element detail pages from the normalized model
- generates nested child pages for methods and actions under their parent `PROGRAM` or `FUNCTION_BLOCK`
- keeps methods and actions attached to the owning `PROGRAM` or `FUNCTION_BLOCK` instead of flattening them into unrelated top-level inventory entries
- generates first-pass semantic summaries for supported executable symbols from implementation bodies and declaration comments
- generates richer semantic summaries for supported executable symbols, including control-flow-aware behavior and stronger constraint hints when inferable
- generates richer file-level and project-level semantic summaries from symbol evidence, file paths, project structure, and internal collaboration signals
- exposes installable package metadata and a console-script entry point for the CLI
- discovers broader TwinCAT project-surface artifacts including project, safety, drive-manager, and scope files
- parses first-pass structured metadata from core TwinCAT project artifacts such as `.sln`, `.tsproj`, `.plcproj`, `.tmc`, and `.TcTTO`
- parses first-pass structured metadata from Safety project artifacts such as `.splcproj`, `.sal`, `.sal.diagram`, `.sds`, and `TargetSystemConfig.xml`
- parses first-pass structured metadata from Drive Manager artifacts such as `.tcdmproj` and `.tcdmdrv`
- parses first-pass structured metadata from Scope artifacts such as `.tcmproj` and `.tcscopex`
- inventories first-pass PLC library dependencies from `.plcproj` files
- auto-detects PlcOpen XML candidate artifacts as optional extraction-augmentation inputs
- generates a dedicated library dependency page from discovered PLC libraries
- generates a dedicated TwinCAT project artifact page from structured non-ST project metadata
- generates a dedicated Safety project artifact page from structured Safety project metadata
- generates a dedicated Drive Manager artifact page from structured Drive Manager metadata
- generates a dedicated Scope artifact page from structured Scope metadata
- detects extra-language artifacts such as Python, MATLAB, and C/C++ files and raises manual-decision review items for them
- starts the overview page with a project tree that exposes folders and subfolders as a readable tree graph
- organizes the visible top-level site navigation into grouped domains such as `Project Overview` and `PLC Reference`
- introduces an explicit site mode for `debug` versus `release` output visibility
- groups generated file inventory output by real project folders instead of one flat file table
- keeps structural folder context available on PLC inventory pages while preferring leaf-only visible subgroup labels such as `CSV Read-Write` instead of full folder paths when disambiguation is not needed
- renders `Project Overview` and `PLC Reference` more like portal-style landing sections, each with its own local documentation subtree
- splits top-level program elements into dedicated inventory sections for enumerates, structs, global variables, functions, function blocks, and programs
- renders top-level symbol pages in a cleaner API-reference style rather than exposing raw declaration-group labels directly
- persists explicit extra-language documentation decisions as `pending`, `general-summary-only`, or `detailed-documentation-approved`
- persists manual documentation overrides for tracked project, file, symbol, and child-symbol targets
- supports section-based curated override content in addition to whole-target override text
- reapplies compatible manual overrides during incremental reruns and surfaces blocked, incompatible, or review-needed overrides as review items
- prepares a publishable release-tree export that strips bundled example submodules and internal development-only documentation from the maintainer-facing branch surface
- creates the first repository-owned CLI release artifact set for version `0.1.0` from that publishable release surface
- generates reStructuredText source pages
- prepares a Sphinx project
- optionally builds local HTML output through Sphinx
- builds a separate Sphinx documentation bundle for the generator project itself

What is still not implemented yet:

- rich program-element documentation beyond the current first-pass semantic summaries
- deep parsing of non-ST project-surface artifacts beyond the current structured Safety/TwinSAFE extraction and the current first-pass Drive Manager and Scope extraction
- advanced Structured Text semantic parsing
- richer per-section curation editing beyond the current CLI-only workflow surface
- deep extra-language artifact documentation beyond the current governance and approval layer
- GitLab Pages CI/CD automation
- GitHub Pages automation
- Windows GUI launch workflow

## Environment Setup

Install the project dependencies:

```powershell
python -m pip install -r requirements.txt
```

This installs the repository package in editable mode together with the current development extras declared in `pyproject.toml`.

The supported Python baseline for the packaged CLI is Python 3.11 or newer.
This is currently required because the config loader uses the standard-library `tomllib` module.

For a minimal non-development installation path, the CLI can also be installed directly from the repository root:

```powershell
python -m pip install .
```

For editable development work without routing through `requirements.txt`:

```powershell
python -m pip install -e .[dev]
```

Run the current automated smoke test:

```powershell
python -m pytest tests/test_cli_smoke.py
```

Run the current parser regression tests:

```powershell
python -m pytest tests/test_st_declaration_parser.py
```

Run the current extraction/parser integration test:

```powershell
python -m pytest tests/test_extraction_parser_integration.py
```

Run the current golden-output test:

```powershell
python -m pytest tests/test_golden_output.py
```

Run the current model-validation tests:

```powershell
python -m pytest tests/test_model_validation.py
```

The repository test harness now redirects `tempfile.TemporaryDirectory()` to repository-local paths under `.temp/pytest/`. This keeps transient test workspaces off the Windows system temp area and makes failing test artifacts easier to inspect locally.

## Publishable Branch Preparation

The main development branch now includes a repository-owned helper that exports a narrower release-ready tree for the first `internal-tooling-first` CLI release path.

Use it from the repository root:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/prepare_publishable_branch.ps1 -ExportRoot output/publishable_branch -Force
```

The helper exports the exact `HEAD` snapshot by default, removes development-only repository extras, and writes `publishable_branch_manifest.json` into the export root so the retained and excluded release surface remains inspectable.

The current excluded paths are intentionally explicit:

- `example/` bundled example submodules
- `reference/` style-reference assets
- `doc/technical/` implementation work documents
- internal planning and status documents such as `doc/Backlog.md`, `doc/Roadmap.md`, and `doc/README.md`
- maintainer-only example helper scripts and the publishable-branch helper itself
- `.gitmodules` and `AGENTS.md`

The current retained release surface is intentionally narrow:

- package metadata such as `pyproject.toml` and `requirements.txt`
- the CLI entry point `run_generator.py`
- shipped source code under `src/`
- automated validation under `tests/`
- the user-facing guide `doc/guide/project_usage_guide.md`
- root repository documentation such as `README.md` and `LICENSE`

Optional parameters:

- `-SourceRef <git-ref>` to export a specific commit, tag, or branch instead of `HEAD`
- `-ReleaseLabel <label>` to stamp the export manifest with a release-facing identifier
- `-ExportRoot <path>` to choose a different destination directory
- `-Force` to replace an existing export root

The helper does not create a Git commit and does not rewrite the main branch.
It prepares an inspectable release tree that can then be reviewed, validated, and used as the source for a dedicated publishable branch or release archive.

## First Command-Line Release

The first supported command-line release is version `0.1.0`.

It is intentionally scoped as `internal-tooling-first` and remains a Windows-first Python CLI release rather than a GUI or standalone executable release.

The repository-owned maintainer workflow for that release is:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/create_cli_release.ps1 -Version 0.1.0 -Force
```

The helper performs these steps:

- runs the repository validation gate unless `-SkipValidation` is supplied
- exports the publishable release tree from `HEAD` or from `-SourceRef`
- validates packaging metadata inside the publishable tree
- builds the wheel with `python -m pip wheel . --no-deps`
- archives the publishable source tree as a release zip
- writes `RELEASE_NOTES.md` and `release_manifest.json` under `output/releases/twincat-st-doc-generator-0.1.0/`

Optional parameters:

- `-SourceRef <git-ref>` to build the release from a specific commit, tag, or branch
- `-ReleaseRoot <path>` to choose a different release-artifact root
- `-Version <version>` to override the package version used for the release directory name
- `-SkipValidation` to skip the automated validation commands when a maintainer is deliberately rebuilding known-good artifacts
- `-Force` to replace an existing release directory

The release manifest records:

- package name and version
- source ref and resolved commit
- wheel file names
- source archive path
- release notes path
- semantic runtime mode and release positioning
- validation commands used for the release

The current release notes for the first supported CLI baseline are kept in `doc/releases/0.1.0_internal_cli_release.md`.

## Public Repository Sync

If the private engineering repository and the public release repository are kept separate, the public repository can now be synchronized from the generated release surface through:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/sync_public_release_repo.ps1 -PublicRepoRoot ..\TwinCAT-ST-Documentation-Generator-public -Version 0.1.0 -Force
```

The helper:

- validates that the target path is a separate Git repository
- refuses to operate on the current private repository root
- regenerates the release artifacts unless `-SkipReleaseCreation` is supplied
- clears the public repository working tree except for `.git`
- copies the current `publishable_tree` contents into the public repository root
- writes `public_sync_manifest.json` so the synced source ref, commit, version, and release metadata remain inspectable

Optional parameters:

- `-PublicRepoRoot <path>` required local path to the public repository working tree
- `-ReleaseRoot <path>` to reuse a different release-artifact root
- `-SourceRef <git-ref>` to regenerate the release from a specific private-repository ref
- `-Version <version>` to select the intended release version
- `-SkipReleaseCreation` to reuse an already generated `publishable_tree`
- `-Force` to replace existing public-repository contents

The helper does not commit, tag, or push.
After synchronization, review the public repository, run `git status`, then create the commit and tag from the public repository itself.

## Command-Line Usage

Run the generator against the example project:

```powershell
python run_generator.py example/FB_Motor --output-root output/fb_motor_docs
```

The same command surface is now also available through the installed console script:

```powershell
twincat-docs-generator generate example/FB_Motor --output-root output/fb_motor_docs
```

For a richer TwinCAT project example that embeds `FB_Motor` in a broader project structure:

```powershell
python run_generator.py example/CamLab --output-root output/camlab_docs
```

The repository now also includes additional TwinCAT example projects for broader validation:

- `example/SettimoAsse`
- `example/Cella`
- `example/TestRig`
- `example/ATI-FT-Sensor-TwinCAT`
- `example/KUKA_TwincatCommunication`

Examples:

```powershell
python run_generator.py example/SettimoAsse --output-root output/settimo_asse_docs
python run_generator.py example/Cella --output-root output/cella_docs --skip-sphinx-build
python run_generator.py example/TestRig --output-root output/testrig_docs --skip-sphinx-build
python run_generator.py example/ATI-FT-Sensor-TwinCAT --output-root output/ati_ft_sensor_docs --skip-sphinx-build
python run_generator.py example/KUKA_TwincatCommunication --output-root output/kuka_twincat_communication_docs --skip-sphinx-build
```

If your environment does not yet have Sphinx installed or you only want to inspect the generated source bundle:

```powershell
python run_generator.py example/FB_Motor --output-root output/fb_motor_docs --skip-sphinx-build
```

To generate all bundled example projects in sequence with one repository-owned helper:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/build_examples.ps1
```

To do the same without building Sphinx HTML:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/build_examples.ps1 -SkipSphinxBuild
```

To build and open each generated local site immediately after a successful build:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/build_examples.ps1 -OpenAfterBuild
```

To build one bundled example only:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/build_one_example.ps1 -ExampleName CamLab
```

To build one bundled example and open it immediately after a successful build:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/build_one_example.ps1 -ExampleName CamLab -CleanOutput -OpenAfterBuild
```

The helper writes one log file per example under `output/logs/` by default and stops on the first failure unless `-ContinueOnError` is supplied.
If `-SkipSphinxBuild` is active, `-OpenAfterBuild` does not open anything because no HTML bundle is expected.
Sphinx warnings emitted during a successful build are still written to the log, but the helper now treats the run as failed only when the underlying Python process exits with a non-zero code.
The single-example helper writes its log under `output/logs/single/` by default.

To open a generated local HTML site for a known bundled example:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/open_example_html.ps1 -ExampleName FB_Motor
```

To open the canonical bundled default without specifying parameters:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/open_example_html.ps1
```

Without parameters, the helper now resolves to `output/fb_motor_docs`, which matches the default bundled-example build flow.

To open the current ad-hoc output used during iterative local validation:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/open_example_html.ps1 -ExampleName current_fb_motor
```

To open any other generated output root explicitly:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/open_example_html.ps1 -OutputRoot output/camlab_docs
```

The helper resolves local open targets in this order:

- `publish/local/open_local_site.ps1`
- `publish/local/index.html`
- `_build/html/index.html`

If none of those paths exist, the helper stops with a clear error message and reminds you to regenerate without `--skip-sphinx-build`.

## Current CLI Arguments

- `--verbosity` -> `normal` or `verbose` console output
- `project_path` -> TwinCAT project root or a path inside the project
- `--config` -> optional TOML config file for the `generate` command
- `--output-root` -> output folder for generated artifacts
- `--publish-target` -> `local`, `github-pages`, `generic-static`, or `gitlab-pages`
- `--skip-sphinx-build` -> generate sources without building HTML
- `--clean-output` -> switch generation mode from default `incremental` to full `clean` regeneration
- `--site-mode` -> `debug` or `release` site visibility mode
- `--release-hidden-sections` -> optional section-key list hidden from visible navigation when `--site-mode release` is active

Current PlcOpen XML policy:

- PlcOpen XML is optional, not required
- the current CLI baseline still extracts directly from native TwinCAT files
- when PlcOpen XML candidate artifacts are detected, the run is marked as `plcopen-assisted`
- when no PlcOpen XML candidates are detected, the run is marked as `native-twincat`
- the current implementation records and reports PlcOpen candidates, but it does not yet perform deep PlcOpen payload parsing

The publish targets now prepare distinct bundles under `output/.../publish/<target>/`:

- `local` -> local inspection bundle with `index.html`, copied static assets, and `open_local_site.ps1`
- `generic-static` -> clean static-site bundle intended for generic static hosting
- `github-pages` -> GitHub Pages oriented bundle with copied site output plus `.nojekyll`
- `gitlab-pages` -> GitLab Pages oriented bundle with site output staged under `publish/gitlab-pages/public/`

The generation modes are now explicit:

- default `incremental` mode keeps the output root, attempts to load `workspace/workspace_state.json`, and carries forward compatible review-item state plus compatible manual-override records
- `clean` mode is selected through `--clean-output` and removes the whole output root before regeneration

This is still intentionally conservative. The current incremental mode preserves overrides only when the tracked target key remains present and compatible, and it surfaces orphaned or incompatible overrides explicitly instead of trying to semantically merge prose.

The generated site now also supports explicit site-visibility modes:

- `debug` keeps developer-facing pages such as `Diagnostics` and currently also keeps the manual-decision-oriented `Extra Artifacts` branch visible when relevant content exists
- `release` hides `Diagnostics` from the visible navigation and suppresses debug-oriented extra-artifact navigation from the visible menu while still keeping required internal pages reachable through hidden Sphinx coverage
- the default release-hidden section keys are currently `diagnostics` and `extra_artifacts`
- additional visible groups can be hidden explicitly in release through `--release-hidden-sections` or the config-file key `release_hidden_section_keys`
- an explicit empty `--release-hidden-sections` list keeps all visible groups available even in `release`

Current section keys:

- `project_overview`
- `plc_reference`
- `safety_project`
- `drive_manager`
- `scope_project`
- `extra_artifacts`
- `diagnostics`

The generated information architecture is now intentionally closer to the reference-style documentation portal:

- the root page exposes only the main documentation branches
- `Project Overview` exposes a visible local branch for `Introduction`, `Installation`, `Guides`, `Examples`, and optionally `Diagnostics`
- `Introduction` now acts as a high-level landing page with a local `Site Index` block and a `Project Tree` section, while engineering-facing extraction details stay under `Diagnostics`
- the PLC landing page now uses the discovered `.plcproj` name when one PLC project is identified, instead of a fixed generic `PLC Project` title
- the PLC landing page owns a local subtree for grouped PLC reference pages such as `Library Dependencies`, `Data Types And Globals`, `Programs`, `Function Blocks`, and `Functions`
- detailed file and symbol reachability remains attached to the relevant inventory pages instead of flattening into the root sidebar

The CLI now also supports first-pass config-driven generation through a TOML file. Supported keys currently live under a `[generate]` table:

```toml
[generate]
project_path = "example/FB_Motor"
output_root = "output/fb_motor_docs"
publish_target = "local"
site_mode = "debug"
release_hidden_section_keys = ["diagnostics", "extra_artifacts"]
skip_sphinx_build = true
clean_output = false
```

Current config rules:

- config support currently applies only to the `generate` command
- `project_path` and `--output-root` may be supplied either directly on the CLI or through config
- explicit CLI flags override config-file values
- relative paths inside the config file are resolved relative to the config file location
- normalized absolute path values are persisted and displayed with `/` separators even on Windows
- Windows-style config values such as backslash-separated absolute paths are accepted and normalized before they enter the project model or workspace manifest

The CLI now also supports first-pass verbosity control:

- `normal` keeps the concise summary output
- `verbose` adds extra execution context such as command identity, config source, root-detection confidence, and generated directory paths

The current CLI contract is now treated as stable for these commands:

- `generate`
- `project-discover`
- `project-acquire`
- `review-list`
- `review-show`
- `review-update`
- `override-update`
- `project-docs`

The CLI now also supports explicit subcommands:

- `generate`
- `project-discover`
- `project-acquire`
- `review-list`
- `review-show`
- `review-update`
- `override-update`
- `project-docs`

The previous generate-only invocation still works and is treated as `generate` automatically.

This should be read as a stable development baseline, not as a finished product release. The command names and their documented roles are stable enough to use during current repository validation, while deeper semantic behavior and packaging are still in progress.

Examples:

```powershell
python run_generator.py generate example/FB_Motor --output-root output/fb_motor_docs
python run_generator.py generate example/FB_Motor --output-root output/fb_motor_docs --site-mode release
python run_generator.py generate example/FB_Motor --output-root output/fb_motor_docs --site-mode release --release-hidden-sections diagnostics plc_reference drive_manager
python run_generator.py generate example/FB_Motor --output-root output/fb_motor_docs --site-mode release --release-hidden-sections --skip-sphinx-build
python run_generator.py --verbosity verbose generate example/FB_Motor --output-root output/fb_motor_docs --skip-sphinx-build
python run_generator.py generate --config example/fb_motor_generation.toml
python run_generator.py project-discover example
python run_generator.py project-acquire https://github.com/example-org/example-twincat-project.git --clone-root output/acquired_projects --output-root output/acquired_project_docs --skip-sphinx-build
python run_generator.py review-list --output-root output/fb_motor_docs
python run_generator.py review-show --output-root output/fb_motor_docs --review-key review::f160f3c3c3568182
python run_generator.py review-list --output-root output/fb_motor_docs --status open
python run_generator.py review-update --output-root output/fb_motor_docs --review-key review::f160f3c3c3568182 --status resolved --resolution-notes "Confirmed for source-only example"
python run_generator.py review-update --output-root output/fb_motor_docs --review-key review::f160f3c3c3568182 --status open --clear-resolution-notes
python run_generator.py review-update --output-root output/fb_motor_docs --review-key review::f160f3c3c3568182 --status resolved --extra-artifact-decision general-summary-only
python run_generator.py override-update --output-root output/fb_motor_docs --target-key project::FB_Motor --override-text "Curated project summary for the next rerun."
python run_generator.py override-update --output-root output/fb_motor_docs --target-key project::FB_Motor --section-name Summary --override-text "Curated summary section for the next rerun."
python run_generator.py project-docs --output-root output/project_docs
```

The CLI now also supports a first local-project discovery workflow:

- `project-discover <search_root>` inspects the chosen directory and its immediate child directories for likely TwinCAT project roots;
- discovery reuses the same root-detection logic already used by `generate`, instead of introducing a second detection path;
- each discovered candidate is printed in a stable single-line textual form with project name, root path, confidence, source count, and indicator count.

Use `project-discover` when you want help finding a local project root. Use direct `generate <project_path>` when the root is already known or when the flow is being scripted tightly.

The CLI now also supports a first remote Git acquisition workflow:

- `project-acquire <repository_url>` clones a Git repository into a chosen local `--clone-root`;
- after clone completion, the command immediately reuses the standard generation flow on the cloned project root;
- `--directory-name` can force the local clone directory name explicitly when the inferred repository name is not desirable;
- `--branch` can request a specific branch in the initial clone;
- the first pass expects a repository that Git can already clone non-interactively from the current environment.

Use `project-acquire` when the source TwinCAT project is not already present locally. Use `project-discover` when the repository is already cloned or unpacked on disk.

The `project-docs` command builds repository-owned Sphinx documentation for the generator project itself from the sources under `doc/project_sphinx/`.

## Product Direction

The target user workflow is broader than the current MVP CLI.

The intended product behavior is:

- launch through CLI first and later also through a GUI;
- select a local TwinCAT project or a remote Git repository to download;
- process the selected project automatically through local parsers and analyzers;
- generate draft documentation plus warnings for ambiguities, missing coverage, and unsupported structures;
- let the user inspect and resolve warnings one by one;
- let the user manually edit any generated documentation;
- let the user publish the current documentation at any time, even when warnings remain open;
- save the review state so the user can resume later;
- preserve prior manual work and resolved warnings when reprocessing updated source code.

This means the released tool must eventually manage generated content, warnings, user fixes, and manual overrides as persistent project state rather than as a disposable one-shot export.

## Generated Output Structure

The current MVP writes:

- `output/.../source/` for generated reStructuredText and Sphinx config
- `output/.../debug/project_manifest.json` for the lightweight intermediate manifest
- `output/.../_build/html/` for generated HTML when Sphinx build is enabled
- `output/.../publish/<target>/` for target-prepared publish bundles
- `output/.../workspace/workspace_state.json` for the first persistent workspace state

The repository-owned project documentation command writes a separate bundle:

- `output/project_docs/source/` for the generator-project Sphinx sources
- `output/project_docs/_build/html/` for the rendered project-documentation site

The current workspace state includes:

- a workspace manifest with the resolved input path, output paths, publish target, and generation timestamp;
- the explicit generation mode used for the current run;
- tracked targets for the project, files, top-level program elements, and nested elements;
- review items derived from diagnostics with stable review keys and persisted status fields;
- explicit extra-language documentation decisions persisted on the relevant review items and merged forward across incremental reruns;
- manual-override records for persisted user-authored documentation blocks, including merge compatibility status.

Absolute paths in that manifest are now normalized before persistence so equivalent Windows path forms do not create avoidable string differences across reruns.

Extra-language artifacts currently still enter that review workflow as manual-decision items. The persisted choices remain:

- `pending`
- `general-summary-only`
- `detailed-documentation-approved`

Those decisions are still preserved in workspace state and diagnostics, but they no longer block the generated `Extra` documentation branch.

The current persisted governance vocabulary is:

- `pending` means no explicit review decision was stored yet;
- `general-summary-only` means the artifact was reviewed as summary-oriented;
- `detailed-documentation-approved` means the artifact was reviewed as suitable for dedicated deeper documentation.

The current generated `Extra` rendering contract is now explicit:

- all detected extra-language artifacts are documented in the generated site;
- the landing page is now named `Extra`;
- the landing page contains an inventory of all extra files;
- one language-group page is generated for each detected language family such as `Python`, `MATLAB`, or `C/C++`;
- dedicated per-artifact child pages are generated for all extra artifacts;
- those child pages remain conservative on purpose: they expose artifact identity and repository location without pretending to perform deep language-specific semantic parsing yet.

The current CLI incremental behavior is intentionally minimal:

- default `incremental` mode attempts to load the existing workspace state when it exists;
- persisted review-item status and notes are merged forward when the same review key still exists;
- `override-update` can persist or clear whole-target override text or named curated sections on tracked `project`, `file`, `symbol`, and `child-symbol` targets;
- compatible overrides are reapplied into generated `project_overview`, file pages, symbol pages, and child-symbol pages through an explicit `Curated Documentation Override` section;
- overrides now carry explicit merge states:
  `preserved`, `review-needed`, `blocked`, or `incompatible`;
- overrides now persist structural compatibility signals alongside the tracked target identity, so incremental reruns can distinguish a stable target from a structurally changed one;
- overrides whose original target key disappears can still be preserved automatically when a unique compatible relocation candidate is found for the same target kind and display identity;
- overrides whose target disappears without a unique compatible match are kept as `blocked`, and overrides whose target kind changes are kept as `incompatible`;
- overrides whose target still exists but whose structural fingerprint changed are kept as `review-needed` instead of being reapplied automatically;
- non-preserved overrides are surfaced as `manual-override-compatibility` review items with explicit status detail.

If no prior workspace state exists, incremental mode falls back to a fresh generation run and writes a new workspace state without failing.

The current CLI also provides a first review workflow on top of that workspace state:

- `generate` to build or refresh documentation explicitly;
- `review-list` to list persisted review items from an existing workspace;
- `review-show` to inspect one persisted review item in full detail;
- `review-update` to change a persisted review-item status, store notes, clear notes explicitly, or update the explicit extra-language decision state;
- `override-update` to create, update, or clear a whole-target override or a named curated section on an existing tracked target.

## Extraction Manifest And Diagnostics

The manifest now records more than the extracted file list.

It includes:

- the resolved input path;
- the effective project root;
- root-detection confidence;
- extraction mode (`native-twincat` or `plcopen-assisted`);
- discovered project-structure indicators when present;
- discovered PlcOpen XML candidate artifacts when present;
- structured TwinCAT project artifact detail records for supported `.sln`, `.tsproj`, `.plcproj`, `.tmc`, and `.TcTTO` files;
- structured Safety artifact detail records for supported `.splcproj`, `.sal`, `.sal.diagram`, `.sds`, and `TargetSystemConfig.xml` files;
- structured Drive Manager artifact detail records for supported `.tcdmproj` and `.tcdmdrv` files;
- structured Scope artifact detail records for supported `.tcmproj` and `.tcscopex` files;
- extracted TwinCAT source records;
- unsupported but discovered TwinCAT-related files;
- collected diagnostics.

Windows path policy at the current stage:

- project-relative extracted artifact paths stay in stable POSIX-style form such as `POUs/FB_Motor.TcPOU`
- absolute workstation paths are resolved before persistence and are serialized with `/` separators for consistency across CLI output, generated pages, manifests, and workspace state
- equivalent path variants such as mixed separators or config-relative `.` and `..` segments are normalized before they are stored

The generated diagnostics page also summarizes:

- whether root detection was `strong` or `weak`;
- how many files were extracted successfully;
- how many supported files had extraction issues;
- how many unsupported TwinCAT-related files were discovered;
- how many project-indicator files were detected and ignored by the lightweight source extractor;
- how many broader project-surface artifacts were discovered;
- how many PLC library dependencies were detected;
- how many PlcOpen XML candidate artifacts were detected;
- how many extra-language artifacts require manual documentation decisions.

The generated source bundle now also includes a dedicated `library_dependencies` page. That page isolates the PLC library inventory from the broader overview and reports the currently discovered metadata fields:

- library name;
- namespace when available;
- vendor when derivable from the default resolution string;
- default resolution text;
- dependency category;
- source `.plcproj` file.

When a PLC landing page can be anchored to a parsed `.plcproj` artifact, that same artifact identity is now also used to:

- title the PLC landing page with the actual PLC project name;
- infer the standard PLC root used by `DUTs` and `GLVs` navigation grouping;
- keep `.plcproj`-oriented parse reporting inside PLC diagnostics instead of mixing it into the release-facing landing narrative.

The generated source bundle now also includes a dedicated `twincat_project_artifacts` page. That page documents the currently supported native TwinCAT artifact families:

- `.sln` solution references and solution-configuration counts
- `.tsproj` TwinCAT system-project metadata and nested project/TMC paths
- `.plcproj` PLC compile-unit counts and referenced `.TcTTO` task-object paths
- `.tmc` module-class metadata such as type and symbol counts
- `.TcTTO` task metadata such as task name, cycle time, priority, and linked POU call when available

The generated source bundle now also includes a dedicated Safety branch anchored by the real `.splcproj` title instead of a generic label. The current Safety pages are split into:

- the project landing page, titled from the parsed Safety project artifact;
- `safety_scheme`, which renders the `.sal` application networks, function blocks, group alias ports, and variable mapping, and also applies `.sal.diagram` layout bounds when available;
- `safety_alias_devices`, which groups parsed `.sds` alias devices and the Safety variables mapped to each device;
- `safety_diagnostics`, which keeps artifact-facing engineering detail in `debug` mode and is hidden in `release`.

The currently supported Safety artifact families remain:

- `.splcproj` Safety project metadata plus referenced logic, alias-device, and configuration files
- `.sal` Safety logic metadata plus parsed networks, function blocks, ports, group alias ports, and variable usages
- `.sal.diagram` Safety diagram layout metadata such as network-shape and port-shape counts plus moniker-based bounds used to order and annotate the rendered scheme
- `.sds` alias-device metadata such as type, subtype, vendor, IO count, and parsed alias-device IO entries
- `TargetSystemConfig.xml` target-system metadata such as target type, subtype, FSoE address, and AMS Net ID

The generated source bundle now also includes a dedicated Drive Manager branch anchored by the real `.tcdmproj` title instead of a generic artifact label. The current Drive Manager pages are split into:

- the project landing page, titled from the parsed Drive Manager project artifact;
- one dedicated drive page per parsed `.tcdmdrv` drive entry;
- `drive_manager_diagnostics`, which keeps artifact-facing engineering detail in `debug` mode and is hidden in `release`.

The currently supported Drive Manager artifact families remain:

- `.tcdmproj` Drive Manager project metadata plus referenced drive entries
- `.tcdmdrv` drive tree-item metadata plus structured drive sections such as technical data, motor settings, encoder or feedback settings, and linked TwinCAT IO references

The generated source bundle now also includes a dedicated Scope branch anchored by the real `.tcmproj` title instead of a generic artifact label. The current Scope pages are split into:

- the scope-project landing page, titled from the parsed `.tcmproj` artifact;
- one child page per parsed `.tcscopex` scope configuration.

The currently supported Scope artifact families remain:

- `.tcmproj` Scope project metadata plus referenced `.tcscopex` entries
- `.tcscopex` Scope configuration metadata such as autosave mode, autodelete mode, symbol count, submember count, transformation count, and extracted signal names used for a conservative generated scope description

The generated source bundle now also includes a dedicated `Extra` branch instead of the older `Extra Artifacts` naming. The current Extra pages are split into:

- the `Extra` landing page, which acts as an inventory for all detected extra files;
- one child page per detected language family such as `Python`, `MATLAB`, or `C/C++`;
- one dedicated detail page per extra artifact.

The current Extra branch behavior is:

- all detected extra artifacts are documented;
- language pages group the artifacts by language family;
- per-artifact pages remain intentionally conservative and focus on artifact identity, path context, and documentation scope.

At the current stage, a `weak` root-detection result is still allowed. It means the tool found supported TwinCAT source files but did not find stronger project-level indicators such as solution or TwinCAT project files.

PlcOpen XML currently acts as an optional policy signal and future enrichment hook. If the tool detects a likely PlcOpen XML artifact, it reports a `plcopen-assisted` extraction mode while still keeping native TwinCAT files as the active extraction baseline for the current release path.

## Publishing Targets

The CLI now turns `--publish-target` into a real output-preparation step instead of keeping it as metadata only.

Current target behavior:

- `local` keeps the standard local Sphinx build and also prepares a publish bundle with an `open_local_site.ps1` helper for direct workstation inspection
- `generic-static` prepares a host-agnostic static-site bundle from the built HTML output
- `github-pages` prepares the static bundle in a GitHub Pages oriented layout and adds `.nojekyll`
- `gitlab-pages` prepares the static bundle under `publish/gitlab-pages/public/`, so the nested `public/` directory can be used directly as the GitLab Pages artifact root

If `--skip-sphinx-build` is used, the target bundle is still created but only with a `publish_target.txt` note explaining that a publish-ready HTML site is not yet available.

Open review items do not block publication:

- publish-target preparation still completes when warnings or unresolved review items remain open;
- the CLI summary now prints the open review-item count and makes the warning-tolerant publish policy explicit;
- generated `project_overview` and `diagnostics` pages now expose the current review-workflow counts so publication does not hide unresolved issues.

## Parsed Declaration Output

Per-file pages now include a first parsed declaration view.

The current parser can expose:

- element kind and element name, including refined `STRUCT` and `ENUMERATE` kinds for recognized `TYPE` declarations;
- top-level `PROGRAM` declarations as first-class symbols;
- function return type when applicable;
- top-level element comments when they can be associated confidently;
- declaration attributes;
- declaration sections such as `VAR_INPUT`, `VAR_OUTPUT`, `VAR`, `STRUCT`, `ENUM`, and `VAR_GLOBAL CONSTANT`;
- parsed entries with type, address mapping, initial value, and nearby comments when the local association is straightforward;
- parser fallback notes when a declaration fragment is preserved as raw text instead of being normalized;
- warning notes for compact address syntax such as `AT%Q*`, which is parsed successfully but still flagged for source cleanup.

This parser is intentionally limited to declaration structure. It does not fully parse implementation bodies, cross-file symbol relationships, or full Structured Text semantics.

## Program Element Inventory Output

The generated site now also includes a first program-element-oriented page built from a normalized model across the extracted files.

The current `symbol_inventory` page exposes:

- the total number of top-level program elements;
- counts grouped by refined element kind;
- dedicated sections for enumerates, structs, global variables, functions, function blocks, and programs;
- folder-scoped tables inside those sections so project-wide folders and submodule-local folders stay distinct;
- links into dedicated detail pages;
- verified backlinks to the project overview, file inventory, library dependency page, and diagnostics page.

At the current stage, the normalized model is still intentionally conservative. It focuses on one primary top-level element per supported file and does not yet build full cross-references, deep type pages, or semantic type resolution across files.

In `release` mode, `symbol_inventory` is now treated as debug-facing support output and is hidden from the visible PLC landing-page navigation.

## Program Element Detail Pages

The generated site now includes dedicated pages under `symbols/` for normalized top-level program elements.

These pages currently expose:

- a declaration block rendered in a cleaner API-style signature format;
- a short description section built from symbol comments and semantic summaries;
- note-style clarification blocks when the extracted intent still needs manual interpretation;
- program-element overview metadata such as kind, source file, object type, and return type when applicable;
- the structural folder path of the owning top-level element;
- attached comments when present;
- top-level attributes;
- normalized members grouped under user-facing section titles such as `Parameters`, `In/Out Parameters`, `Returns`, `State Variables`, `Fields`, and `Values`;
- child methods and actions for POU-based program elements, with links to nested child pages;
- a link back to the source file page;
- direct navigation links back to the site index, project overview, file inventory, and program-element inventory.

The generated page-file names for program elements are intentionally bounded and hash-suffixed so that deeply nested TwinCAT projects still render successfully on Windows.

The current styling direction is intentionally closer to a software API reference than to a raw parser dump. `FUNCTION_BLOCK` and `PROGRAM` pages are still rendered with a class-like reference layout, but the visible `Declaration` signature now preserves the native TwinCAT declaration label such as `FUNCTION_BLOCK` or `PROGRAM` instead of using a generic `class` keyword. `FUNCTION`, `METHOD`, and `ACTION` pages remain callable-style reference pages.

This is still a first program-element-oriented reading layer. It does not yet provide deep type linking, backlinks, or usage/call relationships across elements.

## POU Method And Action Output

Per-file pages for `.TcPOU` sources now also expose a first inventory of child members declared inside the TwinCAT XML envelope.

The current output includes:

- method count and action count in the file summary;
- method names, folder paths, implementation presence, return type, and declaration-section counts;
- a short declaration preview for each extracted method;
- action names, folder paths, and implementation presence.
- nested method and action pages reachable from the parent symbol page.
- preserved ownership under the parent `FUNCTION_BLOCK` or `PROGRAM`, so child members remain grouped under the parent instead of appearing as independent top-level symbols.
- callable-member signatures rendered in a cleaner API-style form such as `FB_Motor.Init(...) -> BOOL`.
- file-page method and action inventories now keep declaration groups and previews visually inside the owning method/action block instead of exposing them as higher-level sibling headings.
- method-level comments where the declaration comment association is unambiguous.
- child pages with direct backlinks to the parent symbol page and source file page.

## Project Overview And File Inventory Output

The generated `project_overview` page now presents a high-level introduction plus a local `Site Index`.

The `Project Tree` section renders the analyzed folder and subfolder structure as a tree graph so the documentation immediately exposes the real project shape without mixing the landing page with diagnostic inventories, artifact counts, or review-workflow summaries.

The generated `file_inventory` page now mirrors the project structure more directly:

- TwinCAT source files are grouped by their real folder path;
- each folder gets its own file table;
- project-wide folders and submodule-local folders remain visibly separate;
- extra-language artifacts are grouped in dedicated language sections for Python, MATLAB, and C/C++ review decisions.

This step still does not parse implementation-body semantics for those child members.

## Semantic Summary Output

The generated site now includes a first conservative semantic layer for executable program elements.

The current semantic summaries are available for supported top-level `FUNCTION`, `FUNCTION_BLOCK`, and `PROGRAM` elements, as well as extracted `METHOD` and `ACTION` child pages.

This first pass currently exposes:

- a semantic status such as `described` or `clarification-needed`;
- a short purpose summary inferred from symbol kind, names, comments, and implementation evidence;
- a short behavior summary inferred from writes, calls, and coarse behavior categories;
- richer behavior wording when conditional or iterative control-flow markers are inferable from the implementation body;
- explicit `Inputs`, `Outputs`, `Side Effects`, and `Constraints` sections when they can be defended from declaration and implementation evidence;
- a compact evidence list showing the extracted writes, calls, inferred categories, and control-flow markers;
- explicit clarification requests when the code and comments are not sufficient to infer intent safely.

The current semantic layer is rule-based, tool-native, and intentionally conservative. It is meant to surface auditable evidence, not to fabricate confident explanations when the source is weak or ambiguous.

The current release contract is now explicit: semantic summaries are produced by repository-owned local analyzer code shipped with the CLI, the persisted workspace manifest records that contract as `tool-native`, and the supported release path must not rely on live Codex interpretation to generate documentation for the user.

## File And Project Semantic Output

The generated site now also includes a first semantic aggregation layer above the program-element pages.

Per-file pages now expose:

- a `File Semantic Summary` section;
- the inferred artifact kind and subsystem hint;
- a short purpose summary for why the file exists;
- a short responsibility summary derived from the normalized top-level program element and POU child members;
- a subsystem-role summary that classifies whether the file behaves more like orchestration, reusable controller logic, helper logic, or shared declarations;
- a collaboration summary that explains whether the file mainly supplies shared contracts, delegates behavior to child methods/actions, or calls other internal project symbols;
- evidence items showing the file path, element kind, child counts, reused program-element semantic purpose, and internal collaboration targets when available.

The `project_overview` page now also exposes:

- a `Project Semantic Summary` section;
- a short project-purpose summary;
- a lightweight subsystem breakdown inferred from extracted paths;
- a collaboration summary that explains how the main files cooperate, using internal call relationships when they can be evidenced safely;
- prominent executable program elements;
- collaboration-link bullets for the strongest inferred internal relationships;
- evidence items showing extracted file counts, executable-symbol counts, dominant subsystem groups, and collaboration-link counts;
- direct navigation links to the site index, inventories, dependency page, and diagnostics page.

## Navigation Surface

The generated site now has a first explicitly verified low-click navigation surface.

The current expected navigation journeys include:

- `index` -> grouped top-level branches for `Project Overview`, `PLC Reference`, optional `Safety Project`, optional `Drive Manager`, optional `Scope Project`, and optional `Extra`
- `Project Overview` -> visible branch for `Introduction`, `Installation`, `Guides`, `Examples`, and `Diagnostics` in `debug` mode
- `Introduction` -> local `Site Index` plus `Project Tree`, with diagnostic inventories intentionally moved out of the landing page
- `PLC Reference` -> one PLC landing page titled from the discovered `.plcproj` when available, with `Library Dependencies` shown before the grouped PLC reference sections
- `plc_overview` -> release-facing links for `Library Dependencies`, `Data Types And Globals`, `Programs`, `Function Blocks`, and `Functions`, with debug-only support pages such as `symbol_inventory`, `file_inventory`, and `twincat_project_artifacts` hidden from visible release navigation
- `Safety Project` -> one Safety landing page titled from the discovered `.splcproj`, followed by `Scheme / Diagram`, `Alias Devices`, and `Diagnostic` in `debug` mode only
- `Drive Manager` -> one landing page titled from the discovered `.tcdmproj`, followed by one page per configured drive and `Diagnostic` in `debug` mode only
- `Scope Project` -> one landing page titled from the discovered `.tcmproj`, followed by one page per parsed scope configuration
- optional `Safety Project`, `Drive Manager`, and `Scope Project` branches are now emitted only when the corresponding structured artifact content is actually present, so projects without parsed records no longer receive empty placeholder sections

The current hub-page layout is now intentionally contextual instead of using a generic `Navigation` heading everywhere:

- the PLC landing page is rendered with `Summary`, `Documentation`, and `Diagnostics` in debug-facing outputs
- `Diagnostics` on the PLC landing page exposes engineering-facing grouping data such as element kinds, folder groups, and `.plcproj` artifact status
- `Diagnostics`, `Program Element Inventory`, `File Inventory`, and `TwinCAT Project Artifacts` are intentionally hidden from the visible PLC landing-page navigation in `release`
- generic cross-links on other pages still use local link blocks where useful, while the overview subtree now labels its local block as `Site Index`
- `Data Types And Globals` now groups `Enumerates`, `Structs`, and `Global Variables` around standard PLC folders such as `DUTs` and `GLVs`, so intermediate engineering folders become nested subgroup headings instead of full raw path labels
- structural container folders such as `POUs` are intentionally hidden in those three data-type branches when they only add an empty-looking intermediate menu level, so the visible navigation jumps directly to the meaningful engineering subgroup such as `FB_KUKA_Control` or `CSV_Read_Write_main`
- `Programs` also hides the structural `POUs` container when it is only acting as a generic parent folder, so root-level PLC programs stay directly visible while meaningful deeper groups such as `NetBox` remain explicit submenu headings
- PLC-facing detail and support pages now avoid the generic `Related Pages` block and rely on the section tree plus direct structural links instead
- the Safety landing page is rendered with `Summary` and `Documentation`, while low-level artifact and parse detail lives under `Diagnostic`
- `Scheme / Diagram` follows the parsed `.sal` network structure and augments it with variable mapping and `.sal.diagram` layout coordinates when available
- `Alias Devices` groups `.sds` records and the Safety variables mapped through each alias device, with duplicate device labels disambiguated by SDS ID when needed
- `Diagnostic` for Safety is intentionally hidden from visible navigation in `release`
- the Drive Manager landing page is rendered with `Summary` and `Documentation`, while low-level artifact and parse detail lives under `drive_manager_diagnostics`
- each Drive Manager drive page is titled from the real drive item name and separates technical data, motor settings, encoder or feedback settings, and remaining configuration sections
- `drive_manager_diagnostics` is intentionally hidden from visible navigation in `release`
- the Scope landing page now uses the real scope-project title and links directly to the configured scopes
- each Scope page includes a short generated description plus the most relevant extracted signal names when available
- the `Extra` landing page acts as an inventory hub and links to one page per detected language family plus one page per extra artifact
- child symbol pages -> backlinks to the parent symbol page and source file page

The root index no longer exposes separate visible top-level menus named `Files` and `Program Elements`. Those detail pages remain reachable through PLC support pages and hidden Sphinx toctree coverage.

The root index also no longer uses a generic visible `Sections` bucket. The visible site structure is now grouped around domain-oriented captions so the navigation tree reads more like a technical documentation portal than a raw page dump.

Hidden Sphinx reachability for file-detail and symbol-detail pages is now attached to the relevant inventory pages instead of being accumulated under the root index. This keeps `Extra Artifacts` from accidentally acting like a visual container for unrelated PLC pages in exported navigation surfaces.

Diagnostic pages for Safety and Drive Manager are also emitted only when both conditions are true:

- the relevant structured artifact content exists
- `debug` visibility keeps those sections available

This remains a source-bundle-oriented verification layer. It confirms the intended navigation contract in the generated `.rst` output and is meant to keep the rendered Sphinx site from drifting into one-way page structures.

This remains a conservative implementation. It now explains first-pass collaboration between the main files, but it still does not infer a full project architecture or path-sensitive execution narrative from implementation bodies alone.

## Planned Semantic Documentation Direction

The next major semantic increments should harden and extend the current rule-based semantic layer rather than replacing it.

The next layers should cover:

- stronger tool-native release guarantees so shipped semantic extraction does not depend on Codex-assisted development workflows;
- deeper cross-file relationship inference beyond the current first-pass internal call links;
- richer architecture summaries that remain inspectable and conservative on real TwinCAT projects.

## Planned Review Workflow

The future product workflow should add a persistent review layer on top of the generated documentation.

The current repository now includes a first persistence scaffold for that review layer.
The current implementation already exposes the first usable command-line slice of that review layer.

What is already present:

- warnings persisted as review items in `workspace/workspace_state.json`;
- non-destructive resume loading in the CLI when `--clean-output` is not used;
- stable target keys for project, file, program element, and nested-element review targets;
- forward merge of persisted review-item status and notes across reruns.
- first CLI review commands to list items, inspect one item in detail, and update item status or notes.
- section-based curated override content that can persist multiple named documentation fragments under one tracked target.

What still needs to be added:

- per-warning resolution actions;
- incremental reprocessing that merges newly extracted code with prior curated documentation.

## First CLI Release Quality Bar

The repository now has a first documented packaging baseline, but the final CLI release still requires an explicit quality gate before it should be treated as supported.

The current minimum release bar should be read as:

- `pyproject.toml` remains valid and installable through `python -m pip install .`
- `requirements.txt` remains usable for editable development installation
- the installed console script `twincat-docs-generator` resolves to the repository CLI entry point
- the automated smoke, integration, golden-output, model-validation, and packaging-metadata tests pass
- the usage guide, backlog, and roadmap stay aligned with the actual release state
- the release notes or checklist clearly state what remains intentionally out of scope for the first CLI release
- the repository-owned release helper can build the `0.1.0` wheel and source archive from the publishable release tree

The current release checklist should cover at least these validations before a first supported CLI release is declared:

- install in a fresh Python 3.11 environment from the repository root
- run the CLI through the installed console script
- generate documentation successfully for at least `example/FB_Motor`
- run the core automated validation suite
- confirm that publish-target preparation still works for the supported static targets
- prepare and inspect the publishable-branch export so example submodules and internal development-only documents are absent from the release tree
- build the wheel from the publishable release tree and confirm that the release manifest records the expected version and artifact paths

## Expanded Example Validation

The example suite now covers multiple TwinCAT project shapes beyond `FB_Motor` and `CamLab`.

First validation results on the added repositories:

- `SettimoAsse`: `89` extracted files, `0` unsupported files, `62` diagnostics, full HTML build completed successfully
- `Cella`: `26` extracted files, `0` unsupported files, `34` diagnostics
- `TestRig`: `84` extracted files, `0` unsupported files, `127` diagnostics
- `ATI-FT-Sensor-TwinCAT`: `3` extracted files, `0` unsupported files, `34` diagnostics
- `KUKA_TwincatCommunication`: `7` extracted files, `0` unsupported files, `28` diagnostics

The repository has also been revalidated through clean end-to-end rebuilds of all bundled examples from an empty output state. This validation pass confirmed that the current renderer no longer produces broken optional artifact pages, empty diagnostics tables, or the recent reStructuredText formatting faults triggered by comment-heavy examples such as `Cella`.

The page-name limitation previously exposed by `SettimoAsse` is now resolved through shorter deterministic page identifiers for deeply nested program elements and child members.

## Planned Guide Sections

- richer input project expectations
- program-element documentation behavior
- persistent review-state workflow
- remote project acquisition workflow
- publishing target workflows
- future GUI workflow
