""" CLI Smoke Tests """

from dataclasses import replace
from pathlib import Path
from shutil import copytree
from contextlib import redirect_stdout
from io import StringIO
import json
import subprocess
import sys
import tempfile

import pytest


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SOURCE_ROOT = PROJECT_ROOT / "src"

if str(SOURCE_ROOT) not in sys.path:

    sys.path.insert(0, str(SOURCE_ROOT))

from twincat_docs_generator.cli import main
from twincat_docs_generator.model import resolve_absolute_path
from twincat_docs_generator.rst_renderer import (
    build_child_symbol_page_name,
    build_page_name,
    build_symbol_page_name,
    render_project,
    resolve_folder_display_titles,
)
from twincat_docs_generator.twincat_project import build_project_model, detect_project_root


# Test Generate Fb Motor Smoke
def test_generate_fb_motor_smoke(monkeypatch: pytest.MonkeyPatch) -> None:

    """ Test Generate Fb Motor Smoke """

    # Resolve Paths
    project_path = PROJECT_ROOT / "example" / "FB_Motor"
    with tempfile.TemporaryDirectory() as temporary_directory:

        output_root = Path(temporary_directory) / "fb_motor_docs"

        # Run Cli
        monkeypatch.setattr(
            sys,
            "argv",
            [
                "run_generator.py",
                "generate",
                str(project_path),
                "--output-root",
                str(output_root),
                "--skip-sphinx-build",
            ],
        )
        main()

        # Verify Output Structure
        assert (output_root / "source").is_dir(), "Expected generated source directory."
        assert (output_root / "debug").is_dir(), "Expected debug output directory."
        assert (output_root / "publish" / "local").is_dir(), "Expected local publish directory."
        assert (output_root / "workspace").is_dir(), "Expected workspace directory."

        # Verify Representative Files
        assert (output_root / "source" / "index.rst").is_file(), "Expected root Sphinx index source."
        assert (output_root / "source" / "project_overview.rst").is_file(), "Expected project overview page."
        assert (output_root / "source" / "project_faq.rst").is_file(), "Expected FAQ page."
        assert (output_root / "source" / "project_guides.rst").is_file(), "Expected guides page."
        assert (output_root / "source" / "project_installation.rst").is_file(), "Expected installation page."
        assert (output_root / "source" / "project_examples.rst").is_file(), "Expected examples page."
        assert (output_root / "source" / "twincat_project_artifacts.rst").is_file(), (
            "Expected dedicated TwinCAT project artifacts page."
        )
        assert not (output_root / "source" / "safety_project_artifacts.rst").exists(), (
            "Did not expect Safety pages when no structured Safety artifacts were extracted."
        )
        assert not (output_root / "source" / "safety_scheme.rst").exists(), (
            "Did not expect the Safety scheme page when no structured Safety artifacts were extracted."
        )
        assert not (output_root / "source" / "safety_alias_devices.rst").exists(), (
            "Did not expect the Safety alias-device page when no structured Safety artifacts were extracted."
        )
        assert not (output_root / "source" / "safety_diagnostics.rst").exists(), (
            "Did not expect the Safety diagnostics page when no structured Safety artifacts were extracted."
        )
        assert not (output_root / "source" / "drive_manager_artifacts.rst").exists(), (
            "Did not expect Drive Manager pages when no structured Drive Manager artifacts were extracted."
        )
        assert not (output_root / "source" / "scope_artifacts.rst").exists(), (
            "Did not expect Scope pages when no structured Scope artifacts were extracted."
        )
        assert (output_root / "source" / "symbol_inventory.rst").is_file(), "Expected symbol inventory page."
        assert (output_root / "publish" / "local" / "publish_target.txt").is_file(), "Expected publish target note."

        # Verify Workspace Manifest
        workspace_state_path = output_root / "workspace" / "workspace_state.json"
        assert workspace_state_path.is_file(), "Expected persisted workspace state."

        workspace_dictionary = json.loads(workspace_state_path.read_text(encoding="utf-8"))
        manifest_dictionary = workspace_dictionary["manifest"]

        assert manifest_dictionary["project_name"] == "FB_Motor", "Unexpected project name in workspace manifest."
        assert manifest_dictionary["publish_target"] == "local", "Unexpected publish target in workspace manifest."
        assert manifest_dictionary["site_mode"] == "debug", "Unexpected site mode in workspace manifest."
        assert manifest_dictionary["release_hidden_section_keys"] == ["diagnostics", "extra_artifacts"], (
            "Unexpected default release-hidden section keys in workspace manifest."
        )
        assert manifest_dictionary["generation_mode"] == "incremental", "Unexpected generation mode in workspace manifest."
        assert manifest_dictionary["resume_enabled"] is True, "Expected incremental resume mode in workspace manifest."
        assert manifest_dictionary["source_project_root"] == resolve_absolute_path(project_path), (
            "Expected normalized absolute project root in workspace manifest."
        )
        assert manifest_dictionary["generated_publish_dir"] == resolve_absolute_path(output_root / "publish" / "local"), (
            "Expected normalized absolute publish dir in workspace manifest."
        )
        assert "\\" not in manifest_dictionary["source_project_root"], "Expected normalized project root separators."
        assert "\\" not in manifest_dictionary["generated_publish_dir"], "Expected normalized publish dir separators."
        assert workspace_dictionary["tracked_targets"], "Expected tracked targets in workspace state."
        assert "review_items" in workspace_dictionary, "Expected review items in workspace state."


# Test Plc Overview Uses Contextual Hub Sections
def test_plc_overview_uses_contextual_hub_sections(monkeypatch: pytest.MonkeyPatch) -> None:

    """ Test Plc Overview Uses Contextual Hub Sections """

    project_path = PROJECT_ROOT / "example" / "FB_Motor"
    with tempfile.TemporaryDirectory() as temporary_directory:

        output_root = Path(temporary_directory) / "fb_motor_docs"

        monkeypatch.setattr(
            sys,
            "argv",
            [
                "run_generator.py",
                "generate",
                str(project_path),
                "--output-root",
                str(output_root),
                "--skip-sphinx-build",
            ],
        )
        main()

        plc_overview_text = (output_root / "source" / "plc_overview.rst").read_text(encoding="utf-8")
        assert "\nSummary\n" in plc_overview_text, "Expected the PLC landing page to expose a Summary section."
        assert "\nDocumentation\n" in plc_overview_text, "Expected the PLC landing page to expose a Documentation section."
        assert "\nDiagnostics\n" in plc_overview_text, "Expected the PLC landing page to expose a Diagnostics section."
        assert "\nElement Kinds\n" in plc_overview_text, "Expected PLC diagnostics to expose element-kind grouping."
        assert "\nFolder Groups\n" in plc_overview_text, "Expected PLC diagnostics to expose folder-group grouping."
        assert "\nNavigation\n" not in plc_overview_text, "Did not expect the generic Navigation heading on the PLC landing page."


# Test Generate With Config File
def test_generate_with_config_file(monkeypatch: pytest.MonkeyPatch) -> None:

    """ Test Generate With Config File """

    with tempfile.TemporaryDirectory() as temporary_directory:

        config_root = Path(temporary_directory)
        config_path = config_root / "generator.toml"
        project_path = (PROJECT_ROOT / "example" / "FB_Motor").resolve()
        output_root = config_root / "configured_docs"

        # Write Config
        config_path.write_text(
            "\n".join(
                [
                    "[generate]",
                    f'project_path = "{project_path.as_posix()}"',
                    'output_root = "configured_docs"',
                    'publish_target = "github-pages"',
                    'site_mode = "release"',
                    'release_hidden_section_keys = ["diagnostics", "plc_reference"]',
                    "skip_sphinx_build = true",
                    "clean_output = true",
                ]
            ),
            encoding="utf-8",
        )

        # Run Cli
        monkeypatch.setattr(
            sys,
            "argv",
            [
                "run_generator.py",
                "generate",
                "--config",
                str(config_path),
            ],
        )
        main()

        # Verify Config-Driven Output
        workspace_state_path = output_root / "workspace" / "workspace_state.json"
        assert workspace_state_path.is_file(), "Expected workspace state from config-driven generation."

        workspace_dictionary = json.loads(workspace_state_path.read_text(encoding="utf-8"))
        manifest_dictionary = workspace_dictionary["manifest"]

        assert manifest_dictionary["publish_target"] == "github-pages", "Expected config publish target in manifest."
        assert manifest_dictionary["site_mode"] == "release", "Expected config site mode in manifest."
        assert manifest_dictionary["release_hidden_section_keys"] == ["diagnostics", "plc_reference"], (
            "Expected config release-hidden section keys in manifest."
        )
        assert manifest_dictionary["generation_mode"] == "clean", "Expected config clean mode in manifest."
        assert manifest_dictionary["resume_enabled"] is False, "Expected clean mode to disable resume."
        assert manifest_dictionary["source_project_root"] == resolve_absolute_path(project_path), (
            "Expected normalized config-derived project path in manifest."
        )
        assert manifest_dictionary["generated_publish_dir"] == resolve_absolute_path(output_root / "publish" / "github-pages"), (
            "Expected normalized config-derived publish dir in manifest."
        )
        assert (output_root / "publish" / "github-pages" / "publish_target.txt").is_file(), "Expected GitHub Pages publish note."


# Test Cli Overrides Config File
def test_cli_arguments_override_config_file(monkeypatch: pytest.MonkeyPatch) -> None:

    """ Test Cli Arguments Override Config File """

    with tempfile.TemporaryDirectory() as temporary_directory:

        config_root = Path(temporary_directory)
        config_path = config_root / "generator.toml"
        configured_project_path = (PROJECT_ROOT / "example" / "FB_Motor").resolve()
        override_output_root = config_root / "override_docs"

        # Write Config
        config_path.write_text(
            "\n".join(
                [
                    "[generate]",
                    f'project_path = "{configured_project_path.as_posix()}"',
                    'output_root = "configured_docs"',
                    'publish_target = "github-pages"',
                    'site_mode = "release"',
                    'release_hidden_section_keys = ["diagnostics", "plc_reference"]',
                    "skip_sphinx_build = true",
                    "clean_output = true",
                ]
            ),
            encoding="utf-8",
        )

        # Run Cli
        monkeypatch.setattr(
            sys,
            "argv",
            [
                "run_generator.py",
                "generate",
                "--config",
                str(config_path),
                "--output-root",
                str(override_output_root),
                "--publish-target",
                "generic-static",
                "--site-mode",
                "debug",
                "--release-hidden-sections",
                "diagnostics",
                "extra_artifacts",
            ],
        )
        main()

        # Verify Cli Override Precedence
        workspace_state_path = override_output_root / "workspace" / "workspace_state.json"
        assert workspace_state_path.is_file(), "Expected workspace state from CLI override generation."

        workspace_dictionary = json.loads(workspace_state_path.read_text(encoding="utf-8"))
        manifest_dictionary = workspace_dictionary["manifest"]

        assert manifest_dictionary["publish_target"] == "generic-static", "Expected CLI publish target to override config."
        assert manifest_dictionary["site_mode"] == "debug", "Expected CLI site mode to override config."
        assert manifest_dictionary["release_hidden_section_keys"] == ["diagnostics", "extra_artifacts"], (
            "Expected CLI release-hidden section keys to override config."
        )
        assert manifest_dictionary["generation_mode"] == "clean", "Expected retained config clean mode in manifest."
        assert (override_output_root / "publish" / "generic-static" / "publish_target.txt").is_file(), "Expected generic static publish note."


# Test Generate With Windows Style Config Paths
def test_generate_with_windows_style_config_paths(monkeypatch: pytest.MonkeyPatch) -> None:

    """ Test Generate With Windows Style Config Paths """

    with tempfile.TemporaryDirectory() as temporary_directory:

        config_root = Path(temporary_directory)
        project_path = (PROJECT_ROOT / "example" / "FB_Motor").resolve()
        project_path_text = project_path.as_posix().replace("/", "\\")
        config_path = config_root / "generator.toml"
        output_root = config_root / "windows_style_docs"

        config_path.write_text(
            "\n".join(
                [
                    "[generate]",
                    f"project_path = '{project_path_text}'",
                    "output_root = 'windows_style_docs'",
                    "publish_target = 'local'",
                    "site_mode = 'debug'",
                    "release_hidden_section_keys = ['diagnostics']",
                    "skip_sphinx_build = true",
                ]
            ),
            encoding="utf-8",
        )

        monkeypatch.setattr(
            sys,
            "argv",
            [
                "run_generator.py",
                "generate",
                "--config",
                str(config_path),
            ],
        )
        main()

        workspace_dictionary = json.loads((output_root / "workspace" / "workspace_state.json").read_text(encoding="utf-8"))
        manifest_dictionary = workspace_dictionary["manifest"]

        assert manifest_dictionary["source_project_root"] == resolve_absolute_path(project_path), (
            "Expected normalized absolute project root from Windows-style config path."
        )
        assert manifest_dictionary["resolved_input_path"] == resolve_absolute_path(project_path), (
            "Expected normalized resolved input path from Windows-style config path."
        )
        assert manifest_dictionary["release_hidden_section_keys"] == ["diagnostics"], (
            "Expected Windows-style config file to preserve release-hidden section keys."
        )
        assert "\\" not in manifest_dictionary["source_project_root"], "Expected POSIX-style separators after normalization."
        assert "\\" not in manifest_dictionary["resolved_input_path"], "Expected POSIX-style separators after normalization."


# Test Generate Verbose Output
def test_generate_verbose_output(monkeypatch: pytest.MonkeyPatch) -> None:

    """ Test Generate Verbose Output """

    project_path = PROJECT_ROOT / "example" / "FB_Motor"
    with tempfile.TemporaryDirectory() as temporary_directory:

        output_root = Path(temporary_directory) / "fb_motor_docs"
        output_buffer = StringIO()

        monkeypatch.setattr(
            sys,
            "argv",
            [
                "run_generator.py",
                "--verbosity",
                "verbose",
                "generate",
                str(project_path),
                "--output-root",
                str(output_root),
                "--skip-sphinx-build",
            ],
        )
        with redirect_stdout(output_buffer):

            main()

        output_text = output_buffer.getvalue()
        assert "Command           : generate" in output_text, "Expected verbose command line in output."
        assert "Root Confidence   :" in output_text, "Expected verbose root-confidence line in output."
        assert "Extraction Mode   :" in output_text, "Expected verbose extraction-mode line in output."
        assert "Config Path       : <none>" in output_text, "Expected verbose config-path line in output."


# Test Generated Source Bundle Exposes Low Click Navigation
def test_generated_source_bundle_exposes_low_click_navigation(monkeypatch: pytest.MonkeyPatch) -> None:

    """ Test Generated Source Bundle Exposes Low Click Navigation """

    project_path = PROJECT_ROOT / "example" / "FB_Motor"
    detected_project_root = detect_project_root(project_path)

    with tempfile.TemporaryDirectory() as temporary_directory:

        output_root = Path(temporary_directory) / "fb_motor_docs"

        monkeypatch.setattr(
            sys,
            "argv",
            [
                "run_generator.py",
                "generate",
                str(project_path),
                "--output-root",
                str(output_root),
                "--skip-sphinx-build",
            ],
        )
        main()

        project_model = build_project_model(detected_project_root, output_root, "local")
        index_text = (output_root / "source" / "index.rst").read_text(encoding="utf-8")
        file_inventory_text = (output_root / "source" / "file_inventory.rst").read_text(encoding="utf-8")
        project_artifacts_text = (output_root / "source" / "twincat_project_artifacts.rst").read_text(encoding="utf-8")
        symbol_inventory_text = (output_root / "source" / "symbol_inventory.rst").read_text(encoding="utf-8")
        diagnostics_text = (output_root / "source" / "diagnostics" / "index.rst").read_text(encoding="utf-8")
        plc_text = (output_root / "source" / "plc_overview.rst").read_text(encoding="utf-8")
        faq_text = (output_root / "source" / "project_faq.rst").read_text(encoding="utf-8")

        assert "project_overview" in index_text, "Expected root index link to project overview."
        assert "plc_overview" in index_text, "Expected root index link to the PLC section."
        assert ":caption: Project Overview" in index_text, "Expected grouped project-overview navigation."
        assert ":caption: PLC Reference" in index_text, "Expected grouped PLC reference navigation."
        assert "   project_installation" in index_text, "Expected Project Overview navigation to expose Installation."
        assert "   project_guides" in index_text, "Expected Project Overview navigation to expose Guides."
        assert "   project_examples" in index_text, "Expected Project Overview navigation to expose Examples."
        assert "   diagnostics/index" in index_text, "Expected debug navigation to expose Diagnostics under Project Overview."
        assert "file_inventory" not in index_text, (
            "Expected file inventory to belong to the PLC subtree instead of the root index."
        )
        assert "   twincat_project_artifacts" not in index_text, (
            "Expected the root index to defer detailed PLC subtree entries to the PLC landing page."
        )
        assert "symbol_inventory" not in index_text, (
            "Expected symbol inventory to belong to the PLC subtree instead of the root index."
        )
        assert ":hidden:" not in index_text, (
            "Expected root index to avoid a generic hidden toctree now that hidden reachability moved closer to owning pages."
        )
        assert "   files/" not in index_text, "Expected file detail page reachability to move out of the root hidden toctree."
        assert "   symbols/" not in index_text, "Expected symbol detail page reachability to move out of the root hidden toctree."
        assert ":caption: Files" not in index_text, "Expected root index to avoid a duplicate visible Files menu."
        assert ":caption: Program Elements" not in index_text, "Expected root index to avoid a duplicate visible Program Elements menu."
        assert "   files/" in file_inventory_text, "Expected file detail page reachability under the file inventory page."
        assert "   symbols/" in symbol_inventory_text, "Expected symbol detail page reachability under the symbol inventory page."
        assert "\nSummary\n" in plc_text, "Expected PLC section to expose the contextual Summary hub block."
        assert "Related Pages" not in plc_text, "Expected the PLC landing page to avoid a generic Related Pages block."
        assert ":doc:`Library Dependencies <library_dependencies>`" in plc_text, (
            "Expected PLC section to place Library Dependencies at the beginning of the documentation block."
        )
        assert plc_text.index(":doc:`Library Dependencies <library_dependencies>`") < plc_text.index(
            ":doc:`Data Types And Globals <plc_data_types>`"
        ), "Expected Library Dependencies to appear before the PLC data references."
        assert "project_faq" in (output_root / "source" / "project_overview.rst").read_text(encoding="utf-8"), (
            "Expected Introduction to own the local overview subtree."
        )
        project_overview_text = (output_root / "source" / "project_overview.rst").read_text(encoding="utf-8")
        assert "Site Index" in project_overview_text, "Expected Introduction to rename local navigation to Site Index."
        assert "Related Pages" not in project_overview_text, "Expected the generic Related Pages heading to be removed."
        assert ":doc:`Installation <project_installation>`" in project_overview_text, (
            "Expected Introduction to link to the Installation support page."
        )
        assert ":doc:`Guides <project_guides>`" in project_overview_text, (
            "Expected Introduction to link to the Guides support page."
        )
        assert ":doc:`Examples <project_examples>`" in project_overview_text, (
            "Expected Introduction to link to the Examples support page."
        )
        assert ":ref:`Project Tree <project-overview-project-tree>`" in project_overview_text, (
            "Expected Introduction to expose Project Tree inside the local site index."
        )
        assert "Main files collaborate through explicit internal call relationships" in project_overview_text, (
            "Expected Introduction to expose the richer project-level collaboration summary."
        )
        assert "Project Name:" not in project_overview_text, (
            "Expected Introduction to avoid diagnostic metadata fields."
        )
        assert "Folder Groups" not in project_overview_text, (
            "Expected folder-group diagnostics to move out of Introduction."
        )
        assert "Top-Level Program Elements By Kind" not in project_overview_text, (
            "Expected element-kind diagnostics to move out of Introduction."
        )
        assert "Python MATLAB C++ Artifacts" not in project_overview_text, (
            "Expected extra-artifact diagnostics to move out of Introduction."
        )
        assert "plc_function_blocks" in plc_text, "Expected PLC landing page to own the local PLC subtree."
        assert (output_root / "source" / "project_installation.rst").is_file(), (
            "Expected the overview subtree to include an installation page."
        )
        assert ":doc:`Data Types And Globals <plc_data_types>`" in plc_text, (
            "Expected PLC section to link to grouped PLC data references."
        )
        assert ":doc:`Introduction <../project_overview>`" in diagnostics_text, (
            "Expected diagnostics backlink to overview."
        )
        assert "Folder Groups" in diagnostics_text, "Expected Diagnostics to own folder-group diagnostics."
        assert "Top-Level Program Elements By Kind" in diagnostics_text, (
            "Expected Diagnostics to own element-kind diagnostics."
        )
        assert "Extra Artifacts" in diagnostics_text, "Expected Diagnostics to own extra-artifact diagnostics."
        assert ".. toctree::" not in faq_text, (
            "Expected support pages to avoid local self-referential hidden toctrees."
        )
        assert "Related Pages" not in file_inventory_text, "Expected file inventory to avoid a generic Related Pages block."
        assert "Related Pages" not in symbol_inventory_text, "Expected symbol inventory to avoid a generic Related Pages block."
        assert "Related Pages" not in project_artifacts_text, "Expected TwinCAT project artifacts to avoid a generic Related Pages block."
        assert "Project Tree" in (output_root / "source" / "project_overview.rst").read_text(encoding="utf-8"), (
            "Expected introduction page to expose the folder tree section."
        )
        assert "Function Blocks" in symbol_inventory_text, (
            "Expected symbol inventory to split function blocks into a dedicated section."
        )
        assert "Global Variables" in symbol_inventory_text, (
            "Expected symbol inventory to split global variables into a dedicated section."
        )
        assert "TwinCAT Files By Folder" in file_inventory_text, (
            "Expected file inventory to group files by folder structure."
        )

        sample_symbol = next(
            normalized_symbol for normalized_symbol in project_model.normalized_symbols if normalized_symbol.child_symbols
        )
        symbol_page_name = build_symbol_page_name(sample_symbol)
        child_page_name = build_child_symbol_page_name(sample_symbol, sample_symbol.child_symbols[0])
        file_page_name = build_page_name(sample_symbol.source_relative_path)

        symbol_page_text = (output_root / "source" / "symbols" / f"{symbol_page_name}.rst").read_text(encoding="utf-8")
        child_page_text = (output_root / "source" / "symbols" / f"{child_page_name}.rst").read_text(encoding="utf-8")
        file_page_text = (output_root / "source" / "files" / f"{file_page_name}.rst").read_text(encoding="utf-8")

        assert "Related Pages" not in symbol_page_text, "Expected symbol page to avoid a generic Related Pages block."
        assert "Related Pages" not in file_page_text, "Expected file page to avoid a generic Related Pages block."
        assert "Related Pages" not in child_page_text, "Expected child symbol page to avoid a generic Related Pages block."
        assert f"Parent Element: :doc:`../symbols/{symbol_page_name}`" in child_page_text, (
            "Expected child page backlink to parent symbol page."
        )
        assert child_page_name not in symbol_inventory_text, (
            "Expected child symbol pages to stay reachable from their parent symbol pages, not the global inventory."
        )
        assert "Folder Path:" in symbol_page_text, "Expected symbol page to expose the structural folder path."
        assert "Folder Path:" in file_page_text, "Expected file page to expose the structural folder path."
        assert "Declaration" in symbol_page_text, "Expected symbol page to expose an API-style declaration block."
        assert "Description" in symbol_page_text, "Expected symbol page to expose a description section."
        assert "Semantic Summary" in symbol_page_text, "Expected symbol page to expose the structured semantic summary block."
        assert "Parameters" in symbol_page_text, "Expected symbol page to expose API-style parameter labeling."
        assert "VAR_INPUT" not in symbol_page_text, "Expected raw VAR_INPUT section labels to be hidden on symbol pages."
        assert "Declaration" in child_page_text, "Expected child symbol page to expose an API-style declaration block."
        assert "Parameters" in child_page_text, "Expected child symbol page to expose API-style parameter labeling."
        assert "Method Declaration Summary" not in file_page_text, (
            "Expected file-page method content to avoid leaking method-local headings to the page level."
        )
        assert "Method Declaration Preview" not in file_page_text, (
            "Expected file-page method previews to stay inside the method block instead of becoming page headings."
        )


# Test Safety Project Uses Structured TwinSafe Navigation
def test_safety_project_uses_structured_twinsafe_navigation(monkeypatch: pytest.MonkeyPatch) -> None:

    """ Test Safety Project Uses Structured TwinSafe Navigation """

    project_path = PROJECT_ROOT / "example" / "CamLab"
    with tempfile.TemporaryDirectory() as temporary_directory:

        debug_output_root = Path(temporary_directory) / "camlab_debug_docs"
        release_output_root = Path(temporary_directory) / "camlab_release_docs"

        monkeypatch.setattr(
            sys,
            "argv",
            [
                "run_generator.py",
                "generate",
                str(project_path),
                "--output-root",
                str(debug_output_root),
                "--skip-sphinx-build",
            ],
        )
        main()

        monkeypatch.setattr(
            sys,
            "argv",
            [
                "run_generator.py",
                "generate",
                str(project_path),
                "--output-root",
                str(release_output_root),
                "--skip-sphinx-build",
                "--site-mode",
                "release",
            ],
        )
        main()

        debug_index_text = (debug_output_root / "source" / "index.rst").read_text(encoding="utf-8")
        debug_landing_text = (debug_output_root / "source" / "safety_project_artifacts.rst").read_text(encoding="utf-8")
        debug_scheme_text = (debug_output_root / "source" / "safety_scheme.rst").read_text(encoding="utf-8")
        debug_alias_devices_text = (debug_output_root / "source" / "safety_alias_devices.rst").read_text(encoding="utf-8")
        debug_diagnostics_text = (debug_output_root / "source" / "safety_diagnostics.rst").read_text(encoding="utf-8")
        release_landing_text = (release_output_root / "source" / "safety_project_artifacts.rst").read_text(encoding="utf-8")

        assert ":caption: Safety Project" in debug_index_text, "Expected a visible Safety Project branch in CamLab."
        assert debug_landing_text.startswith("ProgSafety\n"), (
            "Expected the landing page title to use the real safety-project name."
        )
        assert ":doc:`Scheme / Diagram <safety_scheme>`" in debug_landing_text, (
            "Expected the Safety landing page to expose the scheme page."
        )
        assert ":doc:`Alias Devices <safety_alias_devices>`" in debug_landing_text, (
            "Expected the Safety landing page to expose the alias-device page."
        )
        assert ":doc:`Diagnostic <safety_diagnostics>`" in debug_landing_text, (
            "Expected the Safety landing page to expose diagnostics in debug mode."
        )
        assert "Network1" in debug_scheme_text, "Expected the scheme page to expose TwinSAFE networks."
        assert "FBEstop1 (safeEstop)" in debug_scheme_text, (
            "Expected the scheme page to expose parsed TwinSAFE function blocks."
        )
        assert "Diagram Bounds:" in debug_scheme_text, (
            "Expected the scheme page to include diagram layout coordinates from `.sal.diagram`."
        )
        assert "Variable Mapping" in debug_scheme_text, "Expected the scheme page to expose variable mapping."
        assert "group-port=//ErrAck" in debug_scheme_text, (
            "Expected the scheme page to keep mapped group-port references."
        )
        assert "Alias Devices" in debug_alias_devices_text, "Expected the alias-device page title."
        assert "FSoE Master CMD" in debug_alias_devices_text, "Expected parsed alias-device names on the alias page."
        assert "In (SDS 1)" in debug_alias_devices_text, "Expected duplicate alias-device names to be disambiguated."
        assert "Safety Variables" in debug_alias_devices_text, "Expected alias devices to list mapped Safety variables."
        assert "Artifact Category Counts" in debug_diagnostics_text, (
            "Expected Safety diagnostics to own artifact-facing engineering detail."
        )
        assert "TwinSafeGroup1.sal" in debug_diagnostics_text, (
            "Expected diagnostics to expose the parsed Safety logic artifact."
        )
        assert ":doc:`Diagnostic <safety_diagnostics>`" not in release_landing_text, (
            "Expected release mode to hide Safety diagnostics from the visible landing page."
        )
        assert not (release_output_root / "source" / "safety_diagnostics.rst").exists(), (
            "Expected release mode to skip the Safety diagnostics page."
        )


# Test Drive Manager Uses Project And Drive Centered Navigation
def test_drive_manager_uses_project_and_drive_centered_navigation(monkeypatch: pytest.MonkeyPatch) -> None:

    """ Test Drive Manager Uses Project And Drive Centered Navigation """

    project_path = PROJECT_ROOT / "example" / "CamLab"
    with tempfile.TemporaryDirectory() as temporary_directory:

        debug_output_root = Path(temporary_directory) / "camlab_debug_docs"
        release_output_root = Path(temporary_directory) / "camlab_release_docs"

        monkeypatch.setattr(
            sys,
            "argv",
            [
                "run_generator.py",
                "generate",
                str(project_path),
                "--output-root",
                str(debug_output_root),
                "--skip-sphinx-build",
            ],
        )
        main()

        monkeypatch.setattr(
            sys,
            "argv",
            [
                "run_generator.py",
                "generate",
                str(project_path),
                "--output-root",
                str(release_output_root),
                "--skip-sphinx-build",
                "--site-mode",
                "release",
            ],
        )
        main()

        debug_index_text = (debug_output_root / "source" / "index.rst").read_text(encoding="utf-8")
        debug_landing_text = (debug_output_root / "source" / "drive_manager_artifacts.rst").read_text(encoding="utf-8")
        debug_drive_text = (
            debug_output_root / "source" / "drive_manager_drive_manager_2_drive_13_ax5206_0000_0215_tcdmdrv.rst"
        ).read_text(encoding="utf-8")
        debug_diagnostics_text = (debug_output_root / "source" / "drive_manager_diagnostics.rst").read_text(encoding="utf-8")
        release_landing_text = (release_output_root / "source" / "drive_manager_artifacts.rst").read_text(encoding="utf-8")

        assert ":caption: Drive Manager" in debug_index_text, "Expected a visible Drive Manager branch in CamLab."
        assert debug_landing_text.startswith("Drive Manager 2\n"), (
            "Expected the Drive Manager landing page to use the real project title."
        )
        assert "Drive Manager Artifacts" not in debug_landing_text, (
            "Expected the generic Drive Manager Artifacts title to be removed."
        )
        assert ":doc:`Drive 13 (AX5206-0000-0215) <drive_manager_drive_manager_2_drive_13_ax5206_0000_0215_tcdmdrv>`" in debug_landing_text, (
            "Expected the landing page to expose a dedicated page per drive."
        )
        assert ":doc:`Diagnostic <drive_manager_diagnostics>`" in debug_landing_text, (
            "Expected Drive Manager diagnostics to be visible in debug mode."
        )
        assert debug_drive_text.startswith("Drive 13 (AX5206-0000-0215)\n"), (
            "Expected the drive page title to use the real drive name."
        )
        assert "Technical Data" in debug_drive_text, "Expected a dedicated technical-data section on drive pages."
        assert "Motor Settings" in debug_drive_text, "Expected motor settings on drive pages."
        assert "Encoder Settings" in debug_drive_text, "Expected encoder settings on drive pages."
        assert "Configuration" in debug_drive_text, "Expected remaining drive configuration on drive pages."
        assert "AM3072-0K20-0000" in debug_drive_text, "Expected motor technical data extracted from the drive payload."
        assert "Heid#EQN1325-2048S-5V-E2.1" in debug_drive_text, "Expected encoder data extracted from the drive payload."
        assert "Artifact Category Counts" in debug_diagnostics_text, (
            "Expected Drive Manager diagnostics to own artifact-facing engineering detail."
        )
        assert ":doc:`Diagnostic <drive_manager_diagnostics>`" not in release_landing_text, (
            "Expected release mode to hide Drive Manager diagnostics from the visible landing page."
        )
        assert not (release_output_root / "source" / "drive_manager_diagnostics.rst").exists(), (
            "Expected release mode to skip the Drive Manager diagnostics page."
        )


# Test Scope Project Uses Scope Centered Navigation
def test_scope_project_uses_scope_centered_navigation(monkeypatch: pytest.MonkeyPatch) -> None:

    """ Test Scope Project Uses Scope Centered Navigation """

    project_path = PROJECT_ROOT / "example" / "CamLab"
    with tempfile.TemporaryDirectory() as temporary_directory:

        output_root = Path(temporary_directory) / "camlab_docs"

        monkeypatch.setattr(
            sys,
            "argv",
            [
                "run_generator.py",
                "generate",
                str(project_path),
                "--output-root",
                str(output_root),
                "--skip-sphinx-build",
            ],
        )
        main()

        index_text = (output_root / "source" / "index.rst").read_text(encoding="utf-8")
        scope_landing_text = (output_root / "source" / "scope_artifacts.rst").read_text(encoding="utf-8")
        scope_page_text = (
            output_root / "source" / "scope_yt_scope_project1_yt_scope_project_tcscopex.rst"
        ).read_text(encoding="utf-8")

        assert ":caption: Scope Project" in index_text, "Expected a visible Scope Project branch in CamLab."
        assert scope_landing_text.startswith("YT Scope Project1\n"), (
            "Expected the Scope landing page to use the real scope-project title."
        )
        assert "Scope Artifacts" not in scope_landing_text, "Expected the generic Scope Artifacts title to be removed."
        assert ":doc:`Scope Project <scope_yt_scope_project1_yt_scope_project_tcscopex>`" in scope_landing_text, (
            "Expected the Scope landing page to expose a child page for the configured scope."
        )
        assert scope_page_text.startswith("Scope Project\n"), "Expected the child scope page to use the real scope title."
        assert "Description" in scope_page_text, "Expected the child scope page to expose a description."
        assert "Signals" in scope_page_text, "Expected the child scope page to expose scope signals."
        assert "DriveFeedback_Velocity" in scope_page_text, (
            "Expected the child scope page to include representative measured signals."
        )


# Test Release Site Mode Hides Diagnostics Navigation
def test_release_site_mode_hides_diagnostics_navigation(monkeypatch: pytest.MonkeyPatch) -> None:

    """ Test Release Site Mode Hides Diagnostics Navigation """

    project_path = PROJECT_ROOT / "example" / "FB_Motor"

    with tempfile.TemporaryDirectory() as temporary_directory:

        output_root = Path(temporary_directory) / "fb_motor_docs"

        monkeypatch.setattr(
            sys,
            "argv",
            [
                "run_generator.py",
                "generate",
                str(project_path),
                "--output-root",
                str(output_root),
                "--site-mode",
                "release",
                "--skip-sphinx-build",
            ],
        )
        main()

        index_text = (output_root / "source" / "index.rst").read_text(encoding="utf-8")
        project_overview_text = (output_root / "source" / "project_overview.rst").read_text(encoding="utf-8")
        workspace_dictionary = json.loads((output_root / "workspace" / "workspace_state.json").read_text(encoding="utf-8"))

        assert "diagnostics/index" not in index_text, "Expected release site mode to hide diagnostics from the root index."
        assert ":doc:`Diagnostics <diagnostics/index>`" not in project_overview_text, (
            "Expected release site mode to hide diagnostics from section navigation links."
        )
        assert "Engineering-facing extraction diagnostics remain outside the release-facing overview surface." in project_overview_text, (
            "Expected release Introduction copy to avoid linking to hidden diagnostics."
        )
        release_plc_text = (output_root / "source" / "plc_overview.rst").read_text(encoding="utf-8")
        assert "\nDiagnostics\n" not in release_plc_text, "Expected release PLC landing page to hide diagnostics."
        assert "symbol_inventory" not in release_plc_text, "Expected release PLC landing page to hide Program Element Inventory."
        assert "file_inventory" not in release_plc_text, "Expected release PLC landing page to hide File Inventory."
        assert "twincat_project_artifacts" not in release_plc_text, (
            "Expected release PLC landing page to hide TwinCAT artifact debug pages."
        )
        assert workspace_dictionary["manifest"]["site_mode"] == "release", (
            "Expected persisted workspace manifest to record release site mode."
        )
        assert workspace_dictionary["manifest"]["release_hidden_section_keys"] == ["diagnostics", "extra_artifacts"], (
            "Expected default release-hidden section keys in the persisted workspace manifest."
        )
        assert workspace_dictionary["manifest"]["semantic_runtime_mode"] == "tool-native", (
            "Expected workspace manifest to record tool-native semantic generation."
        )
        assert workspace_dictionary["manifest"]["semantic_analyzer_kind"] == "rule-based-local", (
            "Expected workspace manifest to record the shipped semantic analyzer kind."
        )
        assert workspace_dictionary["manifest"]["semantic_codex_runtime_required"] is False, (
            "Expected workspace manifest to confirm that Codex runtime is not required."
        )
        assert workspace_dictionary["manifest"]["semantic_release_ready"] is True, (
            "Expected workspace manifest to confirm release-ready semantic generation."
        )
        assert "Semantic summaries are generated by repository-owned local analyzer rules" in project_overview_text, (
            "Expected the project overview to state the tool-native semantic contract."
        )


# Test Release Hidden Sections Can Hide Visible Groups
def test_release_hidden_sections_hide_selected_visible_groups(monkeypatch: pytest.MonkeyPatch) -> None:

    """ Test Release Hidden Sections Hide Selected Visible Groups """

    project_path = PROJECT_ROOT / "example" / "FB_Motor"

    with tempfile.TemporaryDirectory() as temporary_directory:

        output_root = Path(temporary_directory) / "fb_motor_docs"

        monkeypatch.setattr(
            sys,
            "argv",
            [
                "run_generator.py",
                "generate",
                str(project_path),
                "--output-root",
                str(output_root),
                "--site-mode",
                "release",
                "--release-hidden-sections",
                "diagnostics",
                "plc_reference",
                "drive_manager",
                "--skip-sphinx-build",
            ],
        )
        main()

        index_text = (output_root / "source" / "index.rst").read_text(encoding="utf-8")
        workspace_dictionary = json.loads((output_root / "workspace" / "workspace_state.json").read_text(encoding="utf-8"))

        assert ":caption: PLC Reference" not in index_text, "Expected release-hidden sections to hide the visible PLC branch."
        assert ":caption: Drive Manager" not in index_text, "Expected release-hidden sections to hide the visible Drive Manager branch."
        assert "plc_overview" in index_text, "Expected hidden toctree reachability to keep PLC pages covered."
        assert workspace_dictionary["manifest"]["release_hidden_section_keys"] == ["diagnostics", "plc_reference", "drive_manager"], (
            "Expected persisted workspace manifest to record the explicit release-hidden sections."
        )


# Test Camlab Plc Reference Uses Plc Project Identity And Grouped Dut Navigation
def test_camlab_plc_reference_uses_plc_project_identity_and_grouped_dut_navigation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:

    """ Test Camlab Plc Reference Uses Plc Project Identity And Grouped Dut Navigation """

    project_path = PROJECT_ROOT / "example" / "CamLab"

    with tempfile.TemporaryDirectory() as temporary_directory:

        output_root = Path(temporary_directory) / "camlab_docs"

        monkeypatch.setattr(
            sys,
            "argv",
            [
                "run_generator.py",
                "generate",
                str(project_path),
                "--output-root",
                str(output_root),
                "--skip-sphinx-build",
            ],
        )
        main()

        plc_text = (output_root / "source" / "plc_overview.rst").read_text(encoding="utf-8")
        data_types_text = (output_root / "source" / "plc_data_types.rst").read_text(encoding="utf-8")
        programs_text = (output_root / "source" / "plc_programs.rst").read_text(encoding="utf-8")
        function_blocks_text = (output_root / "source" / "plc_function_blocks.rst").read_text(encoding="utf-8")
        functions_text = (output_root / "source" / "plc_functions.rst").read_text(encoding="utf-8")

        assert plc_text.startswith("CamLabPLC\n========="), "Expected the PLC landing page title to use the plcproj name."
        assert "MotorController/CamLabPLC/CamLabPLC.plcproj" in plc_text, (
            "Expected PLC diagnostics to expose the owning plc-project artifact."
        )
        assert "Related Pages" not in data_types_text, "Expected grouped PLC data page to avoid a generic Related Pages block."
        assert "Related Pages" not in programs_text, "Expected Programs page to avoid a generic Related Pages block."
        assert "Related Pages" not in function_blocks_text, "Expected Function Blocks page to avoid a generic Related Pages block."
        assert "Related Pages" not in functions_text, "Expected Functions page to avoid a generic Related Pages block."
        assert "CSV-Read_Write" in data_types_text, (
            "Expected CSV Read-Write DUT content to collapse under a dedicated intermediate submenu."
        )
        assert "FB_Motor" in data_types_text, "Expected nested DUT content to group under the owning FB_Motor submenu."
        assert "\nPrograms\n--------" not in programs_text, "Expected Programs page to avoid a redundant Programs subsection."
        assert "\nFunction Blocks\n---------------" not in function_blocks_text, (
            "Expected Function Blocks page to avoid a redundant same-name subsection."
        )
        assert "\nFunctions\n---------" not in functions_text, (
            "Expected Functions page to avoid a redundant same-name subsection."
        )


# Test Cella Plc Data Types Hide Structural Pous Container Groups
def test_cella_plc_data_types_hide_structural_pous_container_groups(
    monkeypatch: pytest.MonkeyPatch,
) -> None:

    """ Test Cella Plc Data Types Hide Structural Pous Container Groups """

    project_path = PROJECT_ROOT / "example" / "Cella"

    with tempfile.TemporaryDirectory() as temporary_directory:

        output_root = Path(temporary_directory) / "cella_docs"

        monkeypatch.setattr(
            sys,
            "argv",
            [
                "run_generator.py",
                "generate",
                str(project_path),
                "--output-root",
                str(output_root),
                "--skip-sphinx-build",
            ],
        )
        main()

        data_types_text = (output_root / "source" / "plc_data_types.rst").read_text(encoding="utf-8")

        assert "\nEnumerates\n----------\n\nPOUs\n^^^^" not in data_types_text, (
            "Expected Enumerates to hide the structural POUs container."
        )
        assert "\nStructs\n-------\n\nPOUs\n^^^^" not in data_types_text, (
            "Expected Structs to hide the structural POUs container."
        )
        assert "\nGlobal Variables\n----------------\n\nPOUs\n^^^^" not in data_types_text, (
            "Expected Global Variables to hide the structural POUs container."
        )
        assert "CSV_Read_Write_main" in data_types_text, (
            "Expected Enumerates and global-variable content to stay grouped under the meaningful CSV_Read_Write_main label."
        )
        assert "FB_KUKA_Control" in data_types_text, (
            "Expected Enumerates and structs to stay grouped under the meaningful FB_KUKA_Control label."
        )


# Test Cella Plc Programs Hide Structural Pous Container Groups
def test_cella_plc_programs_hide_structural_pous_container_groups(
    monkeypatch: pytest.MonkeyPatch,
) -> None:

    """ Test Cella Plc Programs Hide Structural Pous Container Groups """

    project_path = PROJECT_ROOT / "example" / "Cella"

    with tempfile.TemporaryDirectory() as temporary_directory:

        output_root = Path(temporary_directory) / "cella_docs"

        monkeypatch.setattr(
            sys,
            "argv",
            [
                "run_generator.py",
                "generate",
                str(project_path),
                "--output-root",
                str(output_root),
                "--skip-sphinx-build",
            ],
        )
        main()

        programs_text = (output_root / "source" / "plc_programs.rst").read_text(encoding="utf-8")

        assert "\nPOUs\n^^^^" not in programs_text, (
            "Expected Programs to hide the structural POUs container."
        )
        assert "``MAIN``" in programs_text, (
            "Expected root-level programs under POUs to remain visible after the structural container is hidden."
        )
        assert "``P_RobotMasterMode``" in programs_text, (
            "Expected root-level programs under POUs to remain visible after the structural container is hidden."
        )
        assert "\nNetBox\n^^^^^^" in programs_text, (
            "Expected meaningful deeper program groups to remain visible."
        )


# Test Declaration Signatures Use Twincat Native Labels
def test_declaration_signatures_use_twincat_native_labels(
    monkeypatch: pytest.MonkeyPatch,
) -> None:

    """ Test Declaration Signatures Use Twincat Native Labels """

    project_path = PROJECT_ROOT / "example" / "Cella"

    with tempfile.TemporaryDirectory() as temporary_directory:

        output_root = Path(temporary_directory) / "cella_docs"

        monkeypatch.setattr(
            sys,
            "argv",
            [
                "run_generator.py",
                "generate",
                str(project_path),
                "--output-root",
                str(output_root),
                "--skip-sphinx-build",
            ],
        )
        main()

        program_page_text = (output_root / "source" / "symbols" / "p_robotmastermode_program_33ee1b0356ed.rst").read_text(encoding="utf-8")
        function_block_page_text = (output_root / "source" / "symbols" / "fb_kukaclient_function_block_203a0173edb9.rst").read_text(encoding="utf-8")
        enum_page_text = (output_root / "source" / "symbols" / "e_kukacase_enumerate_4c4e248fecba.rst").read_text(encoding="utf-8")
        struct_page_text = (output_root / "source" / "symbols" / "st_kukafromrobot_struct_101e56c5ed90.rst").read_text(encoding="utf-8")
        global_page_text = (output_root / "source" / "symbols" / "global_variables_var_global_67401eb354b5.rst").read_text(encoding="utf-8")

        assert "PROGRAM P_RobotMasterMode" in program_page_text, (
            "Expected PROGRAM pages to use the native TwinCAT declaration label."
        )
        assert "class P_RobotMasterMode" not in program_page_text, (
            "Expected PROGRAM pages to stop using the generic class label."
        )
        assert "FUNCTION_BLOCK FB_KukaClient" in function_block_page_text, (
            "Expected FUNCTION_BLOCK pages to use the native TwinCAT declaration label."
        )
        assert "class FB_KukaClient" not in function_block_page_text, (
            "Expected FUNCTION_BLOCK pages to stop using the generic class label."
        )
        assert "ENUMERATE E_KukaCase" in enum_page_text, (
            "Expected enumerate pages to use the native TwinCAT declaration label."
        )
        assert "STRUCT ST_KukaFromRobot" in struct_page_text, (
            "Expected struct pages to use the native TwinCAT declaration label."
        )
        assert "VAR_GLOBAL Global_variables" in global_page_text, (
            "Expected global-variable pages to use the native TwinCAT declaration label."
        )


# Test Folder Display Titles Prefer Leaf Labels
def test_folder_display_titles_prefer_leaf_labels() -> None:

    """ Test Folder Display Titles Prefer Leaf Labels """

    display_titles = resolve_folder_display_titles(
        [
            "MotorController/CamLabPLC/CSV Read-Write",
            "MotorController/CamLabPLC/FB_Motor",
            "A/Shared",
            "B/Shared",
        ]
    )

    assert display_titles["MotorController/CamLabPLC/CSV Read-Write"] == "CSV Read-Write", (
        "Expected unique leaf folder names to be used as display labels."
    )
    assert display_titles["MotorController/CamLabPLC/FB_Motor"] == "FB_Motor", (
        "Expected unique leaf folder names to be used as display labels."
    )
    assert display_titles["A/Shared"] == "A/Shared", (
        "Expected duplicate leaf folder names to fall back to the full path for disambiguation."
    )
    assert display_titles["B/Shared"] == "B/Shared", (
        "Expected duplicate leaf folder names to fall back to the full path for disambiguation."
    )


# Test Extra Artifact Decision Workflow Persists And Reappears On Regeneration
def test_extra_artifact_decision_workflow_persists_and_reappears_on_regeneration(
    monkeypatch: pytest.MonkeyPatch,
) -> None:

    """ Test Extra Artifact Decision Workflow Persists And Reappears On Regeneration """

    project_path = PROJECT_ROOT / "example" / "FB_Motor"

    with tempfile.TemporaryDirectory() as temporary_directory:

        output_root = Path(temporary_directory) / "fb_motor_docs"

        monkeypatch.setattr(
            sys,
            "argv",
            [
                "run_generator.py",
                "generate",
                str(project_path),
                "--output-root",
                str(output_root),
                "--skip-sphinx-build",
            ],
        )
        main()

        workspace_dictionary = json.loads((output_root / "workspace" / "workspace_state.json").read_text(encoding="utf-8"))
        review_item = next(
            review_item
            for review_item in workspace_dictionary["review_items"]
            if review_item["review_kind"] == "extra-artifact-documentation-decision"
        )

        monkeypatch.setattr(
            sys,
            "argv",
            [
                "run_generator.py",
                "review-update",
                "--output-root",
                str(output_root),
                "--review-key",
                review_item["review_key"],
                "--status",
                "resolved",
                "--extra-artifact-decision",
                "general-summary-only",
            ],
        )
        main()

        updated_workspace_dictionary = json.loads((output_root / "workspace" / "workspace_state.json").read_text(encoding="utf-8"))
        updated_review_item = next(
            persisted_review_item
            for persisted_review_item in updated_workspace_dictionary["review_items"]
            if persisted_review_item["review_key"] == review_item["review_key"]
        )
        assert updated_review_item["extra_artifact_decision"] == "general-summary-only", (
            "Expected persisted review item decision after explicit review update."
        )

        monkeypatch.setattr(
            sys,
            "argv",
            [
                "run_generator.py",
                "generate",
                str(project_path),
                "--output-root",
                str(output_root),
                "--skip-sphinx-build",
            ],
        )
        main()

        regenerated_workspace_dictionary = json.loads((output_root / "workspace" / "workspace_state.json").read_text(encoding="utf-8"))
        regenerated_review_item = next(
            persisted_review_item
            for persisted_review_item in regenerated_workspace_dictionary["review_items"]
            if persisted_review_item["review_key"] == review_item["review_key"]
        )
        diagnostics_text = (output_root / "source" / "diagnostics" / "index.rst").read_text(encoding="utf-8")

        assert regenerated_review_item["extra_artifact_decision"] == "general-summary-only", (
            "Expected extra artifact decision to survive incremental regeneration."
        )
        assert "decision=``general-summary-only``" in diagnostics_text, (
            "Expected Diagnostics to expose the persisted extra artifact decision state."
        )
        assert "Approved For General Summary" in diagnostics_text, (
            "Expected Diagnostics to expose explicit extra-artifact governance counts."
        )
        extra_artifacts_text = (output_root / "source" / "extra_artifacts.rst").read_text(encoding="utf-8")
        detailed_page_paths = list((output_root / "source" / "extra_artifacts").glob("*.rst"))
        assert "Inventory" in extra_artifacts_text, (
            "Expected extra-artifact landing page to expose the unified inventory section."
        )
        assert detailed_page_paths, (
            "Expected all extra artifacts to generate dedicated detail pages regardless of governance status."
        )


# Test Detailed Extra Artifact Approval Generates Dedicated Page
def test_detailed_extra_artifact_approval_generates_dedicated_page(
    monkeypatch: pytest.MonkeyPatch,
) -> None:

    """ Test Detailed Extra Artifact Approval Generates Dedicated Page """

    project_path = PROJECT_ROOT / "example" / "FB_Motor"

    with tempfile.TemporaryDirectory() as temporary_directory:

        output_root = Path(temporary_directory) / "fb_motor_docs"

        monkeypatch.setattr(
            sys,
            "argv",
            [
                "run_generator.py",
                "generate",
                str(project_path),
                "--output-root",
                str(output_root),
                "--site-mode",
                "release",
                "--release-hidden-sections",
                "diagnostics",
                "--skip-sphinx-build",
            ],
        )
        main()

        workspace_dictionary = json.loads((output_root / "workspace" / "workspace_state.json").read_text(encoding="utf-8"))
        review_item = next(
            review_item
            for review_item in workspace_dictionary["review_items"]
            if review_item["review_kind"] == "extra-artifact-documentation-decision"
        )

        monkeypatch.setattr(
            sys,
            "argv",
            [
                "run_generator.py",
                "review-update",
                "--output-root",
                str(output_root),
                "--review-key",
                review_item["review_key"],
                "--status",
                "resolved",
                "--extra-artifact-decision",
                "detailed-documentation-approved",
            ],
        )
        main()

        monkeypatch.setattr(
            sys,
            "argv",
            [
                "run_generator.py",
                "generate",
                str(project_path),
                "--output-root",
                str(output_root),
                "--site-mode",
                "release",
                "--release-hidden-sections",
                "diagnostics",
                "--skip-sphinx-build",
            ],
        )
        main()

        index_text = (output_root / "source" / "index.rst").read_text(encoding="utf-8")
        extra_artifacts_text = (output_root / "source" / "extra_artifacts.rst").read_text(encoding="utf-8")
        detailed_page_paths = list((output_root / "source" / "extra_artifacts").glob("*.rst"))
        assert ":caption: Extra" in index_text, (
            "Expected release navigation to expose the renamed Extra branch."
        )
        assert "Inventory" in extra_artifacts_text, (
            "Expected extra-artifact landing page to expose the unified inventory section."
        )
        assert detailed_page_paths, (
            "Expected extra artifacts to generate dedicated child pages."
        )
        detailed_page_text = detailed_page_paths[0].read_text(encoding="utf-8")
        assert "Documentation Scope" in detailed_page_text, (
            "Expected extra-artifact detail page to describe the current documentation contract."
        )


# Test Manual Override Workflow Persists And Reappears On Regeneration
def test_manual_override_workflow_persists_and_reappears_on_regeneration(
    monkeypatch: pytest.MonkeyPatch,
) -> None:

    """ Test Manual Override Workflow Persists And Reappears On Regeneration """

    project_path = PROJECT_ROOT / "example" / "FB_Motor"

    with tempfile.TemporaryDirectory() as temporary_directory:

        output_root = Path(temporary_directory) / "fb_motor_docs"

        monkeypatch.setattr(
            sys,
            "argv",
            [
                "run_generator.py",
                "generate",
                str(project_path),
                "--output-root",
                str(output_root),
                "--skip-sphinx-build",
            ],
        )
        main()

        workspace_dictionary = json.loads((output_root / "workspace" / "workspace_state.json").read_text(encoding="utf-8"))
        project_target = next(
            tracked_target
            for tracked_target in workspace_dictionary["tracked_targets"]
            if tracked_target["target_kind"] == "project"
        )

        monkeypatch.setattr(
            sys,
            "argv",
            [
                "run_generator.py",
                "override-update",
                "--output-root",
                str(output_root),
                "--target-key",
                project_target["target_key"],
                "--override-text",
                "Curated summary from workspace.",
            ],
        )
        main()

        updated_workspace_dictionary = json.loads((output_root / "workspace" / "workspace_state.json").read_text(encoding="utf-8"))
        persisted_override = next(
            manual_override
            for manual_override in updated_workspace_dictionary["manual_overrides"]
            if manual_override["target_key"] == project_target["target_key"]
        )
        assert persisted_override["override_text"] == "Curated summary from workspace.", (
            "Expected override text to be persisted in workspace state."
        )
        assert persisted_override["merge_status"] == "preserved", "Expected newly persisted override to be preserved."

        monkeypatch.setattr(
            sys,
            "argv",
            [
                "run_generator.py",
                "generate",
                str(project_path),
                "--output-root",
                str(output_root),
                "--skip-sphinx-build",
            ],
        )
        main()

        diagnostics_text = (output_root / "source" / "diagnostics" / "index.rst").read_text(encoding="utf-8")
        assert "Curated Documentation Override" in diagnostics_text, (
            "Expected Diagnostics to expose the manual override section."
        )
        assert "Curated summary from workspace." in diagnostics_text, (
            "Expected Diagnostics to include the persisted override text."
        )
        assert "Preserved Overrides" in diagnostics_text, (
            "Expected Diagnostics to expose manual-override preservation counts."
        )


# Test Structured Override Sections Persist And Render On Regeneration
def test_structured_override_sections_persist_and_render_on_regeneration(
    monkeypatch: pytest.MonkeyPatch,
) -> None:

    """ Test Structured Override Sections Persist And Render On Regeneration """

    project_path = PROJECT_ROOT / "example" / "FB_Motor"

    with tempfile.TemporaryDirectory() as temporary_directory:

        output_root = Path(temporary_directory) / "fb_motor_docs"

        monkeypatch.setattr(
            sys,
            "argv",
            [
                "run_generator.py",
                "generate",
                str(project_path),
                "--output-root",
                str(output_root),
                "--skip-sphinx-build",
            ],
        )
        main()

        workspace_dictionary = json.loads((output_root / "workspace" / "workspace_state.json").read_text(encoding="utf-8"))
        project_target = next(
            tracked_target
            for tracked_target in workspace_dictionary["tracked_targets"]
            if tracked_target["target_kind"] == "project"
        )

        monkeypatch.setattr(
            sys,
            "argv",
            [
                "run_generator.py",
                "override-update",
                "--output-root",
                str(output_root),
                "--target-key",
                project_target["target_key"],
                "--section-name",
                "Summary",
                "--override-text",
                "Curated summary section.",
            ],
        )
        main()

        monkeypatch.setattr(
            sys,
            "argv",
            [
                "run_generator.py",
                "override-update",
                "--output-root",
                str(output_root),
                "--target-key",
                project_target["target_key"],
                "--section-name",
                "Open Questions",
                "--override-text",
                "Clarify the commissioning sequence.",
            ],
        )
        main()

        updated_workspace_dictionary = json.loads((output_root / "workspace" / "workspace_state.json").read_text(encoding="utf-8"))
        persisted_override = next(
            manual_override
            for manual_override in updated_workspace_dictionary["manual_overrides"]
            if manual_override["target_key"] == project_target["target_key"]
        )
        assert len(persisted_override["curated_sections"]) == 2, (
            "Expected structured override updates to persist multiple curated sections."
        )

        monkeypatch.setattr(
            sys,
            "argv",
            [
                "run_generator.py",
                "generate",
                str(project_path),
                "--output-root",
                str(output_root),
                "--skip-sphinx-build",
            ],
        )
        main()

        diagnostics_text = (output_root / "source" / "diagnostics" / "index.rst").read_text(encoding="utf-8")
        assert "Curated Documentation Override" in diagnostics_text, (
            "Expected diagnostics output to keep the curated override section."
        )
        assert "\nSummary\n" in diagnostics_text, (
            "Expected structured curated section headings to render in diagnostics output."
        )
        assert "Curated summary section." in diagnostics_text, (
            "Expected the first curated section content to render."
        )
        assert "Clarify the commissioning sequence." in diagnostics_text, (
            "Expected the second curated section content to render."
        )


# Test Cella Symbol Comments Escape Rst Pipes And Empty Extra Page Is Omitted
def test_cella_symbol_comments_escape_rst_pipes_and_empty_extra_page_is_omitted(
    monkeypatch: pytest.MonkeyPatch,
) -> None:

    """ Test Cella Symbol Comments Escape Rst Pipes And Empty Extra Page Is Omitted """

    project_path = PROJECT_ROOT / "example" / "Cella"

    with tempfile.TemporaryDirectory() as temporary_directory:

        output_root = Path(temporary_directory) / "cella_docs"

        monkeypatch.setattr(
            sys,
            "argv",
            [
                "run_generator.py",
                "generate",
                str(project_path),
                "--output-root",
                str(output_root),
                "--skip-sphinx-build",
            ],
        )
        main()

        symbol_page_paths = list((output_root / "source" / "symbols").glob("st_kukafromrobot_struct_*.rst"))
        assert symbol_page_paths, "Expected generated ST_KukaFromRobot symbol page for the Cella example."

        symbol_page_text = symbol_page_paths[0].read_text(encoding="utf-8")

        assert "$PRO\\_NAME1[] \\| $PRO\\_STATE1 \\|$STOPMESS" in symbol_page_text, (
            "Expected RST-sensitive pipe characters in symbol prose to be escaped."
        )
        assert not (output_root / "source" / "extra_artifacts.rst").exists(), (
            "Expected empty extra-artifact inventories to avoid generating an unreachable landing page."
        )


# Test Render Project Prunes Stale Extra Artifact Outputs
def test_render_project_prunes_stale_extra_artifact_outputs() -> None:

    """ Test Render Project Prunes Stale Extra Artifact Outputs """

    project_path = PROJECT_ROOT / "example" / "FB_Motor"

    with tempfile.TemporaryDirectory() as temporary_directory:

        output_root = Path(temporary_directory) / "fb_motor_docs"
        project_model = build_project_model(project_path, output_root, publish_target="local")

        render_project(project_model, output_root)

        source_dir = output_root / "source"
        assert (source_dir / "extra_artifacts.rst").is_file(), (
            "Expected an extra-artifact landing page when extra artifacts are present."
        )
        assert list(source_dir.glob("extra_*.rst")), "Expected language-level extra-artifact pages."
        assert list((source_dir / "extra_artifacts").glob("*.rst")), "Expected extra-artifact detail pages."

        empty_extra_model = replace(project_model, extra_artifact_records=[])
        render_project(empty_extra_model, output_root)

        remaining_language_pages = [
            language_page_path
            for language_page_path in source_dir.glob("extra_*.rst")
            if language_page_path.stem != "extra_artifacts"
        ]
        assert not (source_dir / "extra_artifacts.rst").exists(), (
            "Expected stale extra-artifact landing pages to be removed during incremental regeneration."
        )
        assert not remaining_language_pages, (
            "Expected stale language-level extra-artifact pages to be removed during incremental regeneration."
        )
        assert not list((source_dir / "extra_artifacts").glob("*.rst")), (
            "Expected stale extra-artifact detail pages to be removed during incremental regeneration."
        )


# Test Release Extra Artifact Branch Renders When Section Is Visible
def test_release_extra_artifact_branch_renders_when_section_is_visible(
    monkeypatch: pytest.MonkeyPatch,
) -> None:

    """ Test Release Extra Artifact Branch Renders When Section Is Visible """

    project_path = PROJECT_ROOT / "example" / "FB_Motor"

    with tempfile.TemporaryDirectory() as temporary_directory:

        output_root = Path(temporary_directory) / "fb_motor_docs"

        monkeypatch.setattr(
            sys,
            "argv",
            [
                "run_generator.py",
                "generate",
                str(project_path),
                "--output-root",
                str(output_root),
                "--site-mode",
                "release",
                "--release-hidden-sections",
                "diagnostics",
                "--skip-sphinx-build",
            ],
        )
        main()

        index_text = (output_root / "source" / "index.rst").read_text(encoding="utf-8")
        extra_artifacts_text = (output_root / "source" / "extra_artifacts.rst").read_text(encoding="utf-8")

        assert ":caption: Extra" in index_text, (
            "Expected release navigation to expose the renamed Extra branch when the section is visible."
        )
        assert "All detected extra-language artifacts are documented" in extra_artifacts_text, (
            "Expected extra-artifact page contract to document the always-documented inventory model."
        )


# Test Publish Remains Available With Open Review Items
def test_publish_remains_available_with_open_review_items(
    monkeypatch: pytest.MonkeyPatch,
) -> None:

    """ Test Publish Remains Available With Open Review Items """

    project_path = PROJECT_ROOT / "example" / "FB_Motor"

    with tempfile.TemporaryDirectory() as temporary_directory:

        output_root = Path(temporary_directory) / "fb_motor_docs"
        output_buffer = StringIO()

        monkeypatch.setattr(
            sys,
            "argv",
            [
                "run_generator.py",
                "generate",
                str(project_path),
                "--output-root",
                str(output_root),
                "--publish-target",
                "generic-static",
                "--skip-sphinx-build",
            ],
        )
        with redirect_stdout(output_buffer):

            main()

        output_text = output_buffer.getvalue()
        diagnostics_text = (output_root / "source" / "diagnostics" / "index.rst").read_text(encoding="utf-8")

        assert (output_root / "publish" / "generic-static").is_dir(), (
            "Expected publish target preparation to succeed even with open review items."
        )
        assert "Review Items Open :" in output_text, "Expected CLI summary to expose open review-item count."
        assert "Publish Policy    : allowed with open review items" in output_text, (
            "Expected CLI summary to state the warning-tolerant publish policy."
        )
        assert "Open Warnings" in diagnostics_text, (
            "Expected diagnostics page to expose unresolved review-item counts."
        )
        assert "Review Workflow Summary" in diagnostics_text, (
            "Expected Diagnostics to expose review workflow counts."
        )
        assert "publication remains allowed even when review items stay open" in diagnostics_text, (
            "Expected diagnostics page to expose the warning-tolerant publish policy."
        )


# Test GitLab Pages Target Prepares Nested Public Bundle
def test_gitlab_pages_publish_target_prepares_nested_public_bundle(monkeypatch: pytest.MonkeyPatch) -> None:

    """ Test GitLab Pages Target Prepares Nested Public Bundle """

    project_path = PROJECT_ROOT / "example" / "FB_Motor"

    with tempfile.TemporaryDirectory() as temporary_directory:

        output_root = Path(temporary_directory) / "fb_motor_docs"

        monkeypatch.setattr(
            sys,
            "argv",
            [
                "run_generator.py",
                "generate",
                str(project_path),
                "--output-root",
                str(output_root),
                "--publish-target",
                "gitlab-pages",
                "--skip-sphinx-build",
            ],
        )
        main()

        workspace_dictionary = json.loads((output_root / "workspace" / "workspace_state.json").read_text(encoding="utf-8"))
        manifest_dictionary = workspace_dictionary["manifest"]
        publish_note_text = (output_root / "publish" / "gitlab-pages" / "publish_target.txt").read_text(encoding="utf-8")

        assert manifest_dictionary["publish_target"] == "gitlab-pages", "Expected GitLab Pages publish target in manifest."
        assert manifest_dictionary["generated_publish_dir"] == resolve_absolute_path(output_root / "publish" / "gitlab-pages"), (
            "Expected normalized GitLab Pages publish dir in manifest."
        )
        assert (output_root / "publish" / "gitlab-pages" / "publish_target.txt").is_file(), (
            "Expected GitLab Pages publish note."
        )
        assert "Publish Target: gitlab-pages" in publish_note_text, "Expected GitLab Pages publish target note."


# Test GitLab Pages Bundle Uses Public Artifact Root
def test_prepare_gitlab_pages_bundle_uses_public_artifact_root() -> None:

    """ Test Prepare GitLab Pages Bundle Uses Public Artifact Root """

    from twincat_docs_generator.sphinx_builder import prepare_publish_target

    with tempfile.TemporaryDirectory() as temporary_directory:

        output_root = Path(temporary_directory) / "publish_ready_docs"
        build_root = output_root / "_build" / "html"
        build_root.mkdir(parents=True, exist_ok=True)
        (build_root / "index.html").write_text("<html><body>site</body></html>\n", encoding="utf-8")
        (build_root / "asset.txt").write_text("asset\n", encoding="utf-8")

        publish_root = prepare_publish_target(output_root, "gitlab-pages")

        assert publish_root == output_root / "publish" / "gitlab-pages", "Expected publish root for GitLab Pages target."
        assert (publish_root / "public" / "index.html").is_file(), "Expected GitLab Pages bundle entry point under public/."
        assert (publish_root / "public" / "asset.txt").is_file(), "Expected copied static asset under public/."
        assert not (publish_root / "index.html").exists(), "Expected GitLab Pages root to keep HTML nested under public/."
        instruction_text = (publish_root / "publish_target.txt").read_text(encoding="utf-8")
        assert "Bundle Root:" in instruction_text, "Expected publish instructions to expose the nested bundle root."
        assert "public" in instruction_text, "Expected GitLab Pages note to mention the public artifact directory."


# Test Project Discover Lists Example Candidates
def test_project_discover_lists_example_candidates(monkeypatch: pytest.MonkeyPatch) -> None:

    """ Test Project Discover Lists Example Candidates """

    output_buffer = StringIO()

    monkeypatch.setattr(
        sys,
        "argv",
        [
            "run_generator.py",
            "project-discover",
            str(PROJECT_ROOT / "example"),
        ],
    )
    with redirect_stdout(output_buffer):

        main()

    output_text = output_buffer.getvalue()
    assert "Project Candidates:" in output_text, "Expected project-discover summary output."
    assert "candidate | name=FB_Motor" in output_text, "Expected FB_Motor in discovered example candidates."
    assert "candidate | name=CamLab" in output_text, "Expected CamLab in discovered example candidates."


# Test Project Discover Works On A Concrete Project Root
def test_project_discover_works_on_concrete_project_root(monkeypatch: pytest.MonkeyPatch) -> None:

    """ Test Project Discover Works On A Concrete Project Root """

    output_buffer = StringIO()

    monkeypatch.setattr(
        sys,
        "argv",
        [
            "run_generator.py",
            "project-discover",
            str(PROJECT_ROOT / "example" / "FB_Motor"),
        ],
    )
    with redirect_stdout(output_buffer):

        main()

    output_text = output_buffer.getvalue()
    assert "Project Candidates: 1" in output_text, "Expected a single candidate on a direct project root."
    assert "candidate | name=FB_Motor" in output_text, "Expected the direct project root to be reported."


# Test Project Acquire Clones And Generates Documentation
def test_project_acquire_clones_and_generates_documentation(monkeypatch: pytest.MonkeyPatch) -> None:

    """ Test Project Acquire Clones And Generates Documentation """

    with tempfile.TemporaryDirectory() as temporary_directory:

        temporary_root = Path(temporary_directory)
        source_repository_root = temporary_root / "source_repo"
        clone_root = temporary_root / "clones"
        output_root = temporary_root / "acquired_docs"
        output_buffer = StringIO()

        copytree(PROJECT_ROOT / "example" / "FB_Motor", source_repository_root)
        git_metadata_path = source_repository_root / ".git"
        if git_metadata_path.exists():

            git_metadata_path.unlink()

        subprocess.run(["git", "init"], cwd=source_repository_root, check=True, capture_output=True, text=True)
        subprocess.run(
            ["git", "config", "user.email", "codex@example.local"],
            cwd=source_repository_root,
            check=True,
            capture_output=True,
            text=True,
        )
        subprocess.run(
            ["git", "config", "user.name", "Codex Test"],
            cwd=source_repository_root,
            check=True,
            capture_output=True,
            text=True,
        )
        subprocess.run(["git", "add", "."], cwd=source_repository_root, check=True, capture_output=True, text=True)
        subprocess.run(
            ["git", "commit", "-m", "Initial import"],
            cwd=source_repository_root,
            check=True,
            capture_output=True,
            text=True,
        )

        monkeypatch.setattr(
            sys,
            "argv",
            [
                "run_generator.py",
                "project-acquire",
                str(source_repository_root),
                "--clone-root",
                str(clone_root),
                "--output-root",
                str(output_root),
                "--skip-sphinx-build",
            ],
        )
        with redirect_stdout(output_buffer):

            main()

        output_text = output_buffer.getvalue()
        cloned_project_root = clone_root / "source_repo"

        assert cloned_project_root.is_dir(), "Expected cloned repository directory."
        assert (cloned_project_root / ".git").is_dir(), "Expected cloned repository Git metadata."
        assert (output_root / "source" / "project_overview.rst").is_file(), "Expected generated documentation after acquisition."
        assert "Repository URL    :" in output_text, "Expected acquisition summary in CLI output."
        assert "Cloned Project    :" in output_text, "Expected cloned project path in CLI output."
        assert "Project Root      :" in output_text, "Expected generation summary after acquisition."


# Test Missing Generate Arguments
def test_generate_requires_project_path_and_output_root(monkeypatch: pytest.MonkeyPatch) -> None:

    """ Test Missing Generate Arguments """

    monkeypatch.setattr(
        sys,
        "argv",
        [
            "run_generator.py",
            "generate",
        ],
    )

    with pytest.raises(AssertionError, match="requires project_path"):

        main()


# Test Generate Help Reflects Config-Aware Requirements
def test_generate_help_reflects_config_aware_requirements(monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]) -> None:

    """ Test Generate Help Reflects Config-Aware Requirements """

    monkeypatch.setattr(
        sys,
        "argv",
        [
            "run_generator.py",
            "generate",
            "--help",
        ],
    )

    with pytest.raises(SystemExit):

        main()

    help_text = capsys.readouterr().out
    assert "Required unless provided by config." in help_text, "Expected config-aware help text for generate arguments."
