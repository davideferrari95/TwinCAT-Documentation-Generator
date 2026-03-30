# TwinCAT Structured Text Documentation Generator

## Overview

This repository is dedicated to automatic documentation generation for TwinCAT 3 projects, with initial focus on Structured Text source code and PLC-oriented project structure.

The target outcome is a workflow that can:

- inspect a TwinCAT project directory;
- extract project and code structure into an intermediate model;
- generate readable project documentation automatically;
- publish the generated output as a browsable documentation site;
- later evolve into a Windows-friendly GUI workflow for project selection and documentation refresh.

## Current Direction

The first approved implementation direction is:

1. Python-based extraction and parsing
2. Intermediate project model
3. Sphinx-oriented documentation generation
4. Static site output with selectable publishing targets

The current preferred presentation direction is `Sphinx + sphinx_rtd_theme`, using the `ur_rtde` documentation and API pages as the main style reference.

GitHub Pages is the preferred default hosting target because the expected TwinCAT projects already live on GitHub. The final tool should still allow users to keep output local or deploy the generated static site through other hosting workflows. Doxygen remains a possible compatibility layer or secondary export target, but not the first foundation of the project.

## TwinCAT Context

Beckhoff documents PlcOpen XML import and export through the TwinCAT Automation Interface. In this repository, PlcOpen XML is treated as an optional auto-detected augmentation source for extraction, while native TwinCAT project files remain the first CLI baseline.

Beckhoff also provides TE1030 as its official documentation-generation product and documents limited `reStructuredText` support for parts of the TwinCAT library-documentation workflow. This repository therefore targets a custom documentation pipeline focused on project-level documentation generation rather than a clone of Beckhoff's built-in documentation tooling.

## Repository Documentation

The internal project documentation lives under `doc/`.

Repository-owned documents should prefer paths relative to the project root so they remain stable across local directory renames and repository moves.

Main entry points:

- `doc/README.md`
- `doc/technical/2026-03-22/2026-03-22-11-40-25_context7_integration.md`
- `doc/technical/2026-03-22/2026-03-22-11-58-16_repository_bootstrap_and_twincat_documentation_architecture.md`

## Current Status

The repository now has a working command-line baseline with automated tests and a broader feature surface than the initial bootstrap documents described.

What is already implemented:

- project governance rules in `AGENTS.md`
- Codex environment integration with `Context7`
- project root detection and local project discovery
- remote Git project acquisition and follow-up generation
- first-pass extraction of TwinCAT source files and broader project-surface artifacts
- first-pass Structured Text declaration parsing with comment association
- normalized top-level symbol inventory with nested method and action pages
- first semantic summaries for symbols, files, and projects
- persistent workspace state, review-item workflow, and structured manual curation persistence
- Sphinx source generation, local HTML build support, and publish-target preparation
- a repository-owned publishable-branch preparation helper that exports a release-ready tree without example submodules or internal development-only documentation
- a repository-owned CLI release helper that builds the first `0.1.0` release artifacts from the publishable release surface
- repository-owned Sphinx documentation generation for the generator project itself
- automated smoke, parser, integration, golden-output, model-validation, and workspace tests

What is not implemented yet:

- richer non-ST artifact parsing beyond the current first-pass metadata extraction
- fully approved extra-language documentation workflow
- deployment automation for hosted publishing targets
- Windows GUI workflow

## Current CLI MVP

The current CLI baseline is no longer only a scaffold. It already supports:

- project root detection
- local project discovery
- remote Git acquisition
- lightweight TwinCAT file extraction
- broader project-artifact discovery and first-pass detail extraction
- minimal intermediate model generation
- reStructuredText page generation
- local Sphinx HTML build support
- publish-target preparation for `local`, `github-pages`, `generic-static`, and `gitlab-pages`
- persisted review-item management
- persisted manual documentation overrides, including section-based curated content
- repository-owned project documentation generation through `project-docs`

The implementation is still intentionally conservative in semantic depth, but it is already validated against multiple example projects and an automated test suite.

The generated source bundle now also includes a dedicated `twincat_project_artifacts` page for structured `.sln`, `.tsproj`, `.plcproj`, `.tmc`, and `.TcTTO` documentation when those artifacts are present in the inspected project.

See `doc/guide/project_usage_guide.md` for the detailed CLI surface and current workflow.

## Installation

The repository now exposes a packageable Python CLI through `pyproject.toml`.

Recommended local installation:

```powershell
python -m pip install -r requirements.txt
```

This installs the package in editable mode together with the current development/test extras.

After installation, the CLI can be invoked either through the historical repository entry point:

```powershell
python run_generator.py generate example/FB_Motor --output-root output/fb_motor_docs
```

or through the installed console script:

```powershell
twincat-docs-generator generate example/FB_Motor --output-root output/fb_motor_docs
```

The current supported runtime baseline is Python 3.11 or newer because the configuration loader relies on the standard-library `tomllib` module.

For release preparation on the maintainer side, the main branch now also includes a helper that exports a narrower publishable tree:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/prepare_publishable_branch.ps1 -ExportRoot output/publishable_branch -Force
```

The exported tree excludes example submodules, internal technical work documents, and other development-only assets while keeping the CLI package, tests, and usage guide.

The repository now also provides the maintainer-side helper that creates the first supported CLI release artifacts for version `0.1.0`:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/create_cli_release.ps1 -Version 0.1.0 -Force
```

That workflow validates the repository baseline, exports the publishable tree, builds the wheel, archives the release source tree, and writes the release manifest under `output/releases/`.

For maintainers who keep a separate public GitHub repository for release-facing source publication, the repository also provides a sync helper:

```powershell
powershell -ExecutionPolicy Bypass -File scripts/sync_public_release_repo.ps1 -PublicRepoRoot ..\\TwinCAT-ST-Documentation-Generator-public -Version 0.1.0 -Force
```

That helper copies only the generated `publishable_tree` into a separate public Git working tree and leaves commit/tag/push as explicit maintainer actions in the public repository.

## Planned Workflow

The intended long-term workflow is:

1. Select a TwinCAT project folder
2. Parse project and source structure
3. Generate documentation artifacts and review items
4. Curate unresolved warnings and optional manual overrides
5. Build or refresh the published site
6. Later wrap the workflow in a Windows GUI executable

## Sources Used For The Initial Direction

- Beckhoff TwinCAT Automation Interface
- Beckhoff TwinCAT PLC documentation
- Doxygen configuration and filter documentation
- Sphinx documentation and theme references
- GitHub Pages documentation

## Author

Davide Ferrari
