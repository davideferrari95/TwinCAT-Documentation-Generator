""" RST Renderer """

from pathlib import Path
import hashlib
import json
import re

from twincat_docs_generator.model import (
    DriveManagerParameterRecord,
    DriveManagerSectionRecord,
    DriveManagerArtifactDetailRecord,
    FileSemanticSummary,
    SafetyAliasDeviceIoRecord,
    SafetyFunctionBlockRecord,
    SafetyGroupAliasPortRecord,
    SafetyNetworkRecord,
    SafetyPortRecord,
    NormalizedChildSymbol,
    ProjectExtraArtifactRecord,
    RELEASE_VISIBLE_EXTRA_ARTIFACT_DECISIONS,
    SafetyProjectArtifactDetailRecord,
    SafetyVariableRecord,
    SafetyVariableUsageRecord,
    ScopeArtifactDetailRecord,
    TwinCATLibraryDependencyRecord,
    TwinCATPouActionRecord,
    TwinCATPouMethodRecord,
    NormalizedTopLevelSymbol,
    ProjectSemanticSummary,
    SemanticDescription,
    STDeclarationEntry,
    STDeclarationSection,
    STParsedDeclaration,
    TwinCATProjectArtifactDetailRecord,
    TwinCATProjectFileRecord,
    TwinCATProjectModel,
    TwinCATFileRecord,
)
from twincat_docs_generator.workspace_state import (
    WorkspaceState,
    summarize_extra_artifact_decisions,
    summarize_manual_override_merge_statuses,
    summarize_review_items,
)

SECTION_UNDERLINE = "="
SUBSECTION_UNDERLINE = "-"
MAX_SYMBOL_PAGE_STEM_LENGTH = 72
PRIMARY_SYMBOL_KIND_ORDER = [
    "ENUMERATE",
    "STRUCT",
    "VAR_GLOBAL",
    "FUNCTION",
    "FUNCTION_BLOCK",
    "PROGRAM",
]
PRIMARY_SYMBOL_KIND_TITLES = {
    "ENUMERATE": "Enumerates",
    "STRUCT": "Structs",
    "VAR_GLOBAL": "Global Variables",
    "FUNCTION": "Functions",
    "FUNCTION_BLOCK": "Function Blocks",
    "PROGRAM": "Programs",
}
CLASS_LIKE_SYMBOL_KINDS = {"FUNCTION_BLOCK", "PROGRAM"}
CALLABLE_SYMBOL_KINDS = {"FUNCTION", "METHOD", "ACTION"}
TWINCAT_DECLARATION_SIGNATURE_LABELS = {
    "PROGRAM": "PROGRAM",
    "FUNCTION_BLOCK": "FUNCTION_BLOCK",
    "FUNCTION": "FUNCTION",
    "STRUCT": "STRUCT",
    "ENUMERATE": "ENUMERATE",
    "VAR_GLOBAL": "VAR_GLOBAL",
}
PLC_SYMBOL_GROUP_BASE_FOLDERS = {
    "ENUMERATE": "DUTs",
    "STRUCT": "DUTs",
    "VAR_GLOBAL": "GLVs",
}
PLC_TREE_GROUP_SYMBOL_KINDS = {
    "PROGRAM",
}
PLC_SYMBOL_GROUP_HIDDEN_CONTAINERS = {
    "ENUMERATE": {"POUs"},
    "STRUCT": {"POUs"},
    "VAR_GLOBAL": {"POUs"},
    "PROGRAM": {"POUs"},
}


# Show Diagnostics In Site
def show_diagnostics_in_site(model: TwinCATProjectModel) -> bool:

    """ Show Diagnostics In Site """

    return is_site_section_visible(model, "diagnostics")


# Show Extra Artifacts In Site
def show_extra_artifacts_in_site(model: TwinCATProjectModel) -> bool:

    """ Show Extra Artifacts In Site """

    return is_site_section_visible(
        model,
        "extra_artifacts",
        content_present=bool(model.extra_artifact_records),
    )


# Has Safety Artifact Pages
def has_safety_artifact_pages(model: TwinCATProjectModel) -> bool:

    """ Has Safety Artifact Pages """

    return bool(model.safety_artifact_detail_records)


# Has Drive Manager Artifact Pages
def has_drive_manager_artifact_pages(model: TwinCATProjectModel) -> bool:

    """ Has Drive Manager Artifact Pages """

    return bool(model.drive_manager_artifact_detail_records)


# Has Scope Artifact Pages
def has_scope_artifact_pages(model: TwinCATProjectModel) -> bool:

    """ Has Scope Artifact Pages """

    return bool(model.scope_artifact_detail_records)


# Should Render Safety Diagnostics Page
def should_render_safety_diagnostics_page(model: TwinCATProjectModel) -> bool:

    """ Should Render Safety Diagnostics Page """

    return has_safety_artifact_pages(model) and show_diagnostics_in_site(model)


# Should Render Drive Manager Diagnostics Page
def should_render_drive_manager_diagnostics_page(model: TwinCATProjectModel) -> bool:

    """ Should Render Drive Manager Diagnostics Page """

    return has_drive_manager_artifact_pages(model) and show_diagnostics_in_site(model)


# Has Visible Extra Artifact Content
def has_visible_extra_artifact_content(model: TwinCATProjectModel) -> bool:

    """ Has Visible Extra Artifact Content """

    return bool(model.extra_artifact_records)


# Show Plc Debug Support Pages
def show_plc_debug_support_pages(model: TwinCATProjectModel) -> bool:

    """ Show Plc Debug Support Pages """

    return model.site_mode != "release"


# Is Site Section Visible
def is_site_section_visible(
    model: TwinCATProjectModel,
    section_key: str,
    content_present: bool = True,
) -> bool:

    """ Is Site Section Visible """

    if not content_present:

        return False

    if model.site_mode != "release":

        return True

    return section_key not in model.release_hidden_section_keys


# Render Project
def render_project(model: TwinCATProjectModel, output_root: Path, workspace_state: WorkspaceState | None = None) -> None:

    """ Render Project """

    source_dir = output_root / "source"
    files_dir = source_dir / "files"
    symbols_dir = source_dir / "symbols"
    extra_artifacts_dir = source_dir / "extra_artifacts"
    diagnostics_dir = source_dir / "diagnostics"
    manifest_dir = output_root / "debug"

    # Create Output Directories
    source_dir.mkdir(parents=True, exist_ok=True)
    files_dir.mkdir(parents=True, exist_ok=True)
    symbols_dir.mkdir(parents=True, exist_ok=True)
    extra_artifacts_dir.mkdir(parents=True, exist_ok=True)
    diagnostics_dir.mkdir(parents=True, exist_ok=True)
    manifest_dir.mkdir(parents=True, exist_ok=True)

    # Write Manifest
    manifest_path = manifest_dir / "project_manifest.json"
    manifest_path.write_text(json.dumps(model.to_dictionary(), indent=2), encoding="utf-8")

    # Write File Pages
    file_page_names: list[str] = []
    for file_record in model.file_records:

        page_name = build_page_name(file_record.relative_path)
        file_page_names.append(page_name)
        file_page_path = files_dir / f"{page_name}.rst"
        file_page_path.write_text(render_file_page(model, file_record), encoding="utf-8")

    # Write Symbol Pages
    symbol_page_names: list[str] = []
    for normalized_symbol in model.normalized_symbols:

        symbol_page_name = build_symbol_page_name(normalized_symbol)
        symbol_page_names.append(symbol_page_name)
        symbol_page_path = symbols_dir / f"{symbol_page_name}.rst"
        symbol_page_path.write_text(render_symbol_page(model, normalized_symbol), encoding="utf-8")

        # Write Child Symbol Pages
        for child_symbol in normalized_symbol.child_symbols:

            child_page_name = build_child_symbol_page_name(normalized_symbol, child_symbol)
            child_page_path = symbols_dir / f"{child_page_name}.rst"
            child_page_path.write_text(
                render_child_symbol_page(model, normalized_symbol, child_symbol),
                encoding="utf-8",
            )

    # Write Core Pages
    extra_artifact_page_name_by_relative_path: dict[str, str] = {}
    extra_artifact_language_page_name_by_language: dict[str, str] = {}
    for artifact_language, _ in group_extra_artifacts_by_language(model.extra_artifact_records):

        extra_artifact_language_page_name_by_language[artifact_language] = build_extra_artifact_language_page_name(artifact_language)

    valid_extra_artifact_detail_page_names: set[str] = set()
    for extra_artifact_record in model.extra_artifact_records:

        extra_artifact_page_name = build_extra_artifact_page_name(extra_artifact_record)
        valid_extra_artifact_detail_page_names.add(extra_artifact_page_name)
        extra_artifact_page_name_by_relative_path[extra_artifact_record.relative_path] = extra_artifact_page_name
        extra_artifact_page_path = extra_artifacts_dir / f"{extra_artifact_page_name}.rst"
        extra_artifact_page_path.write_text(render_extra_artifact_detail_page(model, extra_artifact_record), encoding="utf-8")

    prune_extra_artifact_outputs(
        source_dir=source_dir,
        extra_artifacts_dir=extra_artifacts_dir,
        valid_language_page_names=set(extra_artifact_language_page_name_by_language.values()),
        valid_detail_page_names=valid_extra_artifact_detail_page_names,
        extra_artifact_landing_page_enabled=bool(model.extra_artifact_records),
    )

    for artifact_language, grouped_artifact_records in group_extra_artifacts_by_language(model.extra_artifact_records):

        language_page_name = extra_artifact_language_page_name_by_language[artifact_language]
        language_page_path = source_dir / f"{language_page_name}.rst"
        language_page_path.write_text(
            render_extra_artifact_language_page(
                model,
                artifact_language,
                grouped_artifact_records,
                extra_artifact_page_name_by_relative_path,
            ),
            encoding="utf-8",
        )

    (source_dir / "project_overview.rst").write_text(render_project_overview(model, workspace_state), encoding="utf-8")
    (source_dir / "project_faq.rst").write_text(
        render_overview_support_page(
            model,
            page_title="FAQ",
            page_summary="Frequently asked questions and project-level clarification notes.",
            empty_state_message="No curated FAQ entries are available for this project run yet.",
        ),
        encoding="utf-8",
    )
    (source_dir / "project_guides.rst").write_text(
        render_overview_support_page(
            model,
            page_title="Guides",
            page_summary="Task-oriented guidance for navigating and understanding the project.",
            empty_state_message="No curated project guides are available for this project run yet.",
        ),
        encoding="utf-8",
    )
    (source_dir / "project_installation.rst").write_text(
        render_overview_support_page(
            model,
            page_title="Installation",
            page_summary="Environment and setup information related to this TwinCAT project.",
            empty_state_message="No curated installation notes are available for this project run yet.",
        ),
        encoding="utf-8",
    )
    (source_dir / "project_examples.rst").write_text(
        render_overview_support_page(
            model,
            page_title="Examples",
            page_summary="Example entry points and representative project usage paths.",
            empty_state_message="No curated project examples are available for this project run yet.",
        ),
        encoding="utf-8",
    )
    (source_dir / "plc_overview.rst").write_text(render_plc_overview(model), encoding="utf-8")
    (source_dir / "plc_data_types.rst").write_text(
        render_filtered_symbol_reference(
            model,
            page_title="Data Types And Globals",
            supported_symbol_kinds=["ENUMERATE", "STRUCT", "VAR_GLOBAL"],
        ),
        encoding="utf-8",
    )
    (source_dir / "plc_programs.rst").write_text(
        render_filtered_symbol_reference(
            model,
            page_title="Programs",
            supported_symbol_kinds=["PROGRAM"],
        ),
        encoding="utf-8",
    )
    (source_dir / "plc_function_blocks.rst").write_text(
        render_filtered_symbol_reference(
            model,
            page_title="Function Blocks",
            supported_symbol_kinds=["FUNCTION_BLOCK"],
        ),
        encoding="utf-8",
    )
    (source_dir / "plc_functions.rst").write_text(
        render_filtered_symbol_reference(
            model,
            page_title="Functions",
            supported_symbol_kinds=["FUNCTION"],
        ),
        encoding="utf-8",
    )
    (source_dir / "file_inventory.rst").write_text(render_file_inventory(model, file_page_names), encoding="utf-8")
    (source_dir / "twincat_project_artifacts.rst").write_text(render_twincat_project_artifacts(model), encoding="utf-8")
    valid_drive_manager_page_names: set[str] = set()
    valid_scope_page_names: set[str] = set()

    if has_safety_artifact_pages(model):

        (source_dir / "safety_project_artifacts.rst").write_text(render_safety_project_artifacts(model), encoding="utf-8")
        (source_dir / "safety_scheme.rst").write_text(render_safety_scheme(model), encoding="utf-8")
        (source_dir / "safety_alias_devices.rst").write_text(render_safety_alias_devices(model), encoding="utf-8")

    if should_render_safety_diagnostics_page(model):

        (source_dir / "safety_diagnostics.rst").write_text(render_safety_diagnostics(model), encoding="utf-8")

    if has_drive_manager_artifact_pages(model):

        valid_drive_manager_page_names.add("drive_manager_artifacts")
        (source_dir / "drive_manager_artifacts.rst").write_text(render_drive_manager_artifacts(model), encoding="utf-8")

    for drive_manager_record in resolve_drive_manager_drive_records(model):

        drive_page_name = build_drive_manager_page_name(drive_manager_record)
        valid_drive_manager_page_names.add(drive_page_name)
        (source_dir / f"{drive_page_name}.rst").write_text(render_drive_manager_drive_page(model, drive_manager_record), encoding="utf-8")

    if should_render_drive_manager_diagnostics_page(model):

        valid_drive_manager_page_names.add("drive_manager_diagnostics")
        (source_dir / "drive_manager_diagnostics.rst").write_text(render_drive_manager_diagnostics(model), encoding="utf-8")

    if has_scope_artifact_pages(model):

        valid_scope_page_names.add("scope_artifacts")
        (source_dir / "scope_artifacts.rst").write_text(render_scope_artifacts(model), encoding="utf-8")

    for scope_record in resolve_scope_configuration_records(model):

        scope_page_name = build_scope_page_name(scope_record)
        valid_scope_page_names.add(scope_page_name)
        (source_dir / f"{scope_page_name}.rst").write_text(render_scope_page(scope_record), encoding="utf-8")
    if model.extra_artifact_records:

        (source_dir / "extra_artifacts.rst").write_text(
            render_extra_artifacts(
                model,
                extra_artifact_page_name_by_relative_path,
                extra_artifact_language_page_name_by_language,
            ),
            encoding="utf-8",
        )
    (source_dir / "library_dependencies.rst").write_text(render_library_dependencies(model), encoding="utf-8")
    (source_dir / "symbol_inventory.rst").write_text(render_symbol_inventory(model, symbol_page_names), encoding="utf-8")
    if show_diagnostics_in_site(model):

        (diagnostics_dir / "index.rst").write_text(render_diagnostics(model, workspace_state), encoding="utf-8")

    prune_optional_artifact_outputs(
        source_dir=source_dir,
        safety_pages_enabled=has_safety_artifact_pages(model),
        safety_diagnostics_enabled=should_render_safety_diagnostics_page(model),
        valid_drive_manager_page_names=valid_drive_manager_page_names,
        valid_scope_page_names=valid_scope_page_names,
    )

    (source_dir / "index.rst").write_text(render_index(model, file_page_names, symbol_page_names), encoding="utf-8")


# Render Index
def render_index(model: TwinCATProjectModel, file_page_names: list[str], symbol_page_names: list[str]) -> str:

    """ Render Index """

    hidden_page_entries: list[str] = []
    if not is_site_section_visible(model, "project_overview"):

        hidden_page_entries.append("project_overview")

    plc_reference_visible = is_site_section_visible(model, "plc_reference")
    if not plc_reference_visible:

        hidden_page_entries.extend(
            [
                "plc_overview",
                "plc_data_types",
                "plc_programs",
                "plc_function_blocks",
                "plc_functions",
                "file_inventory",
                "symbol_inventory",
                "twincat_project_artifacts",
                "library_dependencies",
            ]
        )
    if has_safety_artifact_pages(model) and not is_site_section_visible(model, "safety_project", content_present=True):

        hidden_page_entries.extend(
            [
                "safety_project_artifacts",
                "safety_scheme",
                "safety_alias_devices",
            ]
        )
        if should_render_safety_diagnostics_page(model):

            hidden_page_entries.append("safety_diagnostics")

    if has_drive_manager_artifact_pages(model) and not is_site_section_visible(model, "drive_manager", content_present=True):

        hidden_page_entries.append("drive_manager_artifacts")
        hidden_page_entries.extend(
            [
                build_drive_manager_page_name(drive_manager_record)
                for drive_manager_record in resolve_drive_manager_drive_records(model)
            ]
        )
        if should_render_drive_manager_diagnostics_page(model):

            hidden_page_entries.append("drive_manager_diagnostics")

    if has_scope_artifact_pages(model) and not is_site_section_visible(model, "scope_project", content_present=True):

        hidden_page_entries.append("scope_artifacts")
        hidden_page_entries.extend(
            [
                build_scope_page_name(scope_record)
                for scope_record in resolve_scope_configuration_records(model)
            ]
        )

    if model.extra_artifact_records and not show_extra_artifacts_in_site(model):

        hidden_page_entries.append("extra_artifacts")
        hidden_page_entries.extend(
            [
                build_extra_artifact_language_page_name(artifact_language)
                for artifact_language, _ in group_extra_artifacts_by_language(model.extra_artifact_records)
            ]
        )

    lines = [
        model.project_name,
        SECTION_UNDERLINE * len(model.project_name),
        "",
        "TwinCAT Structured Text documentation generated by the command-line MVP.",
        "",
    ]

    if is_site_section_visible(model, "project_overview"):

        lines.extend(
            [
                ".. toctree::",
                "   :maxdepth: 1",
                "   :caption: Project Overview",
                "",
                "   project_overview",
                "   project_installation",
                "   project_guides",
                "   project_examples",
            ]
        )

        if show_diagnostics_in_site(model):

            lines.append("   diagnostics/index")

    if plc_reference_visible:

        lines.extend(
            [
                "",
                ".. toctree::",
                "   :maxdepth: 1",
                "   :caption: PLC Reference",
                "",
                "   plc_overview",
            ]
        )

    if is_site_section_visible(model, "safety_project", content_present=bool(model.safety_artifact_detail_records)):

        lines.extend(
            [
                "",
                ".. toctree::",
                "   :maxdepth: 2",
                "   :caption: Safety Project",
                "",
                "   safety_project_artifacts",
            ]
        )

    if is_site_section_visible(model, "drive_manager", content_present=bool(model.drive_manager_artifact_detail_records)):

        lines.extend(
            [
                "",
                ".. toctree::",
                "   :maxdepth: 2",
                "   :caption: Drive Manager",
                "",
                "   drive_manager_artifacts",
            ]
        )

    if is_site_section_visible(model, "scope_project", content_present=bool(model.scope_artifact_detail_records)):

        lines.extend(
            [
                "",
                ".. toctree::",
                "   :maxdepth: 2",
                "   :caption: Scope Project",
                "",
                "   scope_artifacts",
            ]
        )

    if show_extra_artifacts_in_site(model):

        lines.extend(
            [
                "",
                ".. toctree::",
                "   :maxdepth: 2",
                "   :caption: Extra",
                "",
                "   extra_artifacts",
            ]
        )

    if hidden_page_entries:

        lines.extend(["", ".. toctree::", "   :hidden:", ""])
        lines.extend([f"   {page_name}" for page_name in hidden_page_entries])

    lines.append("")
    return "\n".join(lines)


# Render Project Overview
def render_project_overview(model: TwinCATProjectModel, workspace_state: WorkspaceState | None = None) -> str:

    """ Render Project Overview """

    page_title = "Introduction"
    lines = [
        page_title,
        SECTION_UNDERLINE * len(page_title),
        "",
        *render_project_overview_navigation_links(model),
        *render_hidden_toctree(
            [
                "project_faq",
                "project_guides",
                "project_installation",
                "project_examples",
                "diagnostics/index" if show_diagnostics_in_site(model) else "",
            ]
        ),
    ]

    lines.extend(render_project_overview_intro(model))

    lines.extend(
        [
            ".. _project-overview-project-tree:",
            "",
            "Project Tree",
            SUBSECTION_UNDERLINE * len("Project Tree"),
            "",
            ".. code-block:: text",
            "",
        ]
    )

    for tree_line in build_project_tree_lines(model.project_name, model.project_directory_paths):

        lines.append(f"   {tree_line}")

    lines.append("")

    lines.append("")
    return "\n".join(lines)


# Render Project Overview Intro
def render_project_overview_intro(model: TwinCATProjectModel) -> list[str]:

    """ Render Project Overview Intro """

    lines = [
        f"This documentation describes the TwinCAT project ``{model.project_name}`` at a high level and "
        "provides the main entry points for installation guidance, usage guides, examples, and detailed PLC reference.",
        "",
    ]

    if model.project_semantic_summary is not None and model.project_semantic_summary.purpose_summary:

        lines.extend([sanitize_rst_paragraph_text(model.project_semantic_summary.purpose_summary), ""])

    if model.project_semantic_summary is not None and model.project_semantic_summary.organization_summary:

        lines.extend([sanitize_rst_paragraph_text(model.project_semantic_summary.organization_summary), ""])

    if model.project_semantic_summary is not None and model.project_semantic_summary.collaboration_summary:

        lines.extend([sanitize_rst_paragraph_text(model.project_semantic_summary.collaboration_summary), ""])

    lines.extend(
        [
            sanitize_rst_paragraph_text(model.semantic_generation_contract.contract_note),
            "",
        ]
    )

    overview_closing = (
        "Use the local overview pages to orient yourself before moving into the detailed reference sections. "
        "Engineering-facing extraction diagnostics, artifact inventories, and review workflow details remain grouped under "
        ":doc:`Diagnostics <diagnostics/index>` when that section is enabled."
    )

    if not show_diagnostics_in_site(model):

        overview_closing = (
            "Use the local overview pages to orient yourself before moving into the detailed reference sections. "
            "Engineering-facing extraction diagnostics remain outside the release-facing overview surface."
        )

    lines.extend([overview_closing, ""])
    return lines


# Render Overview Support Page
def render_overview_support_page(
    model: TwinCATProjectModel,
    page_title: str,
    page_summary: str,
    empty_state_message: str,
) -> str:

    """ Render Overview Support Page """

    lines = [
        page_title,
        SECTION_UNDERLINE * len(page_title),
        "",
        *render_project_overview_navigation_links(model),
        sanitize_inline_text(page_summary),
        "",
        empty_state_message,
        "",
    ]
    return "\n".join(lines)


# Render Symbol Inventory
def render_symbol_inventory(model: TwinCATProjectModel, symbol_page_names: list[str]) -> str:

    """ Render Symbol Inventory """

    page_title = "Program Element Inventory"
    lines = [
        page_title,
        SECTION_UNDERLINE * len(page_title),
        "",
        f"Top-Level Program Elements: ``{len(model.normalized_symbols)}``",
        "",
    ]

    if model.normalized_symbols:

        page_name_by_symbol_key = {
            (normalized_symbol.source_relative_path, normalized_symbol.symbol_name): symbol_page_name
            for normalized_symbol, symbol_page_name in zip(model.normalized_symbols, symbol_page_names, strict=False)
        }

        lines.extend(
            [
                "Element Kind Counts",
                SUBSECTION_UNDERLINE * len("Element Kind Counts"),
                "",
            ]
        )

        for symbol_kind, symbol_count in group_symbol_kind_counts(model.normalized_symbols):

            lines.append(f"- ``{resolve_symbol_kind_title(symbol_kind)}``: {symbol_count}")

        for symbol_kind in PRIMARY_SYMBOL_KIND_ORDER:

            grouped_symbols = [
                normalized_symbol
                for normalized_symbol in model.normalized_symbols
                if normalized_symbol.symbol_kind == symbol_kind
            ]
            if not grouped_symbols:

                continue

            section_title = PRIMARY_SYMBOL_KIND_TITLES[symbol_kind]
            lines.extend(["", section_title, SUBSECTION_UNDERLINE * len(section_title), ""])
            lines.extend(render_symbol_folder_sections(model, grouped_symbols, page_name_by_symbol_key, symbol_kind=symbol_kind))

        other_symbols = [
            normalized_symbol
            for normalized_symbol in model.normalized_symbols
            if normalized_symbol.symbol_kind not in PRIMARY_SYMBOL_KIND_ORDER
        ]
        if other_symbols:

            lines.extend(["", "Other Elements", SUBSECTION_UNDERLINE * len("Other Elements"), ""])
            lines.extend(render_symbol_folder_sections(model, other_symbols, page_name_by_symbol_key))

        hidden_symbol_entries = [f"symbols/{symbol_page_name}" for symbol_page_name in symbol_page_names]
        lines.extend(render_hidden_toctree(hidden_symbol_entries))

    lines.append("")
    return "\n".join(lines)


# Render Plc Overview
def render_plc_overview(model: TwinCATProjectModel) -> str:

    """ Render Plc Overview """

    page_title = resolve_plc_reference_title(model)
    hidden_page_entries = [
        "library_dependencies",
        "plc_data_types",
        "plc_programs",
        "plc_function_blocks",
        "plc_functions",
    ]

    if show_plc_debug_support_pages(model):

        hidden_page_entries.extend(
            [
                "twincat_project_artifacts",
                "symbol_inventory",
                "file_inventory",
            ]
        )

    lines = [
        page_title,
        SECTION_UNDERLINE * len(page_title),
        "",
        *render_hidden_toctree(hidden_page_entries),
    ]

    lines.extend(["Summary", SUBSECTION_UNDERLINE * len("Summary"), ""])

    plc_project_records = resolve_plc_project_artifact_detail_records(model)
    if plc_project_records:

        lines.append(f"- PLC Projects: ``{len(plc_project_records)}``")

    lines.extend(
        [
            f"- Structured Text Files: ``{len(model.file_records)}``",
            f"- Top-Level PLC Elements: ``{len(model.normalized_symbols)}``",
            f"- PLC Library Dependencies: ``{len(model.library_dependency_records)}``",
            "",
        ]
    )

    if model.project_semantic_summary is not None and model.project_semantic_summary.purpose_summary:

        lines.extend([sanitize_rst_paragraph_text(model.project_semantic_summary.purpose_summary), ""])

    lines.extend(
        [
            "Documentation",
            SUBSECTION_UNDERLINE * len("Documentation"),
            "",
            "- :doc:`Library Dependencies <library_dependencies>`",
            "- :doc:`Data Types And Globals <plc_data_types>`",
            "- :doc:`Programs <plc_programs>`",
            "- :doc:`Function Blocks <plc_function_blocks>`",
            "- :doc:`Functions <plc_functions>`",
            "",
        ]
    )

    if show_plc_debug_support_pages(model):

        lines.extend(
            [
                "- :doc:`Program Element Inventory <symbol_inventory>`",
                "- :doc:`File Inventory <file_inventory>`",
                "- :doc:`TwinCAT Project Artifacts <twincat_project_artifacts>`",
                "",
            ]
        )

    if not show_diagnostics_in_site(model):

        return "\n".join(lines)

    lines.extend(["Diagnostics", SUBSECTION_UNDERLINE * len("Diagnostics"), ""])

    if model.normalized_symbols:

        lines.extend(["Element Kinds", "^" * len("Element Kinds"), ""])
        for symbol_kind, symbol_count in group_symbol_kind_counts(model.normalized_symbols):

            lines.append(f"- ``{resolve_symbol_kind_title(symbol_kind)}``: {symbol_count}")
        lines.append("")

    if model.file_records:

        lines.extend(["Folder Groups", "^" * len("Folder Groups"), ""])
        for folder_path, file_count in group_counts(model.file_records):

            lines.append(f"- ``{folder_path}``: {file_count} files")
        lines.append("")

    if plc_project_records:

        lines.extend(["PLC Project Artifacts", "^" * len("PLC Project Artifacts"), ""])

        for artifact_detail_record in plc_project_records:

            lines.append(
                f"- ``{artifact_detail_record.relative_path}`` | category={artifact_detail_record.artifact_category} | "
                f"name={artifact_detail_record.artifact_name} | status={artifact_detail_record.extraction_status}"
            )

        lines.append("")

    return "\n".join(lines)


# Render Filtered Symbol Reference
def render_filtered_symbol_reference(
    model: TwinCATProjectModel,
    page_title: str,
    supported_symbol_kinds: list[str],
) -> str:

    """ Render Filtered Symbol Reference """

    filtered_symbols = [
        normalized_symbol
        for normalized_symbol in model.normalized_symbols
        if normalized_symbol.symbol_kind in supported_symbol_kinds
    ]
    page_name_by_symbol_key = {
        (normalized_symbol.source_relative_path, normalized_symbol.symbol_name): build_symbol_page_name(normalized_symbol)
        for normalized_symbol in filtered_symbols
    }

    lines = [
        page_title,
        SECTION_UNDERLINE * len(page_title),
        "",
        f"Top-Level Entries: ``{len(filtered_symbols)}``",
        "",
    ]

    if not filtered_symbols:

        lines.extend(["No matching PLC elements were detected for this section.", ""])
        return "\n".join(lines)

    visible_symbol_kinds = [
        symbol_kind
        for symbol_kind in supported_symbol_kinds
        if any(normalized_symbol.symbol_kind == symbol_kind for normalized_symbol in filtered_symbols)
    ]

    if len(visible_symbol_kinds) == 1 and resolve_symbol_kind_title(visible_symbol_kinds[0]) == page_title:

        grouped_symbols = [
            normalized_symbol
            for normalized_symbol in filtered_symbols
            if normalized_symbol.symbol_kind == visible_symbol_kinds[0]
        ]
        lines.extend(
            render_symbol_folder_sections(
                model,
                grouped_symbols,
                page_name_by_symbol_key,
                symbol_kind=visible_symbol_kinds[0],
            )
        )
        lines.append("")
        return "\n".join(lines)

    for symbol_kind in supported_symbol_kinds:

        grouped_symbols = [
            normalized_symbol
            for normalized_symbol in filtered_symbols
            if normalized_symbol.symbol_kind == symbol_kind
        ]
        if not grouped_symbols:

            continue

        section_title = resolve_symbol_kind_title(symbol_kind)
        lines.extend(["", section_title, SUBSECTION_UNDERLINE * len(section_title), ""])
        lines.extend(
            render_symbol_folder_sections(
                model,
                grouped_symbols,
                page_name_by_symbol_key,
                symbol_kind=symbol_kind,
            )
        )

    lines.append("")
    return "\n".join(lines)


# Render Extra Artifacts
def render_extra_artifacts(
    model: TwinCATProjectModel,
    extra_artifact_page_name_by_relative_path: dict[str, str],
    extra_artifact_language_page_name_by_language: dict[str, str],
) -> str:

    """ Render Extra Artifacts """

    page_title = "Extra"
    lines = [
        page_title,
        SECTION_UNDERLINE * len(page_title),
        "",
        *render_hidden_toctree(
            [
                *[
                    extra_artifact_language_page_name_by_language[artifact_language]
                    for artifact_language, _ in group_extra_artifacts_by_language(model.extra_artifact_records)
                ],
                *[
                    f"extra_artifacts/{extra_artifact_page_name_by_relative_path[extra_artifact_record.relative_path]}"
                    for extra_artifact_record in model.extra_artifact_records
                ],
            ]
        ),
        f"Extra Files: ``{len(model.extra_artifact_records)}``",
        "",
    ]

    if not model.extra_artifact_records:

        lines.extend(["No extra-language artifacts were detected for this project run.", ""])
        return "\n".join(lines)

    lines.extend(
        [
            "Inventory",
            SUBSECTION_UNDERLINE * len("Inventory"),
            "",
            "All detected extra-language artifacts are documented through the inventory and the language-specific pages below.",
            "",
        ]
    )

    for artifact_language, grouped_artifact_records in group_extra_artifacts_by_language(model.extra_artifact_records):

        lines.extend([resolve_extra_artifact_language_title(artifact_language), "^" * len(resolve_extra_artifact_language_title(artifact_language)), ""])
        lines.append(
            f"- :doc:`{resolve_extra_artifact_language_title(artifact_language)} <{extra_artifact_language_page_name_by_language[artifact_language]}>`"
        )
        for extra_artifact_record in grouped_artifact_records:

            page_name = extra_artifact_page_name_by_relative_path[extra_artifact_record.relative_path]
            lines.append(render_extra_artifact_summary_with_link(extra_artifact_record, f"extra_artifacts/{page_name}"))
        lines.append("")

    lines.append("")
    return "\n".join(lines)


# Render Library Dependencies
def render_twincat_project_artifacts(model: TwinCATProjectModel) -> str:

    """ Render TwinCAT Project Artifacts """

    page_title = "TwinCAT Project Artifacts"
    lines = [
        page_title,
        SECTION_UNDERLINE * len(page_title),
        "",
        f"Structured TwinCAT Artifact Records: ``{len(model.project_artifact_detail_records)}``",
        "",
    ]

    if not model.project_artifact_detail_records:

        lines.extend(
            [
                "No structured TwinCAT artifact records are available for this project run.",
                "",
            ]
        )
        return "\n".join(lines)

    lines.extend(
        [
            "Artifact Category Counts",
            SUBSECTION_UNDERLINE * len("Artifact Category Counts"),
            "",
        ]
    )

    for artifact_category, artifact_count in group_project_artifact_detail_counts(model.project_artifact_detail_records):

        lines.append(f"- ``{artifact_category}``: {artifact_count}")

    lines.extend(
        [
            "",
            ".. list-table:: Structured TwinCAT project artifacts",
            "   :header-rows: 1",
            "   :widths: 28 14 18 16 24",
            "",
            "   * - Relative Path",
            "     - Category",
            "     - Name",
            "     - Status",
            "     - Related Paths",
        ]
    )

    for artifact_detail_record in model.project_artifact_detail_records:

        related_paths_text = ", ".join(artifact_detail_record.related_paths) if artifact_detail_record.related_paths else "-"
        lines.extend(
            [
                f"   * - ``{artifact_detail_record.relative_path}``",
                f"     - ``{artifact_detail_record.artifact_category}``",
                f"     - ``{artifact_detail_record.artifact_name}``",
                f"     - ``{artifact_detail_record.extraction_status}``",
                f"     - ``{related_paths_text}``",
            ]
        )

    for artifact_detail_record in model.project_artifact_detail_records:

        section_title = artifact_detail_record.relative_path
        lines.extend(
            [
                "",
                section_title,
                SUBSECTION_UNDERLINE * len(section_title),
                "",
                f"Artifact Category: ``{artifact_detail_record.artifact_category}``",
                "",
                f"Artifact Name: ``{artifact_detail_record.artifact_name}``",
                "",
                f"Suffix: ``{artifact_detail_record.suffix}``",
                "",
                f"Extraction Status: ``{artifact_detail_record.extraction_status}``",
                "",
            ]
        )

        if artifact_detail_record.status_detail:

            lines.extend([f"Status Detail: {sanitize_rst_paragraph_text(artifact_detail_record.status_detail)}", ""])

        if artifact_detail_record.metadata_items:

            lines.extend(["Metadata", "^" * len("Metadata"), ""])

            for metadata_item in artifact_detail_record.metadata_items:

                lines.append(f"- ``{sanitize_inline_text(metadata_item)}``")

            lines.append("")

        if artifact_detail_record.related_paths:

            lines.extend(["Related Paths", "^" * len("Related Paths"), ""])

            for related_path in artifact_detail_record.related_paths:

                lines.append(f"- ``{related_path}``")

            lines.append("")

    return "\n".join(lines)


# Render Safety Project Artifacts
def render_safety_project_artifacts(model: TwinCATProjectModel) -> str:

    """ Render Safety Project Artifacts """

    page_title = resolve_safety_project_title(model)
    lines = [
        page_title,
        SECTION_UNDERLINE * len(page_title),
        "",
        *render_hidden_toctree(
            [
                "safety_scheme",
                "safety_alias_devices",
                "safety_diagnostics" if should_render_safety_diagnostics_page(model) else "",
            ]
        ),
    ]

    if not model.safety_artifact_detail_records:

        lines.extend(["No structured Safety artifact records are available for this project run.", ""])
        return "\n".join(lines)

    lines.extend(render_safety_project_summary(model))
    lines.extend(
        [
            "Documentation",
            SUBSECTION_UNDERLINE * len("Documentation"),
            "",
            "- :doc:`Scheme / Diagram <safety_scheme>`",
            "- :doc:`Alias Devices <safety_alias_devices>`",
        ]
    )

    if should_render_safety_diagnostics_page(model):

        lines.append("- :doc:`Diagnostic <safety_diagnostics>`")

    lines.append("")
    return "\n".join(lines)


# Render Safety Scheme
def render_safety_scheme(model: TwinCATProjectModel) -> str:

    """ Render Safety Scheme """

    page_title = "Scheme / Diagram"
    lines = [
        page_title,
        SECTION_UNDERLINE * len(page_title),
        "",
    ]

    safety_logic_record = resolve_primary_safety_logic_record(model)
    if safety_logic_record is None:

        lines.extend(["No structured `.sal` safety logic is available for this project run.", ""])
        return "\n".join(lines)

    lines.extend(
        [
            f"Safety Logic File: ``{safety_logic_record.relative_path}``",
            "",
            f"Networks: ``{len(safety_logic_record.network_records)}``",
            "",
            f"Group Alias Ports: ``{len(safety_logic_record.group_alias_ports)}``",
            "",
            f"Variables: ``{len(safety_logic_record.variable_records)}``",
            "",
            "Networks",
            SUBSECTION_UNDERLINE * len("Networks"),
            "",
        ]
    )

    for network_record in safety_logic_record.network_records:

        lines.extend([network_record.network_name, "^" * len(network_record.network_name), ""])
        if network_record.absolute_bounds:

            lines.extend([f"Diagram Bounds: ``{network_record.absolute_bounds}``", ""])

        for function_block_record in resolve_ordered_safety_function_blocks(network_record):

            function_block_title = f"{function_block_record.instance_name} ({function_block_record.function_name})"
            lines.extend([function_block_title, "\"" * len(function_block_title), ""])
            if function_block_record.absolute_bounds:

                lines.extend([f"Diagram Bounds: ``{function_block_record.absolute_bounds}``", ""])

            if function_block_record.in_ports:

                lines.extend(render_safety_port_group("Inputs", function_block_record.in_ports))

            if function_block_record.out_ports:

                lines.extend(render_safety_port_group("Outputs", function_block_record.out_ports))

            if function_block_record.parameter_ports:

                lines.extend(render_safety_port_group("Parameters", function_block_record.parameter_ports))

    if safety_logic_record.group_alias_ports:

        lines.extend(["Group Alias Ports", SUBSECTION_UNDERLINE * len("Group Alias Ports"), ""])
        for group_alias_port in safety_logic_record.group_alias_ports:

            lines.append(
                f"- ``{group_alias_port.port_name}`` | sds-id={group_alias_port.sds_id or '-'} | "
                f"channel={group_alias_port.channel_id or '-'} | moniker={group_alias_port.group_moniker_name or '-'}"
            )

        lines.append("")

    lines.extend(["Variable Mapping", SUBSECTION_UNDERLINE * len("Variable Mapping"), ""])
    for variable_record in safety_logic_record.variable_records:

        lines.extend([variable_record.variable_name, "^" * len(variable_record.variable_name), ""])
        lines.append(f"- Local Variable: ``{variable_record.is_local}``")

        source_usage_summaries = [render_safety_variable_usage_summary(model, usage_record) for usage_record in variable_record.source_usages]
        target_usage_summaries = [render_safety_variable_usage_summary(model, usage_record) for usage_record in variable_record.target_usages]

        if source_usage_summaries:

            lines.append("- Sources:")
            lines.extend([f"  - {usage_summary}" for usage_summary in source_usage_summaries])

        if target_usage_summaries:

            lines.append("- Targets:")
            lines.extend([f"  - {usage_summary}" for usage_summary in target_usage_summaries])

        lines.append("")

    return "\n".join(lines)


# Render Safety Alias Devices
def render_safety_alias_devices(model: TwinCATProjectModel) -> str:

    """ Render Safety Alias Devices """

    page_title = "Alias Devices"
    lines = [
        page_title,
        SECTION_UNDERLINE * len(page_title),
        "",
    ]

    alias_device_records = resolve_safety_alias_device_records(model)
    if not alias_device_records:

        lines.extend(["No structured Safety alias-device records are available for this project run.", ""])
        return "\n".join(lines)

    safety_logic_record = resolve_primary_safety_logic_record(model)
    variable_records = safety_logic_record.variable_records if safety_logic_record is not None else []

    for alias_device_record in alias_device_records:

        section_title = resolve_safety_alias_device_display_name(model, alias_device_record)
        lines.extend([section_title, SUBSECTION_UNDERLINE * len(section_title), ""])
        lines.extend(
            [
                f"Alias Device File: ``{alias_device_record.relative_path}``",
                "",
                f"SDS ID: ``{alias_device_record.alias_device_id or '-'}``",
                "",
            ]
        )

        for metadata_item in alias_device_record.metadata_items:

            lines.append(f"- ``{sanitize_inline_text(metadata_item)}``")

        if alias_device_record.metadata_items:

            lines.append("")

        if alias_device_record.alias_device_io_records:

            lines.extend(["IO", "^" * len("IO"), ""])
            for io_record in alias_device_record.alias_device_io_records:

                lines.append(
                    f"- ``{io_record.io_name}`` | data-type={io_record.data_type or '-'} | "
                    f"bit-size={io_record.bit_size or '-'} | bit-offset={io_record.bit_offset_message or '-'}"
                )

            lines.append("")

        related_variable_records = resolve_safety_variables_for_alias_device(variable_records, alias_device_record.alias_device_id)
        if related_variable_records:

            lines.extend(["Safety Variables", "^" * len("Safety Variables"), ""])
            for variable_record in related_variable_records:

                lines.append(f"- ``{variable_record.variable_name}``")

            lines.append("")

    return "\n".join(lines)


# Render Safety Diagnostics
def render_safety_diagnostics(model: TwinCATProjectModel) -> str:

    """ Render Safety Diagnostics """

    page_title = "Diagnostic"
    lines = [
        page_title,
        SECTION_UNDERLINE * len(page_title),
        "",
        f"Structured Safety Artifact Records: ``{len(model.safety_artifact_detail_records)}``",
        "",
        "Artifact Category Counts",
        SUBSECTION_UNDERLINE * len("Artifact Category Counts"),
        "",
    ]

    for artifact_category, artifact_count in group_safety_artifact_detail_counts(model.safety_artifact_detail_records):

        lines.append(f"- ``{artifact_category}``: {artifact_count}")

    if model.safety_artifact_detail_records:

        lines.extend(
            [
                "",
                ".. list-table:: Structured Safety project artifacts",
                "   :header-rows: 1",
                "   :widths: 28 14 18 16 24",
                "",
                "   * - Relative Path",
                "     - Category",
                "     - Name",
                "     - Status",
                "     - Related Paths",
            ]
        )

        for artifact_detail_record in model.safety_artifact_detail_records:

            related_paths_text = ", ".join(artifact_detail_record.related_paths) if artifact_detail_record.related_paths else "-"
            lines.extend(
                [
                    f"   * - ``{artifact_detail_record.relative_path}``",
                    f"     - ``{artifact_detail_record.artifact_category}``",
                    f"     - ``{artifact_detail_record.artifact_name}``",
                    f"     - ``{artifact_detail_record.extraction_status}``",
                    f"     - ``{related_paths_text}``",
                ]
            )

    else:

        lines.extend(["No structured Safety artifact rows are available for diagnostics.", ""])

    for artifact_detail_record in model.safety_artifact_detail_records:

        section_title = artifact_detail_record.relative_path
        lines.extend(
            [
                "",
                section_title,
                SUBSECTION_UNDERLINE * len(section_title),
                "",
                f"Artifact Category: ``{artifact_detail_record.artifact_category}``",
                "",
                f"Artifact Name: ``{artifact_detail_record.artifact_name}``",
                "",
                f"Suffix: ``{artifact_detail_record.suffix}``",
                "",
                f"Extraction Status: ``{artifact_detail_record.extraction_status}``",
                "",
            ]
        )

        if artifact_detail_record.status_detail:

            lines.extend([f"Status Detail: {sanitize_rst_paragraph_text(artifact_detail_record.status_detail)}", ""])

        if artifact_detail_record.metadata_items:

            lines.extend(["Metadata", "^" * len("Metadata"), ""])

            for metadata_item in artifact_detail_record.metadata_items:

                lines.append(f"- ``{sanitize_inline_text(metadata_item)}``")

            lines.append("")

        if artifact_detail_record.related_paths:

            lines.extend(["Related Paths", "^" * len("Related Paths"), ""])

            for related_path in artifact_detail_record.related_paths:

                lines.append(f"- ``{related_path}``")

            lines.append("")

    return "\n".join(lines)


# Render Safety Project Summary
def render_safety_project_summary(model: TwinCATProjectModel) -> list[str]:

    """ Render Safety Project Summary """

    safety_project_record = resolve_primary_safety_project_record(model)
    safety_logic_record = resolve_primary_safety_logic_record(model)
    alias_device_records = resolve_safety_alias_device_records(model)
    lines = [
        f"Structured Safety Artifact Records: ``{len(model.safety_artifact_detail_records)}``",
        "",
        "Summary",
        SUBSECTION_UNDERLINE * len("Summary"),
        "",
    ]

    if safety_project_record is not None:

        lines.extend([f"Safety Project File: ``{safety_project_record.relative_path}``", ""])

    if safety_logic_record is not None:

        lines.extend([f"Logic Application: ``{safety_logic_record.relative_path}``", ""])
        lines.extend([f"Networks: ``{len(safety_logic_record.network_records)}``", ""])
        lines.extend([f"Group Alias Ports: ``{len(safety_logic_record.group_alias_ports)}``", ""])
        lines.extend([f"Mapped Variables: ``{len(safety_logic_record.variable_records)}``", ""])

    lines.extend([f"Alias Devices: ``{len(alias_device_records)}``", ""])
    return lines


# Resolve Safety Project Title
def resolve_safety_project_title(model: TwinCATProjectModel) -> str:

    """ Resolve Safety Project Title """

    safety_project_record = resolve_primary_safety_project_record(model)
    if safety_project_record is not None and safety_project_record.artifact_name.strip():

        return sanitize_inline_text(safety_project_record.artifact_name)

    return "Safety Project"


# Resolve Primary Safety Project Record
def resolve_primary_safety_project_record(model: TwinCATProjectModel) -> SafetyProjectArtifactDetailRecord | None:

    """ Resolve Primary Safety Project Record """

    for artifact_detail_record in model.safety_artifact_detail_records:

        if artifact_detail_record.artifact_category == "safety-project":

            return artifact_detail_record

    return None


# Resolve Primary Safety Logic Record
def resolve_primary_safety_logic_record(model: TwinCATProjectModel) -> SafetyProjectArtifactDetailRecord | None:

    """ Resolve Primary Safety Logic Record """

    for artifact_detail_record in model.safety_artifact_detail_records:

        if artifact_detail_record.artifact_category == "safety-logic":

            return artifact_detail_record

    return None


# Resolve Safety Alias Device Records
def resolve_safety_alias_device_records(model: TwinCATProjectModel) -> list[SafetyProjectArtifactDetailRecord]:

    """ Resolve Safety Alias Device Records """

    return [
        artifact_detail_record
        for artifact_detail_record in model.safety_artifact_detail_records
        if artifact_detail_record.artifact_category == "safety-alias-device"
    ]


# Resolve Ordered Safety Function Blocks
def resolve_ordered_safety_function_blocks(network_record: SafetyNetworkRecord) -> list[SafetyFunctionBlockRecord]:

    """ Resolve Ordered Safety Function Blocks """

    return sorted(
        network_record.function_blocks,
        key=lambda function_block_record: (
            resolve_bounds_sort_key(function_block_record.absolute_bounds),
            int(function_block_record.order_of_execution) if function_block_record.order_of_execution.isdigit() else 999999,
            function_block_record.instance_name.lower(),
        ),
    )


# Resolve Bounds Sort Key
def resolve_bounds_sort_key(absolute_bounds: str) -> tuple[float, float]:

    """ Resolve Bounds Sort Key """

    if not absolute_bounds:

        return (999999.0, 999999.0)

    bounds_parts = [bounds_part.strip() for bounds_part in absolute_bounds.split(",")]
    if len(bounds_parts) < 2:

        return (999999.0, 999999.0)

    try:

        return (float(bounds_parts[1]), float(bounds_parts[0]))

    except ValueError:

        return (999999.0, 999999.0)


# Render Safety Port Group
def render_safety_port_group(port_group_title: str, port_records: list[SafetyPortRecord]) -> list[str]:

    """ Render Safety Port Group """

    lines = [port_group_title, "~" * len(port_group_title), ""]
    for port_record in port_records:

        port_summary = (
            f"- ``{port_record.port_name}`` | port-num={port_record.port_num or '-'} | "
            f"object-index={port_record.object_index or '-'} | var-id={port_record.var_id or '-'}"
        )
        if port_record.absolute_bounds:

            port_summary += f" | diagram={port_record.absolute_bounds}"
        if port_record.channel_interface:

            port_summary += f" | channel-interface={sanitize_inline_text(port_record.channel_interface)}"
        if port_record.replacement_value:

            port_summary += f" | replacement={port_record.replacement_value}"
        if port_record.timing:

            port_summary += f" | timing={port_record.timing}"
        if port_record.moniker_name:

            port_summary += f" | moniker={port_record.moniker_name}"
        lines.append(port_summary)

    lines.append("")
    return lines


# Render Safety Variable Usage Summary
def render_safety_variable_usage_summary(model: TwinCATProjectModel, usage_record: SafetyVariableUsageRecord) -> str:

    """ Render Safety Variable Usage Summary """

    if usage_record.usage_kind == "alias-device-io":

        alias_device_label = resolve_safety_alias_device_label(model, usage_record.sds_id)
        return (
            f"alias-device={alias_device_label} | sds-id={usage_record.sds_id or '-'} | "
            f"channel={usage_record.channel_id or '-'} | function-id={usage_record.function_id or '-'}"
        )

    if usage_record.usage_kind == "group-port":

        return f"group-port={usage_record.reference_name or '-'}"

    return f"function-block-port={usage_record.reference_name or '-'}"


# Resolve Safety Alias Device Label
def resolve_safety_alias_device_label(model: TwinCATProjectModel, alias_device_id: str) -> str:

    """ Resolve Safety Alias Device Label """

    for alias_device_record in resolve_safety_alias_device_records(model):

        if alias_device_record.alias_device_id == alias_device_id:

            return resolve_safety_alias_device_display_name(model, alias_device_record)

    return alias_device_id or "-"


# Resolve Safety Alias Device Display Name
def resolve_safety_alias_device_display_name(
    model: TwinCATProjectModel,
    alias_device_record: SafetyProjectArtifactDetailRecord,
) -> str:

    """ Resolve Safety Alias Device Display Name """

    duplicate_name_count = sum(
        1
        for candidate_record in resolve_safety_alias_device_records(model)
        if candidate_record.artifact_name == alias_device_record.artifact_name
    )
    if duplicate_name_count > 1 and alias_device_record.alias_device_id:

        return f"{alias_device_record.artifact_name} (SDS {alias_device_record.alias_device_id})"

    return alias_device_record.artifact_name


# Resolve Safety Variables For Alias Device
def resolve_safety_variables_for_alias_device(
    variable_records: list[SafetyVariableRecord],
    alias_device_id: str,
) -> list[SafetyVariableRecord]:

    """ Resolve Safety Variables For Alias Device """

    return [
        variable_record
        for variable_record in variable_records
        if any(usage_record.sds_id == alias_device_id for usage_record in [*variable_record.source_usages, *variable_record.target_usages])
    ]


# Render Drive Manager Artifacts
def render_drive_manager_artifacts(model: TwinCATProjectModel) -> str:

    """ Render Drive Manager Artifacts """

    page_title = resolve_drive_manager_title(model)
    lines = [
        page_title,
        SECTION_UNDERLINE * len(page_title),
        "",
        *render_hidden_toctree(
            [
                *[build_drive_manager_page_name(drive_manager_record) for drive_manager_record in resolve_drive_manager_drive_records(model)],
                "drive_manager_diagnostics" if should_render_drive_manager_diagnostics_page(model) else "",
            ]
        ),
    ]

    if not model.drive_manager_artifact_detail_records:

        lines.extend(["No structured Drive Manager artifact records are available for this project run.", ""])
        return "\n".join(lines)

    lines.extend(
        [
            f"Structured Drive Manager Artifact Records: ``{len(model.drive_manager_artifact_detail_records)}``",
            "",
            "Summary",
            SUBSECTION_UNDERLINE * len("Summary"),
            "",
        ]
    )

    drive_manager_project_record = resolve_primary_drive_manager_project_record(model)
    drive_manager_drive_records = resolve_drive_manager_drive_records(model)
    if drive_manager_project_record is not None:

        lines.extend([f"Drive Manager Project File: ``{drive_manager_project_record.relative_path}``", ""])

    lines.extend([f"Configured Drives: ``{len(drive_manager_drive_records)}``", ""])

    lines.extend(
        [
            "Documentation",
            SUBSECTION_UNDERLINE * len("Documentation"),
            "",
        ]
    )
    for drive_manager_drive_record in drive_manager_drive_records:

        lines.append(
            f"- :doc:`{sanitize_inline_text(drive_manager_drive_record.artifact_name)} <{build_drive_manager_page_name(drive_manager_drive_record)}>`"
        )

    if should_render_drive_manager_diagnostics_page(model):

        lines.extend(["- :doc:`Diagnostic <drive_manager_diagnostics>`", ""])

    return "\n".join(lines)


# Render Drive Manager Drive Page
def render_drive_manager_drive_page(
    model: TwinCATProjectModel,
    drive_manager_drive_record: DriveManagerArtifactDetailRecord,
) -> str:

    """ Render Drive Manager Drive Page """

    page_title = drive_manager_drive_record.artifact_name
    lines = [
        page_title,
        SECTION_UNDERLINE * len(page_title),
        "",
    ]

    lines.extend(
        [
            "Summary",
            SUBSECTION_UNDERLINE * len("Summary"),
            "",
            f"Drive File: ``{drive_manager_drive_record.relative_path}``",
            "",
        ]
    )

    metadata_by_key = build_metadata_map(drive_manager_drive_record.metadata_items)
    for label_text, key_name in [
        ("Drive Type", "item-subtype"),
        ("Order Code", "order-code"),
        ("Drive Module Type", "drive-module-type"),
    ]:

        metadata_value = metadata_by_key.get(key_name, "")
        if metadata_value:

            lines.extend([f"{label_text}: ``{sanitize_inline_text(metadata_value)}``", ""])

    if drive_manager_drive_record.linked_tc_project_path:

        lines.extend([f"Linked TwinCAT Project: ``{sanitize_inline_text(drive_manager_drive_record.linked_tc_project_path)}``", ""])

    if drive_manager_drive_record.io_item_path:

        lines.extend([f"TwinCAT IO Item: ``{sanitize_inline_text(drive_manager_drive_record.io_item_path)}``", ""])

    technical_parameter_records = resolve_drive_manager_technical_parameter_records(drive_manager_drive_record)
    if technical_parameter_records:

        lines.extend(["Technical Data", SUBSECTION_UNDERLINE * len("Technical Data"), ""])
        for parameter_record in technical_parameter_records:

            lines.append(
                f"- ``{sanitize_inline_text(parameter_record.parameter_name)}``: "
                f"``{sanitize_inline_text(parameter_record.parameter_value)}``"
            )

        lines.append("")

    motor_section_records = resolve_drive_manager_matching_sections(
        drive_manager_drive_record.drive_section_records,
        {"motor"},
    )
    if motor_section_records:

        lines.extend(["Motor Settings", SUBSECTION_UNDERLINE * len("Motor Settings"), ""])
        lines.extend(render_drive_manager_section_records(motor_section_records, title_adornment="^"))

    encoder_section_records = resolve_drive_manager_matching_sections(
        drive_manager_drive_record.drive_section_records,
        {"encoder", "feedback"},
    )
    if encoder_section_records:

        lines.extend(["Encoder Settings", SUBSECTION_UNDERLINE * len("Encoder Settings"), ""])
        lines.extend(render_drive_manager_section_records(encoder_section_records, title_adornment="^"))

    remaining_section_records = resolve_drive_manager_remaining_sections(
        drive_manager_drive_record.drive_section_records,
        {"motor", "encoder", "feedback"},
    )
    if remaining_section_records:

        lines.extend(["Configuration", SUBSECTION_UNDERLINE * len("Configuration"), ""])
        lines.extend(render_drive_manager_section_records(remaining_section_records, title_adornment="^"))

    return "\n".join(lines)


# Render Drive Manager Diagnostics
def render_drive_manager_diagnostics(model: TwinCATProjectModel) -> str:

    """ Render Drive Manager Diagnostics """

    page_title = "Diagnostic"
    lines = [
        page_title,
        SECTION_UNDERLINE * len(page_title),
        "",
        f"Structured Drive Manager Artifact Records: ``{len(model.drive_manager_artifact_detail_records)}``",
        "",
        "Artifact Category Counts",
        SUBSECTION_UNDERLINE * len("Artifact Category Counts"),
        "",
    ]

    for artifact_category, artifact_count in group_drive_manager_artifact_detail_counts(model.drive_manager_artifact_detail_records):

        lines.append(f"- ``{artifact_category}``: {artifact_count}")

    if model.drive_manager_artifact_detail_records:

        lines.extend(
            [
                "",
                ".. list-table:: Structured Drive Manager artifacts",
                "   :header-rows: 1",
                "   :widths: 28 14 18 16 24",
                "",
                "   * - Relative Path",
                "     - Category",
                "     - Name",
                "     - Status",
                "     - Related Paths",
            ]
        )

        for artifact_detail_record in model.drive_manager_artifact_detail_records:

            related_paths_text = ", ".join(artifact_detail_record.related_paths) if artifact_detail_record.related_paths else "-"
            lines.extend(
                [
                    f"   * - ``{artifact_detail_record.relative_path}``",
                    f"     - ``{artifact_detail_record.artifact_category}``",
                    f"     - ``{artifact_detail_record.artifact_name}``",
                    f"     - ``{artifact_detail_record.extraction_status}``",
                    f"     - ``{related_paths_text}``",
                ]
            )

    else:

        lines.extend(["No structured Drive Manager artifact rows are available for diagnostics.", ""])

    for artifact_detail_record in model.drive_manager_artifact_detail_records:

        section_title = artifact_detail_record.relative_path
        lines.extend(
            [
                "",
                section_title,
                SUBSECTION_UNDERLINE * len(section_title),
                "",
                f"Artifact Category: ``{artifact_detail_record.artifact_category}``",
                "",
                f"Artifact Name: ``{artifact_detail_record.artifact_name}``",
                "",
                f"Suffix: ``{artifact_detail_record.suffix}``",
                "",
                f"Extraction Status: ``{artifact_detail_record.extraction_status}``",
                "",
            ]
        )

        if artifact_detail_record.status_detail:

            lines.extend([f"Status Detail: {sanitize_rst_paragraph_text(artifact_detail_record.status_detail)}", ""])

        if artifact_detail_record.metadata_items:

            lines.extend(["Metadata", "^" * len("Metadata"), ""])

            for metadata_item in artifact_detail_record.metadata_items:

                lines.append(f"- ``{sanitize_inline_text(metadata_item)}``")

            lines.append("")

        if artifact_detail_record.related_paths:

            lines.extend(["Related Paths", "^" * len("Related Paths"), ""])

            for related_path in artifact_detail_record.related_paths:

                lines.append(f"- ``{related_path}``")

            lines.append("")

    return "\n".join(lines)


# Resolve Drive Manager Title
def resolve_drive_manager_title(model: TwinCATProjectModel) -> str:

    """ Resolve Drive Manager Title """

    drive_manager_project_record = resolve_primary_drive_manager_project_record(model)
    if drive_manager_project_record is not None and drive_manager_project_record.artifact_name.strip():

        return sanitize_inline_text(drive_manager_project_record.artifact_name)

    return "Drive Manager"


# Resolve Primary Drive Manager Project Record
def resolve_primary_drive_manager_project_record(model: TwinCATProjectModel) -> DriveManagerArtifactDetailRecord | None:

    """ Resolve Primary Drive Manager Project Record """

    for artifact_detail_record in model.drive_manager_artifact_detail_records:

        if artifact_detail_record.artifact_category == "drive-manager-project":

            return artifact_detail_record

    return None


# Resolve Drive Manager Drive Records
def resolve_drive_manager_drive_records(model: TwinCATProjectModel) -> list[DriveManagerArtifactDetailRecord]:

    """ Resolve Drive Manager Drive Records """

    return [
        artifact_detail_record
        for artifact_detail_record in model.drive_manager_artifact_detail_records
        if artifact_detail_record.artifact_category == "drive-manager-drive"
    ]


# Build Drive Manager Page Name
def build_drive_manager_page_name(drive_manager_drive_record: DriveManagerArtifactDetailRecord) -> str:

    """ Build Drive Manager Page Name """

    return f"drive_manager_{build_page_name(drive_manager_drive_record.relative_path)}"


# Resolve Drive Manager Technical Parameter Records
def resolve_drive_manager_technical_parameter_records(
    drive_manager_drive_record: DriveManagerArtifactDetailRecord,
) -> list[DriveManagerParameterRecord]:

    """ Resolve Drive Manager Technical Parameter Records """

    metadata_by_key = build_metadata_map(drive_manager_drive_record.metadata_items)
    parameter_records: list[DriveManagerParameterRecord] = []
    for label_text, key_name in [
        ("Item ID", "item-id"),
        ("Drive Subtype", "item-subtype"),
        ("Child Count", "child-count"),
        ("Drive Module Type", "drive-module-type"),
        ("Order Code", "order-code"),
    ]:

        metadata_value = metadata_by_key.get(key_name, "")
        if metadata_value:

            parameter_records.append(DriveManagerParameterRecord(parameter_name=label_text, parameter_value=metadata_value))

    for section_path in [
        "FirmwareVersion",
        "BootloaderVersion",
        "CatalogNo",
        "HardwareVersion",
        "SerialNr",
        "ProductRevision",
    ]:

        parameter_value = resolve_drive_manager_parameter_value_by_path(drive_manager_drive_record.drive_section_records, section_path)
        if parameter_value:

            parameter_records.append(DriveManagerParameterRecord(parameter_name=section_path, parameter_value=parameter_value))

    return parameter_records


# Resolve Drive Manager Parameter Value By Path
def resolve_drive_manager_parameter_value_by_path(
    drive_section_records: list[DriveManagerSectionRecord],
    section_name: str,
) -> str:

    """ Resolve Drive Manager Parameter Value By Path """

    for section_record in drive_section_records:

        if section_record.section_name == section_name and len(section_record.parameter_records) == 1:

            return section_record.parameter_records[0].parameter_value

    return ""


# Resolve Drive Manager Matching Sections
def resolve_drive_manager_matching_sections(
    drive_section_records: list[DriveManagerSectionRecord],
    matched_name_tokens: set[str],
) -> list[DriveManagerSectionRecord]:

    """ Resolve Drive Manager Matching Sections """

    matched_sections: list[DriveManagerSectionRecord] = []
    for section_record in drive_section_records:

        matched_sections.extend(collect_drive_manager_matching_sections(section_record, matched_name_tokens))

    return matched_sections


# Collect Drive Manager Matching Sections
def collect_drive_manager_matching_sections(
    section_record: DriveManagerSectionRecord,
    matched_name_tokens: set[str],
) -> list[DriveManagerSectionRecord]:

    """ Collect Drive Manager Matching Sections """

    normalized_section_name = section_record.section_name.lower()
    matched_sections: list[DriveManagerSectionRecord] = []
    if any(matched_token in normalized_section_name for matched_token in matched_name_tokens):

        matched_sections.append(section_record)

    for child_section in section_record.child_sections:

        matched_sections.extend(collect_drive_manager_matching_sections(child_section, matched_name_tokens))

    return matched_sections


# Resolve Drive Manager Remaining Sections
def resolve_drive_manager_remaining_sections(
    drive_section_records: list[DriveManagerSectionRecord],
    excluded_name_tokens: set[str],
) -> list[DriveManagerSectionRecord]:

    """ Resolve Drive Manager Remaining Sections """

    return [
        section_record
        for section_record in drive_section_records
        if not any(excluded_token in section_record.section_name.lower() for excluded_token in excluded_name_tokens)
        and section_record.section_name not in {"FirmwareVersion", "BootloaderVersion", "CatalogNo", "HardwareVersion", "SerialNr", "ProductRevision"}
    ]


# Render Drive Manager Section Records
def render_drive_manager_section_records(
    section_records: list[DriveManagerSectionRecord],
    title_adornment: str,
) -> list[str]:

    """ Render Drive Manager Section Records """

    lines: list[str] = []
    for section_record in section_records:

        lines.extend([section_record.section_name, title_adornment * len(section_record.section_name), ""])
        if section_record.attributes:

            lines.append(f"Attributes: ``{sanitize_inline_text(', '.join(section_record.attributes))}``")
            lines.append("")

        for parameter_record in section_record.parameter_records:

            lines.append(
                f"- ``{sanitize_inline_text(parameter_record.parameter_name)}``: "
                f"``{sanitize_inline_text(parameter_record.parameter_value)}``"
            )

        if section_record.parameter_records:

            lines.append("")

        if section_record.child_sections:

            lines.extend(render_drive_manager_section_records(section_record.child_sections, "~"))

    return lines


# Build Metadata Map
def build_metadata_map(metadata_items: list[str]) -> dict[str, str]:

    """ Build Metadata Map """

    metadata_map: dict[str, str] = {}
    for metadata_item in metadata_items:

        if "=" not in metadata_item:

            continue

        metadata_key, metadata_value = metadata_item.split("=", 1)
        metadata_map[metadata_key.strip()] = metadata_value.strip()

    return metadata_map


# Render Scope Artifacts
def render_scope_artifacts(model: TwinCATProjectModel) -> str:

    """ Render Scope Artifacts """

    page_title = resolve_scope_project_title(model)
    lines = [
        page_title,
        SECTION_UNDERLINE * len(page_title),
        "",
        *render_hidden_toctree(
            [
                *[build_scope_page_name(scope_record) for scope_record in resolve_scope_configuration_records(model)],
            ]
        ),
    ]

    if not model.scope_artifact_detail_records:

        lines.extend(["No structured Scope artifact records are available for this project run.", ""])
        return "\n".join(lines)

    scope_project_record = resolve_primary_scope_project_record(model)
    scope_configuration_records = resolve_scope_configuration_records(model)
    lines.extend(
        [
            f"Structured Scope Artifact Records: ``{len(model.scope_artifact_detail_records)}``",
            "",
            "Summary",
            SUBSECTION_UNDERLINE * len("Summary"),
            "",
        ]
    )
    if scope_project_record is not None:

        lines.extend([f"Scope Project File: ``{scope_project_record.relative_path}``", ""])

    lines.extend([f"Scopes: ``{len(scope_configuration_records)}``", ""])

    lines.extend(["Documentation", SUBSECTION_UNDERLINE * len("Documentation"), ""])
    for scope_record in scope_configuration_records:

        lines.append(f"- :doc:`{sanitize_inline_text(scope_record.artifact_name)} <{build_scope_page_name(scope_record)}>`")

    lines.append("")
    return "\n".join(lines)


# Render Scope Page
def render_scope_page(scope_record: ScopeArtifactDetailRecord) -> str:

    """ Render Scope Page """

    page_title = scope_record.artifact_name
    lines = [
        page_title,
        SECTION_UNDERLINE * len(page_title),
        "",
        "Description",
        SUBSECTION_UNDERLINE * len("Description"),
        "",
        sanitize_inline_text(scope_record.scope_description or "No scope description is available for this configuration."),
        "",
        "Summary",
        SUBSECTION_UNDERLINE * len("Summary"),
        "",
        f"Scope File: ``{scope_record.relative_path}``",
        "",
    ]

    metadata_map = build_metadata_map(scope_record.metadata_items)
    for label_text, key_name in [
        ("Auto Save Mode", "autosave-mode"),
        ("Auto Delete Mode", "autodelete-mode"),
        ("Signal Count", "symbol-count"),
        ("Submember Count", "submember-count"),
        ("Transformation Count", "transformation-count"),
        ("Enabled Flag Count", "enabled-flag-count"),
    ]:

        metadata_value = metadata_map.get(key_name, "")
        if metadata_value:

            lines.extend([f"{label_text}: ``{sanitize_inline_text(metadata_value)}``", ""])

    if scope_record.scope_signal_names:

        lines.extend(["Signals", SUBSECTION_UNDERLINE * len("Signals"), ""])
        for signal_name in scope_record.scope_signal_names:

            lines.append(f"- ``{sanitize_inline_text(signal_name)}``")

        lines.append("")

    return "\n".join(lines)


# Resolve Scope Project Title
def resolve_scope_project_title(model: TwinCATProjectModel) -> str:

    """ Resolve Scope Project Title """

    scope_project_record = resolve_primary_scope_project_record(model)
    if scope_project_record is not None and scope_project_record.artifact_name.strip():

        return sanitize_inline_text(scope_project_record.artifact_name)

    return "Scope Project"


# Resolve Primary Scope Project Record
def resolve_primary_scope_project_record(model: TwinCATProjectModel) -> ScopeArtifactDetailRecord | None:

    """ Resolve Primary Scope Project Record """

    for artifact_detail_record in model.scope_artifact_detail_records:

        if artifact_detail_record.artifact_category == "scope-project":

            return artifact_detail_record

    return None


# Resolve Scope Configuration Records
def resolve_scope_configuration_records(model: TwinCATProjectModel) -> list[ScopeArtifactDetailRecord]:

    """ Resolve Scope Configuration Records """

    return [
        artifact_detail_record
        for artifact_detail_record in model.scope_artifact_detail_records
        if artifact_detail_record.artifact_category == "scope-configuration"
    ]


# Build Scope Page Name
def build_scope_page_name(scope_record: ScopeArtifactDetailRecord) -> str:

    """ Build Scope Page Name """

    return f"scope_{build_page_name(scope_record.relative_path)}"


# Render Library Dependencies
def render_library_dependencies(model: TwinCATProjectModel) -> str:

    """ Render Library Dependencies """

    page_title = "Library Dependencies"
    lines = [
        page_title,
        SECTION_UNDERLINE * len(page_title),
        "",
        f"Discovered PLC Library Dependencies: ``{len(model.library_dependency_records)}``",
        "",
    ]

    if not model.library_dependency_records:

        lines.extend(
            [
                "No PLC library placeholder references were discovered in the inspected `.plcproj` files.",
                "",
            ]
        )
        return "\n".join(lines)

    lines.extend(
        [
            ".. list-table:: PLC library dependencies",
            "   :header-rows: 1",
            "   :widths: 18 14 16 28 16 24",
            "",
            "   * - Library",
            "     - Namespace",
            "     - Vendor",
            "     - Default Resolution",
            "     - Category",
            "     - Source Project File",
        ]
    )

    for library_dependency_record in model.library_dependency_records:

        lines.extend(
            [
                f"   * - ``{library_dependency_record.library_name}``",
                f"     - ``{library_dependency_record.namespace_name or '-'}``",
                f"     - ``{library_dependency_record.vendor_name or '-'}``",
                f"     - ``{library_dependency_record.default_resolution or '-'}``",
                f"     - ``{library_dependency_record.dependency_category or '-'}``",
                f"     - ``{library_dependency_record.source_relative_path}``",
            ]
        )

    lines.append("")
    return "\n".join(lines)


# Render Symbol Page
def render_symbol_page(model: TwinCATProjectModel, normalized_symbol: NormalizedTopLevelSymbol) -> str:

    """ Render Symbol Page """

    page_title = normalized_symbol.symbol_name
    file_page_name = build_page_name(normalized_symbol.source_relative_path)

    project_name = model.project_name

    lines = [
        page_title,
        SECTION_UNDERLINE * len(page_title),
        "",
        ]

    lines.extend(render_api_signature_block(normalized_symbol))
    lines.extend(render_symbol_description_block(normalized_symbol))
    if normalized_symbol.semantic_description is not None:

        lines.extend(render_semantic_description(normalized_symbol.semantic_description))
    lines.extend(render_symbol_notes_block(normalized_symbol))
    lines.extend(
        render_symbol_overview_block(
            project_name=project_name,
            file_page_name=file_page_name,
            symbol_kind=normalized_symbol.symbol_kind,
            folder_path=normalized_symbol.folder_path,
            source_relative_path=normalized_symbol.source_relative_path,
            source_object_type=normalized_symbol.source_object_type,
            normalization_status=normalized_symbol.normalization_status,
        )
    )

    if normalized_symbol.attributes:

        lines.extend(
            [
                "Attributes",
                SUBSECTION_UNDERLINE * len("Attributes"),
                "",
            ]
        )

        for attribute_entry in normalized_symbol.attributes:

            lines.append(f"- ``{attribute_entry}``")

        lines.append("")

    if normalized_symbol.members:

        lines.extend(render_member_sections(normalized_symbol.symbol_kind, normalized_symbol.members))

    if normalized_symbol.child_symbols:

        lines.extend(["Callable Members", SUBSECTION_UNDERLINE * len("Callable Members"), ""])

        grouped_child_symbols = group_child_symbols_by_kind(normalized_symbol.child_symbols)

        if grouped_child_symbols.get("METHOD"):

            lines.extend(["Methods", "^" * len("Methods"), ""])

            for child_symbol in grouped_child_symbols["METHOD"]:

                lines.extend(render_child_symbol_summary(normalized_symbol, child_symbol))

        if grouped_child_symbols.get("ACTION"):

            lines.extend(["Actions", "^" * len("Actions"), ""])

            for child_symbol in grouped_child_symbols["ACTION"]:

                lines.extend(render_child_symbol_summary(normalized_symbol, child_symbol))

        lines.extend(
            [
                ".. toctree::",
                "   :hidden:",
                "",
            ]
        )

        for child_symbol in normalized_symbol.child_symbols:

            child_page_name = build_child_symbol_page_name(normalized_symbol, child_symbol)
            lines.append(f"   ../symbols/{child_page_name}")

        lines.append("")

    if normalized_symbol.normalization_note:

        lines.extend(
            [
                "Normalization Notes",
                SUBSECTION_UNDERLINE * len("Normalization Notes"),
                "",
                normalized_symbol.normalization_note,
                "",
            ]
        )

    return "\n".join(lines)


# Render Child Symbol Page
def render_child_symbol_page(
    model: TwinCATProjectModel,
    parent_symbol: NormalizedTopLevelSymbol,
    child_symbol: NormalizedChildSymbol,
) -> str:

    """ Render Child Symbol Page """

    page_title = f"{parent_symbol.symbol_name}.{child_symbol.child_name}"
    parent_page_name = build_symbol_page_name(parent_symbol)
    file_page_name = build_page_name(parent_symbol.source_relative_path)
    project_name = model.project_name

    lines = [
        page_title,
        SECTION_UNDERLINE * len(page_title),
        "",
        ]

    lines.extend(render_api_signature_block(child_symbol, parent_symbol))
    lines.extend(render_child_symbol_description_block(child_symbol))
    if child_symbol.semantic_description is not None:

        lines.extend(render_semantic_description(child_symbol.semantic_description))
    lines.extend(render_child_symbol_notes_block(child_symbol))
    lines.extend(
        render_child_symbol_overview_block(
            project_name=project_name,
            parent_page_name=parent_page_name,
            parent_symbol=parent_symbol,
            child_symbol=child_symbol,
            file_page_name=file_page_name,
        )
    )

    if child_symbol.attributes:

        lines.extend(
            [
                "Attributes",
                SUBSECTION_UNDERLINE * len("Attributes"),
                "",
            ]
        )

        for attribute_entry in child_symbol.attributes:

            lines.append(f"- ``{attribute_entry}``")

        lines.append("")

    if child_symbol.members:

        lines.extend(render_member_sections(child_symbol.child_kind, child_symbol.members))

    return "\n".join(lines)


# Render File Inventory
def render_file_inventory(model: TwinCATProjectModel, file_page_names: list[str]) -> str:

    """ Render File Inventory """

    page_title = "File Inventory"
    lines = [
        page_title,
        SECTION_UNDERLINE * len(page_title),
        "",
    ]

    file_page_name_by_path = {
        file_record.relative_path: page_name
        for file_record, page_name in zip(model.file_records, file_page_names, strict=False)
    }

    lines.extend(
        [
            "TwinCAT Files By Folder",
            SUBSECTION_UNDERLINE * len("TwinCAT Files By Folder"),
            "",
        ]
    )

    for folder_path, grouped_file_records in group_file_records_by_folder(model.file_records):

        folder_title = folder_path
        lines.extend([folder_title, "^" * len(folder_title), ""])
        lines.extend(
            [
                ".. list-table:: Folder file inventory",
                "   :header-rows: 1",
                "   :widths: 34 10 14 12 18 12",
                "",
                "   * - Relative Path",
                "     - Suffix",
                "     - Extraction Status",
                "     - Object Type",
                "     - Symbol",
                "     - Details",
            ]
        )

        for file_record in grouped_file_records:

            lines.extend(
                [
                    f"   * - ``{file_record.relative_path}``",
                    f"     - ``{file_record.suffix}``",
                    f"     - ``{file_record.extraction_status}``",
                    f"     - ``{file_record.container_tag}``",
                    f"     - ``{file_record.object_name}``",
                    f"     - :doc:`files/{file_page_name_by_path[file_record.relative_path]}`",
                ]
            )

        lines.append("")

    if model.unsupported_file_records:

        lines.extend(
            [
                "",
                "Unsupported But Discovered Files",
                SUBSECTION_UNDERLINE * len("Unsupported But Discovered Files"),
                "",
            ]
        )

        for unsupported_file_record in model.unsupported_file_records:

            lines.append(
                f"- ``{unsupported_file_record.relative_path}`` | suffix={unsupported_file_record.suffix} | category={unsupported_file_record.file_category}"
            )

    if model.project_artifact_records:

        lines.extend(
            [
                "",
                "Discovered Project Artifacts",
                SUBSECTION_UNDERLINE * len("Discovered Project Artifacts"),
                "",
            ]
        )

        for project_artifact_record in model.project_artifact_records:

            lines.append(render_project_file_summary(project_artifact_record))

    if model.project_artifact_detail_records:

        lines.extend(
            [
                "",
                "Structured TwinCAT Project Artifacts",
                SUBSECTION_UNDERLINE * len("Structured TwinCAT Project Artifacts"),
                "",
                "See :doc:`twincat_project_artifacts` for the dedicated TwinCAT artifact documentation page.",
            ]
        )

    if model.safety_artifact_detail_records:

        lines.extend(
            [
                "",
                "Structured Safety Project Artifacts",
                SUBSECTION_UNDERLINE * len("Structured Safety Project Artifacts"),
                "",
                "See :doc:`safety_project_artifacts` for the dedicated Safety artifact documentation page.",
            ]
        )

    if model.drive_manager_artifact_detail_records:

        lines.extend(
            [
                "",
                "Structured Drive Manager Artifacts",
                SUBSECTION_UNDERLINE * len("Structured Drive Manager Artifacts"),
                "",
                "See :doc:`drive_manager_artifacts` for the dedicated Drive Manager artifact documentation page.",
            ]
        )

    if model.scope_artifact_detail_records:

        lines.extend(
            [
                "",
                "Structured Scope Artifacts",
                SUBSECTION_UNDERLINE * len("Structured Scope Artifacts"),
                "",
                "See :doc:`scope_artifacts` for the dedicated Scope artifact documentation page.",
            ]
        )

    if model.library_dependency_records:

        lines.extend(
            [
                "",
                "Discovered Library Dependencies",
                SUBSECTION_UNDERLINE * len("Discovered Library Dependencies"),
                "",
                "See :doc:`library_dependencies` for the dedicated dependency inventory page.",
                "",
                ".. list-table:: Library dependencies",
                "   :header-rows: 1",
                "   :widths: 20 18 30 24",
                "",
                "   * - Library",
                "     - Namespace",
                "     - Default Resolution",
                "     - Source Project File",
            ]
        )

        for library_dependency_record in model.library_dependency_records:

            lines.extend(
                [
                    f"   * - ``{library_dependency_record.library_name}``",
                    f"     - ``{library_dependency_record.namespace_name or '-'}``",
                    f"     - ``{library_dependency_record.default_resolution or '-'}``",
                    f"     - ``{library_dependency_record.source_relative_path}``",
                ]
            )

    if model.extra_artifact_records:

        lines.extend(
            [
                "",
                "Python MATLAB C++ Artifacts Requiring Manual Documentation Decisions",
                SUBSECTION_UNDERLINE * len("Python MATLAB C++ Artifacts Requiring Manual Documentation Decisions"),
                "",
            ]
        )

        for artifact_language, grouped_artifact_records in group_extra_artifacts_by_language(model.extra_artifact_records):

            lines.append(f"{artifact_language}")
            lines.append("^" * len(artifact_language))
            lines.append("")

            for extra_artifact_record in grouped_artifact_records:

                lines.append(render_extra_artifact_summary(extra_artifact_record))

            lines.append("")

        for decision_status, artifact_count in group_extra_artifact_decision_counts(model.extra_artifact_records):

            lines.append(f"- decision=``{decision_status}``: {artifact_count}")

    lines.extend(render_hidden_toctree([f"files/{page_name}" for page_name in file_page_names]))
    lines.append("")
    return "\n".join(lines)


# Render File Page
def render_file_page(model: TwinCATProjectModel, file_record: TwinCATFileRecord) -> str:

    """ Render File Page """

    page_title = file_record.object_name
    project_name = model.project_name

    lines = [
        page_title,
        SECTION_UNDERLINE * len(page_title),
        "",
        f"Project: ``{project_name}``",
        "",
        f"Relative Path: ``{file_record.relative_path}``",
        "",
        f"Folder Path: ``{file_record.folder_path}``",
        "",
        f"Extraction Status: ``{file_record.extraction_status}``",
        "",
        f"Object Type: ``{file_record.container_tag}``",
        "",
        f"Top-Level Group: ``{file_record.top_level_group}``",
        "",
        f"Implementation Present: ``{file_record.implementation_present}``",
        "",
        f"POU Methods: ``{len(file_record.pou_method_records)}``",
        "",
        f"POU Actions: ``{len(file_record.pou_action_records)}``",
        "",
    ]

    if file_record.status_detail:

        lines.extend(
            [
                "Extraction Notes",
                SUBSECTION_UNDERLINE * len("Extraction Notes"),
                "",
                file_record.status_detail,
                "",
            ]
        )

    if file_record.file_semantic_summary is not None:

        lines.extend(render_file_semantic_summary(file_record.file_semantic_summary))

    if file_record.manual_override_text:

        lines.extend(render_manual_override_block(file_record.manual_override_text))

    if file_record.parsed_declaration is not None:

        lines.extend(render_parsed_declaration(file_record.parsed_declaration))

    if file_record.pou_method_records:

        lines.extend(render_pou_methods(file_record.pou_method_records))

    if file_record.pou_action_records:

        lines.extend(render_pou_actions(file_record.pou_action_records))

    if file_record.declaration_preview:

        lines.extend(
            [
                "Declaration Preview",
                SUBSECTION_UNDERLINE * len("Declaration Preview"),
                "",
                ".. code-block:: text",
                "",
            ]
        )
        lines.extend([f"   {line}" if line else "" for line in file_record.declaration_preview.splitlines()])
        lines.append("")

    return "\n".join(lines)


# Render File Semantic Summary
def render_file_semantic_summary(file_semantic_summary: FileSemanticSummary) -> list[str]:

    """ Render File Semantic Summary """

    lines = [
        "File Semantic Summary",
        SUBSECTION_UNDERLINE * len("File Semantic Summary"),
        "",
        f"Status: ``{file_semantic_summary.summary_status}``",
        "",
    ]

    if file_semantic_summary.artifact_kind:

        lines.extend([f"Artifact Kind: ``{file_semantic_summary.artifact_kind}``", ""])

    if file_semantic_summary.subsystem_hint:

        lines.extend([f"Subsystem Hint: ``{file_semantic_summary.subsystem_hint}``", ""])

    if file_semantic_summary.purpose_summary:

        lines.extend([f"Purpose: {sanitize_rst_paragraph_text(file_semantic_summary.purpose_summary)}", ""])

    if file_semantic_summary.responsibility_summary:

        lines.extend([f"Responsibility: {sanitize_rst_paragraph_text(file_semantic_summary.responsibility_summary)}", ""])

    if file_semantic_summary.subsystem_role_summary:

        lines.extend([f"Subsystem Role: {sanitize_rst_paragraph_text(file_semantic_summary.subsystem_role_summary)}", ""])

    if file_semantic_summary.collaboration_summary:

        lines.extend([f"Collaboration: {sanitize_rst_paragraph_text(file_semantic_summary.collaboration_summary)}", ""])

    if file_semantic_summary.clarification_needed and file_semantic_summary.clarification_reason:

        lines.extend(
            [
                f"Clarification Needed: {sanitize_rst_paragraph_text(file_semantic_summary.clarification_reason)}",
                "",
            ]
        )

    if file_semantic_summary.evidence_items:

        lines.extend(["Evidence", "^" * len("Evidence"), ""])

        for evidence_item in file_semantic_summary.evidence_items:

            lines.append(f"- ``{sanitize_inline_text(evidence_item)}``")

        lines.append("")

    return lines


# Render Manual Override Block
def render_manual_override_block(override_text: str) -> list[str]:

    """ Render Manual Override Block """

    lines = [
        "Curated Documentation Override",
        SUBSECTION_UNDERLINE * len("Curated Documentation Override"),
        "",
    ]

    lines.extend(render_curated_text_block(override_text))
    if not lines[-1] == "":

        lines.append("")

    return lines


# Render Curated Text Block
def render_curated_text_block(override_text: str) -> list[str]:

    """ Render Curated Text Block """

    curated_sections = parse_curated_text_sections(override_text)
    if curated_sections:

        return render_curated_sections(curated_sections)

    return render_curated_text_block_without_sections(override_text)


# Parse Curated Text Sections
def parse_curated_text_sections(override_text: str) -> list[tuple[str, str]]:

    """ Parse Curated Text Sections """

    curated_sections: list[tuple[str, str]] = []
    current_section_name = ""
    current_section_lines: list[str] = []

    for raw_line in override_text.splitlines():

        stripped_line = raw_line.strip()
        if stripped_line.startswith("[") and stripped_line.endswith("]") and len(stripped_line) > 2:

            if current_section_name and current_section_lines:

                curated_sections.append((current_section_name, "\n".join(current_section_lines).strip()))

            current_section_name = stripped_line[1:-1].strip()
            current_section_lines = []
            continue

        if current_section_name:

            current_section_lines.append(raw_line)

    if current_section_name and current_section_lines:

        curated_sections.append((current_section_name, "\n".join(current_section_lines).strip()))

    return [(section_name, section_text) for section_name, section_text in curated_sections if section_name and section_text]


# Render Curated Sections
def render_curated_sections(curated_sections: list[tuple[str, str]]) -> list[str]:

    """ Render Curated Sections """

    lines: list[str] = []

    for section_name, section_text in curated_sections:

        normalized_section_name = sanitize_inline_text(section_name)
        lines.extend([normalized_section_name, "^" * len(normalized_section_name), ""])
        lines.extend(render_curated_text_block_without_sections(section_text))

    return lines


# Render Curated Text Block Without Sections
def render_curated_text_block_without_sections(override_text: str) -> list[str]:

    """ Render Curated Text Block Without Sections """

    lines: list[str] = []
    paragraph_fragments: list[str] = []

    for raw_line in override_text.splitlines():

        normalized_line = sanitize_inline_text(raw_line)
        if normalized_line:

            paragraph_fragments.append(normalized_line)
            continue

        if paragraph_fragments:

            lines.append(" ".join(paragraph_fragments))
            lines.append("")
            paragraph_fragments = []

    if paragraph_fragments:

        lines.append(" ".join(paragraph_fragments))
        lines.append("")

    if not lines:

        lines.append("")

    return lines


# Render Diagnostics
def render_diagnostics(model: TwinCATProjectModel, workspace_state: WorkspaceState | None = None) -> str:

    """ Render Diagnostics """

    page_title = "Diagnostics"
    lines = [
        page_title,
        SECTION_UNDERLINE * len(page_title),
        "",
        *render_project_overview_navigation_links(model, relative_prefix="../"),
    ]

    lines.extend(render_diagnostic_summary(model, workspace_state))

    if not model.diagnostics:

        lines.extend(["No diagnostics were recorded during this run.", ""])
        return "\n".join(lines)

    for diagnostic_entry in model.diagnostics:

        lines.append(f"- ``{sanitize_inline_text(diagnostic_entry)}``")

    lines.append("")
    return "\n".join(lines)


# Render Diagnostic Summary
def render_diagnostic_summary(model: TwinCATProjectModel, workspace_state: WorkspaceState | None = None) -> list[str]:

    """ Render Diagnostic Summary """

    summary_lines = [
        "Summary",
        SUBSECTION_UNDERLINE * len("Summary"),
        "",
        f"- Project Name: ``{model.project_name}``",
        f"- Resolved Input Path: ``{model.resolved_input_path}``",
        f"- Project Root: ``{model.project_root}``",
        f"- Root Detection Confidence: ``{model.root_detection_confidence}``",
        f"- Extraction Mode: ``{model.extraction_mode}``",
        f"- Publish Target: ``{model.publish_target}``",
        f"- Publish Directory: ``{model.generated_publish_dir}``",
        f"- Extracted Files: ``{count_by_status(model.file_records, 'extracted')}``",
        f"- Supported Files With Extraction Issues: ``{len(model.file_records) - count_by_status(model.file_records, 'extracted')}``",
        f"- Unsupported Discovered Files: ``{len(model.unsupported_file_records)}``",
        f"- Ignored Project Indicator Files: ``{len(model.ignored_file_records)}``",
        f"- Discovered Project Artifacts: ``{len(model.project_artifact_records)}``",
        f"- Structured Safety Artifacts: ``{len(model.safety_artifact_detail_records)}``",
        f"- Structured Drive Manager Artifacts: ``{len(model.drive_manager_artifact_detail_records)}``",
        f"- Structured Scope Artifacts: ``{len(model.scope_artifact_detail_records)}``",
        f"- Discovered Libraries: ``{len(model.library_dependency_records)}``",
        f"- Discovered PlcOpen XML Candidates: ``{len(model.plcopen_candidate_records)}``",
        f"- Extra Artifacts Requiring Decisions: ``{len(model.extra_artifact_records)}``",
        f"- Top-Level Program Elements: ``{len(model.normalized_symbols)}``",
        "",
    ]

    if model.project_semantic_summary is not None:

        summary_lines.extend(render_project_semantic_summary(model.project_semantic_summary))

    if workspace_state is not None:

        summary_lines.extend(render_review_workflow_summary(workspace_state))

    if model.manual_override_text:

        summary_lines.extend(render_manual_override_block(model.manual_override_text))

    if model.file_records:

        summary_lines.extend(["Folder Groups", SUBSECTION_UNDERLINE * len("Folder Groups"), ""])

        for folder_path, file_count in group_counts(model.file_records):

            summary_lines.append(f"- ``{folder_path}``: {file_count} files")

        summary_lines.append("")

    if model.normalized_symbols:

        summary_lines.extend(
            [
                "Top-Level Program Elements By Kind",
                SUBSECTION_UNDERLINE * len("Top-Level Program Elements By Kind"),
                "",
            ]
        )

        for symbol_kind, symbol_count in group_symbol_kind_counts(model.normalized_symbols):

            summary_lines.append(f"- ``{resolve_symbol_kind_title(symbol_kind)}``: {symbol_count}")

        summary_lines.append("")

    if model.project_structure_indicators:

        summary_lines.extend(
            [
                "Project Structure Indicators",
                SUBSECTION_UNDERLINE * len("Project Structure Indicators"),
                "",
            ]
        )

        for indicator_entry in model.project_structure_indicators:

            summary_lines.append(f"- ``{indicator_entry}``")

        summary_lines.append("")

    if model.unsupported_file_records:

        summary_lines.extend(
            [
                "Unsupported Discovered Files",
                SUBSECTION_UNDERLINE * len("Unsupported Discovered Files"),
                "",
            ]
        )

        for unsupported_file_record in model.unsupported_file_records:

            summary_lines.append(render_project_file_summary(unsupported_file_record))

        summary_lines.append("")

    if model.project_artifact_records:

        summary_lines.extend(
            [
                "Project Artifacts",
                SUBSECTION_UNDERLINE * len("Project Artifacts"),
                "",
            ]
        )

        for file_category, artifact_count in group_project_file_counts(model.project_artifact_records):

            summary_lines.append(f"- ``{file_category}``: {artifact_count} files")

        if model.project_artifact_records:

            summary_lines.append("")

        for project_artifact_record in model.project_artifact_records:

            summary_lines.append(render_project_file_summary(project_artifact_record))

        summary_lines.append("")

    if model.safety_artifact_detail_records:

        summary_lines.extend(
            [
                "Safety Artifacts",
                SUBSECTION_UNDERLINE * len("Safety Artifacts"),
                "",
            ]
        )

        for safety_artifact_record in model.safety_artifact_detail_records:

            summary_lines.append(
                f"- ``{safety_artifact_record.relative_path}`` | category={safety_artifact_record.artifact_category} | "
                f"status={safety_artifact_record.extraction_status}"
            )

        summary_lines.append("")

    if model.drive_manager_artifact_detail_records:

        summary_lines.extend(
            [
                "Drive Manager Artifacts",
                SUBSECTION_UNDERLINE * len("Drive Manager Artifacts"),
                "",
            ]
        )

        for drive_manager_artifact_record in model.drive_manager_artifact_detail_records:

            summary_lines.append(
                f"- ``{drive_manager_artifact_record.relative_path}`` | "
                f"category={drive_manager_artifact_record.artifact_category} | "
                f"status={drive_manager_artifact_record.extraction_status}"
            )

        summary_lines.append("")

    if model.scope_artifact_detail_records:

        summary_lines.extend(
            [
                "Scope Artifacts",
                SUBSECTION_UNDERLINE * len("Scope Artifacts"),
                "",
            ]
        )

        for scope_artifact_record in model.scope_artifact_detail_records:

            summary_lines.append(
                f"- ``{scope_artifact_record.relative_path}`` | "
                f"category={scope_artifact_record.artifact_category} | "
                f"status={scope_artifact_record.extraction_status}"
            )

        summary_lines.append("")

    if model.library_dependency_records:

        summary_lines.extend(
            [
                "Library Dependencies",
                SUBSECTION_UNDERLINE * len("Library Dependencies"),
                "",
            ]
        )

        for library_dependency_record in model.library_dependency_records:

            summary_lines.append(render_library_dependency_summary(library_dependency_record))

        summary_lines.append("")

    if model.plcopen_candidate_records:

        summary_lines.extend(
            [
                "PlcOpen XML Candidates",
                SUBSECTION_UNDERLINE * len("PlcOpen XML Candidates"),
                "",
            ]
        )

        for plcopen_candidate_record in model.plcopen_candidate_records:

            summary_lines.append(render_project_file_summary(plcopen_candidate_record))

        summary_lines.append("")

    if model.extra_artifact_records:

        summary_lines.extend(
            [
                "Extra Artifacts",
                SUBSECTION_UNDERLINE * len("Extra Artifacts"),
                "",
            ]
        )

        for artifact_language, artifact_count in group_extra_artifact_language_counts(model.extra_artifact_records):

            summary_lines.append(f"- ``{artifact_language}``: {artifact_count}")

        summary_lines.append("")

        for decision_status, artifact_count in group_extra_artifact_decision_counts(model.extra_artifact_records):

            summary_lines.append(f"- decision=``{decision_status}``: {artifact_count}")

        summary_lines.append("")

        for extra_artifact_record in model.extra_artifact_records:

            summary_lines.append(render_extra_artifact_summary(extra_artifact_record))

        summary_lines.append("")

    return summary_lines


# Render Review Workflow Summary
def render_review_workflow_summary(workspace_state: WorkspaceState) -> list[str]:

    """ Render Review Workflow Summary """

    review_summary = summarize_review_items(workspace_state)
    extra_artifact_decision_summary = summarize_extra_artifact_decisions(workspace_state)
    manual_override_summary = summarize_manual_override_merge_statuses(workspace_state)
    return [
        "Review Workflow Summary",
        SUBSECTION_UNDERLINE * len("Review Workflow Summary"),
        "",
        f"Review Items Total: ``{review_summary['total']}``",
        "",
        f"Review Items Open: ``{review_summary['open']}``",
        "",
        f"Review Items Resolved: ``{review_summary['resolved']}``",
        "",
        f"Open Warnings: ``{review_summary['open_warnings']}``",
        "",
        f"Open Errors: ``{review_summary['open_errors']}``",
        "",
        "Extra Artifact Governance",
        "^" * len("Extra Artifact Governance"),
        "",
        f"- Pending Decisions: ``{extra_artifact_decision_summary['pending']}``",
        f"- Approved For General Summary: ``{extra_artifact_decision_summary['general-summary-only']}``",
        f"- Approved For Detailed Documentation: ``{extra_artifact_decision_summary['detailed-documentation-approved']}``",
        "",
        "Manual Override Preservation",
        "^" * len("Manual Override Preservation"),
        "",
        f"- Preserved Overrides: ``{manual_override_summary['preserved']}``",
        f"- Review-Needed Overrides: ``{manual_override_summary['review-needed']}``",
        f"- Blocked Overrides: ``{manual_override_summary['blocked']}``",
        f"- Incompatible Overrides: ``{manual_override_summary['incompatible']}``",
        "",
        "Publish Policy: publication remains allowed even when review items stay open.",
        "",
    ]


# Render Navigation Links
def render_navigation_links(navigation_entries: list[tuple[str, str]]) -> list[str]:

    """ Render Navigation Links """

    lines = [
        "Related Pages",
        SUBSECTION_UNDERLINE * len("Related Pages"),
        "",
    ]

    for navigation_label, navigation_target in navigation_entries:

        lines.append(f"- :doc:`{navigation_label} <{navigation_target}>`")

    lines.append("")
    return lines


# Render Project Overview Navigation Links
def render_project_overview_navigation_links(
    model: TwinCATProjectModel,
    relative_prefix: str = "",
) -> list[str]:

    """ Render Project Overview Navigation Links """

    navigation_entries: list[tuple[str, str]] = [
        ("Introduction", f"{relative_prefix}project_overview"),
        ("Project Tree", "project-overview-project-tree"),
        ("Installation", f"{relative_prefix}project_installation"),
        ("Guides", f"{relative_prefix}project_guides"),
        ("Examples", f"{relative_prefix}project_examples"),
    ]

    if show_diagnostics_in_site(model):

        navigation_entries.append(("Diagnostics", f"{relative_prefix}diagnostics/index"))

    lines = [
        "Site Index",
        SUBSECTION_UNDERLINE * len("Site Index"),
        "",
    ]

    for navigation_label, navigation_target in navigation_entries:

        if navigation_label == "Project Tree":

            lines.append(f"- :ref:`{navigation_label} <{navigation_target}>`")
            continue

        lines.append(f"- :doc:`{navigation_label} <{navigation_target}>`")

    lines.append("")
    return lines


# Render Section Navigation Links
def render_section_navigation_links(
    model: TwinCATProjectModel,
    relative_prefix: str = "",
) -> list[str]:

    """ Render Section Navigation Links """

    navigation_entries: list[tuple[str, str]] = [("Site Index", f"{relative_prefix}index")]

    if is_site_section_visible(model, "project_overview"):

        navigation_entries.append(("Introduction", f"{relative_prefix}project_overview"))

    if is_site_section_visible(model, "plc_reference"):

        navigation_entries.append((resolve_plc_reference_title(model), f"{relative_prefix}plc_overview"))

    if is_site_section_visible(model, "safety_project", content_present=bool(model.safety_artifact_detail_records)):

        navigation_entries.append(("Safety", f"{relative_prefix}safety_project_artifacts"))

    if is_site_section_visible(model, "drive_manager", content_present=bool(model.drive_manager_artifact_detail_records)):

        navigation_entries.append(("Drive Manager", f"{relative_prefix}drive_manager_artifacts"))

    if is_site_section_visible(model, "scope_project", content_present=bool(model.scope_artifact_detail_records)):

        navigation_entries.append(("Scope Project", f"{relative_prefix}scope_artifacts"))

    if show_extra_artifacts_in_site(model):

        navigation_entries.append(("Extra", f"{relative_prefix}extra_artifacts"))

    if show_diagnostics_in_site(model):

        navigation_entries.append(("Diagnostics", f"{relative_prefix}diagnostics/index"))

    return render_navigation_links(navigation_entries)


# Render Project Semantic Summary
def render_project_semantic_summary(project_semantic_summary: ProjectSemanticSummary) -> list[str]:

    """ Render Project Semantic Summary """

    lines = [
        "Project Semantic Summary",
        SUBSECTION_UNDERLINE * len("Project Semantic Summary"),
        "",
        f"Status: ``{project_semantic_summary.summary_status}``",
        "",
    ]

    if project_semantic_summary.purpose_summary:

        lines.extend([f"Purpose: {sanitize_rst_paragraph_text(project_semantic_summary.purpose_summary)}", ""])

    if project_semantic_summary.organization_summary:

        lines.extend([f"Organization: {sanitize_rst_paragraph_text(project_semantic_summary.organization_summary)}", ""])

    if project_semantic_summary.collaboration_summary:

        lines.extend([f"Collaboration: {sanitize_rst_paragraph_text(project_semantic_summary.collaboration_summary)}", ""])

    if project_semantic_summary.prominent_symbols:

        lines.extend(["Prominent Program Elements", "^" * len("Prominent Program Elements"), ""])

        for symbol_name in project_semantic_summary.prominent_symbols:

            lines.append(f"- ``{symbol_name}``")

        lines.append("")

    if project_semantic_summary.subsystem_groups:

        lines.extend(["Subsystem Groups", "^" * len("Subsystem Groups"), ""])

        for subsystem_group in project_semantic_summary.subsystem_groups:

            lines.append(f"- ``{subsystem_group}``")

        lines.append("")

    if project_semantic_summary.collaboration_items:

        lines.extend(["Collaboration Links", "^" * len("Collaboration Links"), ""])

        for collaboration_item in project_semantic_summary.collaboration_items:

            lines.append(f"- ``{sanitize_inline_text(collaboration_item)}``")

        lines.append("")

    if project_semantic_summary.clarification_needed and project_semantic_summary.clarification_reason:

        lines.extend(
            [
                f"Clarification Needed: {sanitize_rst_paragraph_text(project_semantic_summary.clarification_reason)}",
                "",
            ]
        )

    if project_semantic_summary.evidence_items:

        lines.extend(["Evidence", "^" * len("Evidence"), ""])

        for evidence_item in project_semantic_summary.evidence_items:

            lines.append(f"- ``{sanitize_inline_text(evidence_item)}``")

        lines.append("")

    return lines


# Group Counts
def group_counts(file_records: list[TwinCATFileRecord]) -> list[tuple[str, int]]:

    """ Group Counts """

    grouped_counts: dict[str, int] = {}

    for file_record in file_records:

        grouped_counts[file_record.folder_path] = grouped_counts.get(file_record.folder_path, 0) + 1

    return sorted(grouped_counts.items())


# Group Project Artifact Detail Counts
def group_project_artifact_detail_counts(
    artifact_detail_records: list[TwinCATProjectArtifactDetailRecord],
) -> list[tuple[str, int]]:

    """ Group Project Artifact Detail Counts """

    grouped_counts: dict[str, int] = {}

    for artifact_detail_record in artifact_detail_records:

        grouped_counts[artifact_detail_record.artifact_category] = (
            grouped_counts.get(artifact_detail_record.artifact_category, 0) + 1
        )

    return sorted(grouped_counts.items())


# Group Safety Artifact Detail Counts
def group_safety_artifact_detail_counts(
    artifact_detail_records: list[SafetyProjectArtifactDetailRecord],
) -> list[tuple[str, int]]:

    """ Group Safety Artifact Detail Counts """

    grouped_counts: dict[str, int] = {}

    for artifact_detail_record in artifact_detail_records:

        grouped_counts[artifact_detail_record.artifact_category] = (
            grouped_counts.get(artifact_detail_record.artifact_category, 0) + 1
        )

    return sorted(grouped_counts.items())


# Group Drive Manager Artifact Detail Counts
def group_drive_manager_artifact_detail_counts(
    artifact_detail_records: list[DriveManagerArtifactDetailRecord],
) -> list[tuple[str, int]]:

    """ Group Drive Manager Artifact Detail Counts """

    grouped_counts: dict[str, int] = {}

    for artifact_detail_record in artifact_detail_records:

        grouped_counts[artifact_detail_record.artifact_category] = (
            grouped_counts.get(artifact_detail_record.artifact_category, 0) + 1
        )

    return sorted(grouped_counts.items())


# Group Scope Artifact Detail Counts
def group_scope_artifact_detail_counts(
    artifact_detail_records: list[ScopeArtifactDetailRecord],
) -> list[tuple[str, int]]:

    """ Group Scope Artifact Detail Counts """

    grouped_counts: dict[str, int] = {}

    for artifact_detail_record in artifact_detail_records:

        grouped_counts[artifact_detail_record.artifact_category] = (
            grouped_counts.get(artifact_detail_record.artifact_category, 0) + 1
        )

    return sorted(grouped_counts.items())


# Group Extra Artifact Decision Counts
def group_extra_artifact_decision_counts(
    extra_artifact_records: list[ProjectExtraArtifactRecord],
) -> list[tuple[str, int]]:

    """ Group Extra Artifact Decision Counts """

    grouped_counts: dict[str, int] = {}

    for extra_artifact_record in extra_artifact_records:

        grouped_counts[extra_artifact_record.documentation_decision_status] = (
            grouped_counts.get(extra_artifact_record.documentation_decision_status, 0) + 1
        )

    return sorted(grouped_counts.items())


# Group Extra Artifact Language Counts
def group_extra_artifact_language_counts(
    extra_artifact_records: list[ProjectExtraArtifactRecord],
) -> list[tuple[str, int]]:

    """ Group Extra Artifact Language Counts """

    grouped_counts: dict[str, int] = {}

    for extra_artifact_record in extra_artifact_records:

        grouped_counts[extra_artifact_record.artifact_language] = (
            grouped_counts.get(extra_artifact_record.artifact_language, 0) + 1
        )

    return sorted(grouped_counts.items())


# Count By Status
def count_by_status(file_records: list[TwinCATFileRecord], extraction_status: str) -> int:

    """ Count By Status """

    return sum(1 for file_record in file_records if file_record.extraction_status == extraction_status)


# Group Symbol Kind Counts
def group_symbol_kind_counts(normalized_symbols: list[NormalizedTopLevelSymbol]) -> list[tuple[str, int]]:

    """ Group Symbol Kind Counts """

    grouped_counts: dict[str, int] = {}

    for normalized_symbol in normalized_symbols:

        grouped_counts[normalized_symbol.symbol_kind] = grouped_counts.get(normalized_symbol.symbol_kind, 0) + 1

    return sorted(grouped_counts.items())


# Group Project File Counts
def group_project_file_counts(project_file_records: list[TwinCATProjectFileRecord]) -> list[tuple[str, int]]:

    """ Group Project File Counts """

    grouped_counts: dict[str, int] = {}

    for project_file_record in project_file_records:

        grouped_counts[project_file_record.file_category] = grouped_counts.get(project_file_record.file_category, 0) + 1

    return sorted(grouped_counts.items())


# Render Project File Summary
def render_project_file_summary(project_file_record: TwinCATProjectFileRecord) -> str:

    """ Render Project File Summary """

    return (
        f"- ``{project_file_record.relative_path}`` | "
        f"suffix={project_file_record.suffix} | "
        f"category={project_file_record.file_category}"
    )


# Render Library Dependency Summary
def render_library_dependency_summary(library_dependency_record: TwinCATLibraryDependencyRecord) -> str:

    """ Render Library Dependency Summary """

    summary_line = (
        f"- ``{library_dependency_record.library_name}`` | "
        f"source={library_dependency_record.source_relative_path}"
    )

    if library_dependency_record.namespace_name:

        summary_line += f" | namespace={library_dependency_record.namespace_name}"

    if library_dependency_record.vendor_name:

        summary_line += f" | vendor={library_dependency_record.vendor_name}"

    return summary_line


# Render Extra Artifact Summary
def render_extra_artifact_summary(
    extra_artifact_record: ProjectExtraArtifactRecord,
    include_path: bool = True,
) -> str:

    """ Render Extra Artifact Summary """

    summary_fragments = []
    if include_path:

        summary_fragments.append(f"``{extra_artifact_record.relative_path}``")

    summary_fragments.extend(
        [
            f"language={extra_artifact_record.artifact_language}",
            f"kind={extra_artifact_record.artifact_kind}",
        ]
    )

    return f"- {' | '.join(summary_fragments)}"


# Render Extra Artifact Summary With Link
def render_extra_artifact_summary_with_link(
    extra_artifact_record: ProjectExtraArtifactRecord,
    page_target: str,
) -> str:

    """ Render Extra Artifact Summary With Link """

    linked_name = extra_artifact_record.artifact_name or Path(extra_artifact_record.relative_path).stem
    return (
        f"- :doc:`{linked_name} <{page_target}>` | "
        f"path=``{extra_artifact_record.relative_path}`` | "
        f"language={extra_artifact_record.artifact_language} | "
        f"kind={extra_artifact_record.artifact_kind}"
    )


# Render Extra Artifact Language Page
def render_extra_artifact_language_page(
    model: TwinCATProjectModel,
    artifact_language: str,
    extra_artifact_records: list[ProjectExtraArtifactRecord],
    extra_artifact_page_name_by_relative_path: dict[str, str],
) -> str:

    """ Render Extra Artifact Language Page """

    page_title = resolve_extra_artifact_language_title(artifact_language)
    lines = [
        page_title,
        SECTION_UNDERLINE * len(page_title),
        "",
        f"Documented {page_title} files: ``{len(extra_artifact_records)}``",
        "",
        *render_hidden_toctree(
            [
                f"extra_artifacts/{extra_artifact_page_name_by_relative_path[extra_artifact_record.relative_path]}"
                for extra_artifact_record in extra_artifact_records
            ]
        ),
        "Inventory",
        SUBSECTION_UNDERLINE * len("Inventory"),
        "",
    ]

    for extra_artifact_record in extra_artifact_records:

        page_name = extra_artifact_page_name_by_relative_path[extra_artifact_record.relative_path]
        lines.append(render_extra_artifact_summary_with_link(extra_artifact_record, f"extra_artifacts/{page_name}"))

    lines.append("")
    return "\n".join(lines)


# Render Extra Artifact Detail Page
def render_extra_artifact_detail_page(
    model: TwinCATProjectModel,
    extra_artifact_record: ProjectExtraArtifactRecord,
) -> str:

    """ Render Extra Artifact Detail Page """

    page_title = extra_artifact_record.artifact_name or Path(extra_artifact_record.relative_path).stem
    lines = [
        page_title,
        SECTION_UNDERLINE * len(page_title),
        "",
        *render_section_navigation_links(model, relative_prefix="../"),
        f"Relative Path: ``{extra_artifact_record.relative_path}``",
        "",
        build_extra_artifact_detail_summary(extra_artifact_record),
        "",
        "Artifact Identity",
        SUBSECTION_UNDERLINE * len("Artifact Identity"),
        "",
        f"- Name: ``{page_title}``",
        f"- Folder Context: ``{extra_artifact_record.folder_path or '.'}``",
        f"- Relative Path: ``{extra_artifact_record.relative_path}``",
        f"- Language: ``{extra_artifact_record.artifact_language}``",
        f"- Kind: ``{extra_artifact_record.artifact_kind}``",
        f"- Suffix: ``{extra_artifact_record.suffix}``",
        "",
        "Documentation Scope",
        SUBSECTION_UNDERLINE * len("Documentation Scope"),
        "",
    ]

    for detail_line in build_extra_artifact_detail_scope_items(extra_artifact_record):

        lines.append(f"- {detail_line}")

    lines.extend(
        [
            "",
            "Related Pages",
            SUBSECTION_UNDERLINE * len("Related Pages"),
            "",
            f"- Return to :doc:`Extra <../extra_artifacts>`.",
            f"- Return to :doc:`{resolve_extra_artifact_language_title(extra_artifact_record.artifact_language)} <../{build_extra_artifact_language_page_name(extra_artifact_record.artifact_language)}>`.",
            "",
        ]
    )
    return "\n".join(lines)


# Build Extra Artifact Detail Summary
def build_extra_artifact_detail_summary(extra_artifact_record: ProjectExtraArtifactRecord) -> str:

    """ Build Extra Artifact Detail Summary """

    artifact_language_title = extra_artifact_record.artifact_language.upper()
    artifact_name = extra_artifact_record.artifact_name or Path(extra_artifact_record.relative_path).stem
    return (
        f"This {artifact_language_title} {extra_artifact_record.artifact_kind} "
        f"``{artifact_name}`` is documented as an extra artifact outside the current Structured Text parser scope."
    )


# Build Extra Artifact Detail Scope Items
def build_extra_artifact_detail_scope_items(extra_artifact_record: ProjectExtraArtifactRecord) -> list[str]:

    """ Build Extra Artifact Detail Scope Items """

    return [
        "The artifact is included in the generated Extra documentation branch.",
        "The current page documents artifact identity and repository location without attempting deep language-specific semantic parsing yet.",
        "Future iterations can enrich this page with language-aware summaries once dedicated Python, MATLAB, or C/C++ analysis is implemented.",
    ]


# Resolve Extra Artifact Language Title
def resolve_extra_artifact_language_title(artifact_language: str) -> str:

    """ Resolve Extra Artifact Language Title """

    return {
        "python": "Python",
        "matlab": "MATLAB",
        "c-cpp": "C/C++",
    }.get(artifact_language, artifact_language.title())


# Filter Release Visible Extra Artifact Records
def filter_release_visible_extra_artifact_records(model: TwinCATProjectModel) -> list[ProjectExtraArtifactRecord]:

    """ Filter Release Visible Extra Artifact Records """

    if model.site_mode != "release":

        return list(model.extra_artifact_records)

    return [
        extra_artifact_record
        for extra_artifact_record in model.extra_artifact_records
        if extra_artifact_record.documentation_decision_status in RELEASE_VISIBLE_EXTRA_ARTIFACT_DECISIONS
    ]


# Filter Pending Extra Artifact Records
def filter_pending_extra_artifact_records(model: TwinCATProjectModel) -> list[ProjectExtraArtifactRecord]:

    """ Filter Pending Extra Artifact Records """

    return [
        extra_artifact_record
        for extra_artifact_record in model.extra_artifact_records
        if extra_artifact_record.documentation_decision_status == "pending"
    ]


# Filter Summary-Only Extra Artifact Records
def filter_summary_only_extra_artifact_records(model: TwinCATProjectModel) -> list[ProjectExtraArtifactRecord]:

    """ Filter Summary-Only Extra Artifact Records """

    return [
        extra_artifact_record
        for extra_artifact_record in filter_release_visible_extra_artifact_records(model)
        if extra_artifact_record.documentation_decision_status == "general-summary-only"
    ]


# Filter Detailed Extra Artifact Records
def filter_detailed_extra_artifact_records(model: TwinCATProjectModel) -> list[ProjectExtraArtifactRecord]:

    """ Filter Detailed Extra Artifact Records """

    return [
        extra_artifact_record
        for extra_artifact_record in filter_release_visible_extra_artifact_records(model)
        if extra_artifact_record.documentation_decision_status == "detailed-documentation-approved"
    ]


# Group File Records By Folder
def group_file_records_by_folder(file_records: list[TwinCATFileRecord]) -> list[tuple[str, list[TwinCATFileRecord]]]:

    """ Group File Records By Folder """

    grouped_records: dict[str, list[TwinCATFileRecord]] = {}

    for file_record in file_records:

        grouped_records.setdefault(file_record.folder_path, []).append(file_record)

    return sorted(
        (
            folder_path,
            sorted(grouped_file_records, key=lambda file_record: file_record.relative_path.lower()),
        )
        for folder_path, grouped_file_records in grouped_records.items()
    )


# Group Extra Artifacts By Language
def group_extra_artifacts_by_language(
    extra_artifact_records: list[ProjectExtraArtifactRecord],
) -> list[tuple[str, list[ProjectExtraArtifactRecord]]]:

    """ Group Extra Artifacts By Language """

    grouped_records: dict[str, list[ProjectExtraArtifactRecord]] = {}

    for extra_artifact_record in extra_artifact_records:

        grouped_records.setdefault(extra_artifact_record.artifact_language, []).append(extra_artifact_record)

    return sorted(
        (
            artifact_language,
            sorted(grouped_artifact_records, key=lambda artifact_record: artifact_record.relative_path.lower()),
        )
        for artifact_language, grouped_artifact_records in grouped_records.items()
    )


# Resolve Symbol Kind Title
def resolve_symbol_kind_title(symbol_kind: str) -> str:

    """ Resolve Symbol Kind Title """

    return PRIMARY_SYMBOL_KIND_TITLES.get(symbol_kind, symbol_kind)


# Render Symbol Folder Sections
def render_symbol_folder_sections(
    model: TwinCATProjectModel,
    normalized_symbols: list[NormalizedTopLevelSymbol],
    page_name_by_symbol_key: dict[tuple[str, str], str],
    symbol_kind: str = "",
) -> list[str]:

    """ Render Symbol Folder Sections """

    if symbol_kind in PLC_SYMBOL_GROUP_BASE_FOLDERS or symbol_kind in PLC_TREE_GROUP_SYMBOL_KINDS:

        return render_plc_symbol_folder_sections(model, normalized_symbols, page_name_by_symbol_key, symbol_kind)

    lines: list[str] = []
    grouped_symbols: dict[str, list[NormalizedTopLevelSymbol]] = {}
    folder_display_titles = resolve_folder_display_titles(
        [normalized_symbol.folder_path for normalized_symbol in normalized_symbols]
    )

    for normalized_symbol in normalized_symbols:

        grouped_symbols.setdefault(normalized_symbol.folder_path, []).append(normalized_symbol)

    for folder_path, folder_symbols in sorted(grouped_symbols.items()):

        folder_display_title = folder_display_titles[folder_path]
        lines.extend([folder_display_title, "^" * len(folder_display_title), ""])
        lines.extend([f"Folder Context: ``{folder_path}``", ""])
        lines.extend(
            [
                ".. list-table:: Top-level program elements",
                "   :header-rows: 1",
                "   :widths: 22 18 26 10 12",
                "",
                "   * - Element Name",
                "     - Source File",
                "     - Folder Scope",
                "     - Members",
                "     - Details",
            ]
        )

        for normalized_symbol in sorted(folder_symbols, key=lambda symbol_record: symbol_record.symbol_name.lower()):

            symbol_page_name = page_name_by_symbol_key[(normalized_symbol.source_relative_path, normalized_symbol.symbol_name)]
            lines.extend(
                [
                    f"   * - ``{normalized_symbol.symbol_name}``",
                    f"     - ``{normalized_symbol.source_relative_path}``",
                    f"     - ``{normalized_symbol.folder_path}``",
                    f"     - ``{len(normalized_symbol.members) + len(normalized_symbol.child_symbols)}``",
                    f"     - :doc:`symbols/{symbol_page_name}`",
                ]
            )

        lines.append("")

    lines.append("")

    return lines


# Render Plc Symbol Folder Sections
def render_plc_symbol_folder_sections(
    model: TwinCATProjectModel,
    normalized_symbols: list[NormalizedTopLevelSymbol],
    page_name_by_symbol_key: dict[tuple[str, str], str],
    symbol_kind: str,
) -> list[str]:

    """ Render Plc Symbol Folder Sections """

    lines: list[str] = []
    grouped_symbols: dict[tuple[str, ...], list[NormalizedTopLevelSymbol]] = {}

    for normalized_symbol in normalized_symbols:

        group_path = tuple(resolve_plc_symbol_group_labels(model, normalized_symbol.folder_path, symbol_kind))
        grouped_symbols.setdefault(group_path, []).append(normalized_symbol)

    root_symbols = grouped_symbols.pop((), [])
    if root_symbols:

        lines.extend(render_symbol_table(root_symbols, page_name_by_symbol_key))

    lines.extend(render_plc_symbol_group_tree((), grouped_symbols, page_name_by_symbol_key, depth=0))
    lines.append("")
    return lines


# Render Plc Symbol Group Tree
def render_plc_symbol_group_tree(
    parent_path: tuple[str, ...],
    grouped_symbols: dict[tuple[str, ...], list[NormalizedTopLevelSymbol]],
    page_name_by_symbol_key: dict[tuple[str, str], str],
    depth: int,
) -> list[str]:

    """ Render Plc Symbol Group Tree """

    lines: list[str] = []
    direct_child_labels = sorted(
        {
            group_path[len(parent_path)]
            for group_path in grouped_symbols
            if len(group_path) > len(parent_path) and group_path[: len(parent_path)] == parent_path
        }
    )

    for child_label in direct_child_labels:

        child_path = (*parent_path, child_label)
        child_symbols = grouped_symbols.get(child_path, [])
        lines.extend(
            [
                child_label,
                resolve_nested_section_underline(child_label, depth),
                "",
            ]
        )
        if child_symbols:

            lines.extend(render_symbol_table(child_symbols, page_name_by_symbol_key))

        lines.extend(render_plc_symbol_group_tree(child_path, grouped_symbols, page_name_by_symbol_key, depth + 1))

    return lines


# Render Symbol Table
def render_symbol_table(
    normalized_symbols: list[NormalizedTopLevelSymbol],
    page_name_by_symbol_key: dict[tuple[str, str], str],
) -> list[str]:

    """ Render Symbol Table """

    lines = [
        ".. list-table:: Top-level program elements",
        "   :header-rows: 1",
        "   :widths: 22 18 26 10 12",
        "",
        "   * - Element Name",
        "     - Source File",
        "     - Folder Scope",
        "     - Members",
        "     - Details",
    ]

    for normalized_symbol in sorted(normalized_symbols, key=lambda symbol_record: symbol_record.symbol_name.lower()):

        symbol_page_name = page_name_by_symbol_key[(normalized_symbol.source_relative_path, normalized_symbol.symbol_name)]
        lines.extend(
            [
                f"   * - ``{normalized_symbol.symbol_name}``",
                f"     - ``{normalized_symbol.source_relative_path}``",
                f"     - ``{normalized_symbol.folder_path}``",
                f"     - ``{len(normalized_symbol.members) + len(normalized_symbol.child_symbols)}``",
                f"     - :doc:`symbols/{symbol_page_name}`",
            ]
        )

    lines.append("")
    return lines


# Resolve Plc Symbol Group Labels
def resolve_plc_symbol_group_labels(model: TwinCATProjectModel, folder_path: str, symbol_kind: str) -> list[str]:

    """ Resolve Plc Symbol Group Labels """

    if not folder_path:

        return []

    folder_parts = [folder_part for folder_part in folder_path.split("/") if folder_part and folder_part != "root"]
    plc_root_parts = resolve_plc_root_parts_for_folder_path(model, folder_path)
    relative_parts = folder_parts[len(plc_root_parts):] if plc_root_parts and folder_parts[: len(plc_root_parts)] == plc_root_parts else folder_parts
    anchor_folder = PLC_SYMBOL_GROUP_BASE_FOLDERS.get(symbol_kind, "")

    group_parts: list[str] = []
    if anchor_folder and anchor_folder in relative_parts:

        anchor_index = relative_parts.index(anchor_folder)
        group_parts.extend(relative_parts[:anchor_index])
        group_parts.extend(relative_parts[anchor_index + 1 :])

    else:

        group_parts.extend(relative_parts)

    hidden_container_labels = PLC_SYMBOL_GROUP_HIDDEN_CONTAINERS.get(symbol_kind, set())
    visible_group_parts = [
        group_part
        for group_part in group_parts
        if group_part and group_part not in hidden_container_labels
    ]
    return [normalize_plc_navigation_group_label(group_part) for group_part in visible_group_parts]


# Resolve Plc Root Parts For Folder Path
def resolve_plc_root_parts_for_folder_path(model: TwinCATProjectModel, folder_path: str) -> list[str]:

    """ Resolve Plc Root Parts For Folder Path """

    folder_parts = [folder_part for folder_part in folder_path.split("/") if folder_part]
    plc_root_paths = resolve_plc_project_root_paths(model)
    for plc_root_path in sorted(plc_root_paths, key=len, reverse=True):

        plc_root_parts = [root_part for root_part in plc_root_path.split("/") if root_part]
        if folder_parts[: len(plc_root_parts)] == plc_root_parts:

            return plc_root_parts

    return []


# Normalize Plc Navigation Group Label
def normalize_plc_navigation_group_label(group_label: str) -> str:

    """ Normalize Plc Navigation Group Label """

    normalized_label = group_label.replace("-", "__PLC_GROUP_HYPHEN__")
    normalized_label = normalized_label.replace(" ", "-")
    normalized_label = normalized_label.replace("__PLC_GROUP_HYPHEN__", "_")
    return normalized_label


# Resolve Nested Section Underline
def resolve_nested_section_underline(section_title: str, depth: int) -> str:

    """ Resolve Nested Section Underline """

    underline_character = ["^", "\"", "~", "+"][min(depth, 3)]
    return underline_character * len(section_title)


# Resolve Plc Project Artifact Detail Records
def resolve_plc_project_artifact_detail_records(model: TwinCATProjectModel) -> list[TwinCATProjectArtifactDetailRecord]:

    """ Resolve Plc Project Artifact Detail Records """

    return [
        artifact_detail_record
        for artifact_detail_record in model.project_artifact_detail_records
        if artifact_detail_record.artifact_category == "plc-project"
    ]


# Resolve Plc Project Root Paths
def resolve_plc_project_root_paths(model: TwinCATProjectModel) -> list[str]:

    """ Resolve Plc Project Root Paths """

    plc_root_paths: list[str] = []
    for artifact_detail_record in resolve_plc_project_artifact_detail_records(model):

        if "/" not in artifact_detail_record.relative_path:

            continue

        plc_root_paths.append(artifact_detail_record.relative_path.rsplit("/", 1)[0])

    return list(dict.fromkeys(plc_root_paths))


# Resolve Plc Reference Title
def resolve_plc_reference_title(model: TwinCATProjectModel) -> str:

    """ Resolve Plc Reference Title """

    plc_project_records = resolve_plc_project_artifact_detail_records(model)
    if len(plc_project_records) == 1 and plc_project_records[0].artifact_name.strip():

        return sanitize_inline_text(plc_project_records[0].artifact_name)

    if len(plc_project_records) > 1:

        return "PLC Projects"

    return "PLC Project"


# Resolve Folder Display Titles
def resolve_folder_display_titles(folder_paths: list[str]) -> dict[str, str]:

    """ Resolve Folder Display Titles """

    unique_folder_paths = list(dict.fromkeys(folder_paths))
    leaf_counts: dict[str, int] = {}
    for folder_path in unique_folder_paths:

        folder_leaf = folder_path.split("/")[-1] if folder_path else "<root>"
        leaf_counts[folder_leaf] = leaf_counts.get(folder_leaf, 0) + 1

    display_titles: dict[str, str] = {}
    for folder_path in unique_folder_paths:

        folder_leaf = folder_path.split("/")[-1] if folder_path else "<root>"
        if leaf_counts[folder_leaf] == 1:

            display_titles[folder_path] = folder_leaf
            continue

        display_titles[folder_path] = folder_path

    return display_titles


# Render Hidden Toctree
def render_hidden_toctree(page_entries: list[str], current_page_name: str | None = None) -> list[str]:

    """ Render Hidden Toctree """

    unique_page_entries = [
        page_entry
        for page_entry in dict.fromkeys(page_entries)
        if page_entry and page_entry != current_page_name
    ]
    if not unique_page_entries:

        return []

    return [
        "",
        ".. toctree::",
        "   :hidden:",
        "",
        *[f"   {page_entry}" for page_entry in unique_page_entries],
        "",
    ]


# Prune Optional Artifact Outputs
def prune_optional_artifact_outputs(
    source_dir: Path,
    safety_pages_enabled: bool,
    safety_diagnostics_enabled: bool,
    valid_drive_manager_page_names: set[str],
    valid_scope_page_names: set[str],
) -> None:

    """ Prune Optional Artifact Outputs """

    safety_page_names = {
        "safety_project_artifacts",
        "safety_scheme",
        "safety_alias_devices",
        "safety_diagnostics",
    }
    for safety_page_name in safety_page_names:

        if safety_page_name == "safety_diagnostics":

            keep_page = safety_diagnostics_enabled

        else:

            keep_page = safety_pages_enabled

        safety_page_path = source_dir / f"{safety_page_name}.rst"
        if not keep_page and safety_page_path.exists():

            safety_page_path.unlink()

    prune_prefixed_rst_outputs(
        source_dir=source_dir,
        page_prefix="drive_manager_",
        valid_page_names=valid_drive_manager_page_names,
    )
    prune_prefixed_rst_outputs(
        source_dir=source_dir,
        page_prefix="scope_",
        valid_page_names=valid_scope_page_names,
    )


# Prune Prefixed Rst Outputs
def prune_prefixed_rst_outputs(
    source_dir: Path,
    page_prefix: str,
    valid_page_names: set[str],
) -> None:

    """ Prune Prefixed Rst Outputs """

    for candidate_path in source_dir.glob(f"{page_prefix}*.rst"):

        if candidate_path.stem not in valid_page_names:

            candidate_path.unlink()


# Prune Extra Artifact Outputs
def prune_extra_artifact_outputs(
    source_dir: Path,
    extra_artifacts_dir: Path,
    valid_language_page_names: set[str],
    valid_detail_page_names: set[str],
    extra_artifact_landing_page_enabled: bool,
) -> None:

    """ Prune Extra Artifact Outputs """

    landing_page_path = source_dir / "extra_artifacts.rst"
    if not extra_artifact_landing_page_enabled and landing_page_path.exists():

        landing_page_path.unlink()

    for language_page_path in source_dir.glob("extra_*.rst"):

        if language_page_path.stem == "extra_artifacts":

            continue

        if language_page_path.stem not in valid_language_page_names:

            language_page_path.unlink()

    for detail_page_path in extra_artifacts_dir.glob("*.rst"):

        if detail_page_path.stem not in valid_detail_page_names:

            detail_page_path.unlink()


# Build Project Tree Lines
def build_project_tree_lines(project_name: str, project_directory_paths: list[str]) -> list[str]:

    """ Build Project Tree Lines """

    tree_lines = [project_name]
    tree_children: dict[str, set[str]] = {"": set()}

    for directory_path in project_directory_paths:

        path_parts = [path_part for path_part in directory_path.split("/") if path_part]
        if not path_parts:

            continue

        current_parent = ""
        for path_part in path_parts:

            tree_children.setdefault(current_parent, set()).add(path_part)
            current_parent = f"{current_parent}/{path_part}".strip("/")
            tree_children.setdefault(current_parent, set())

    tree_lines.extend(render_project_tree_branch(tree_children, "", 0))

    return tree_lines


# Render Project Tree Branch
def render_project_tree_branch(
    tree_children: dict[str, set[str]],
    parent_path: str,
    depth: int,
) -> list[str]:

    """ Render Project Tree Branch """

    lines: list[str] = []
    child_names = sorted(tree_children.get(parent_path, set()), key=str.lower)

    for child_name in child_names:

        lines.append(f"{'    ' * depth}- {child_name}")
        child_parent_path = f"{parent_path}/{child_name}".strip("/")
        lines.extend(render_project_tree_branch(tree_children, child_parent_path, depth + 1))

    return lines


# Render Parsed Declaration
def render_parsed_declaration(parsed_declaration: STParsedDeclaration) -> list[str]:

    """ Render Parsed Declaration """

    lines = [
        "Parsed Declaration",
        SUBSECTION_UNDERLINE * len("Parsed Declaration"),
        "",
        f"Element Kind: ``{parsed_declaration.symbol_kind}``",
        "",
        f"Element Name: ``{parsed_declaration.symbol_name}``",
        "",
    ]

    if parsed_declaration.return_type:

        lines.extend([f"Return Type: ``{parsed_declaration.return_type}``", ""])

    if parsed_declaration.leading_comment or parsed_declaration.inline_comment:

        lines.extend(render_comment_block(parsed_declaration.leading_comment, parsed_declaration.inline_comment))

    if parsed_declaration.attributes:

        lines.extend(
            [
                "Attributes",
                SUBSECTION_UNDERLINE * len("Attributes"),
                "",
            ]
        )

        for attribute_entry in parsed_declaration.attributes:

            lines.append(f"- ``{attribute_entry}``")

        lines.append("")

    if parsed_declaration.sections:

        lines.extend(
            [
                "Declaration Sections",
                SUBSECTION_UNDERLINE * len("Declaration Sections"),
                "",
            ]
        )

        for declaration_section in parsed_declaration.sections:

            lines.extend(render_declaration_section(declaration_section))

    if parsed_declaration.parser_diagnostics:

        lines.extend(
            [
                "Parser Notes",
                SUBSECTION_UNDERLINE * len("Parser Notes"),
                "",
            ]
        )

        for parser_diagnostic in parsed_declaration.parser_diagnostics:

            lines.append(f"- ``{sanitize_inline_text(parser_diagnostic)}``")

        lines.append("")

    return lines


# Render POU Methods
def render_pou_methods(method_records: list[TwinCATPouMethodRecord]) -> list[str]:

    """ Render POU Methods """

    lines = [
        "Methods",
        SUBSECTION_UNDERLINE * len("Methods"),
        "",
    ]

    for method_record in method_records:

        lines.extend(render_pou_method(method_record))

    return lines


# Render POU Method
def render_pou_method(method_record: TwinCATPouMethodRecord) -> list[str]:

    """ Render POU Method """

    signature_text = build_method_record_signature_text(method_record)
    lines = [
        f".. rubric:: {signature_text}",
        "",
        f"- Folder Path: ``{method_record.folder_path or 'root'}``",
        f"- Implementation Present: ``{method_record.implementation_present}``",
    ]

    if method_record.parsed_declaration is not None:

        lines.append(f"- Return Type: ``{method_record.parsed_declaration.return_type or 'None'}``")

    if method_record.parsed_declaration is not None and method_record.parsed_declaration.sections:

        lines.append("- Declaration Groups:")
        for declaration_section in method_record.parsed_declaration.sections:

            section_title = resolve_declaration_section_title(declaration_section)
            lines.append(f"  - ``{section_title}``: {len(declaration_section.entries)} entries")

    lines.append("")

    if method_record.declaration_preview:

        lines.extend(
            [
                "Declaration Preview",
                "",
                ".. code-block:: text",
                "",
            ]
        )
        lines.extend([f"   {line}" if line else "" for line in method_record.declaration_preview.splitlines()])
        lines.append("")

    return lines


# Render POU Actions
def render_pou_actions(action_records: list[TwinCATPouActionRecord]) -> list[str]:

    """ Render POU Actions """

    lines = [
        "Actions",
        SUBSECTION_UNDERLINE * len("Actions"),
        "",
    ]

    for action_record in action_records:

        lines.extend(
            [
                f".. rubric:: {action_record.action_name}()",
                "",
                f"- Folder Path: ``{action_record.folder_path or 'root'}``",
                f"- Implementation Present: ``{action_record.implementation_present}``",
                "",
            ]
        )

    return lines


# Render Api Signature Block
def render_api_signature_block(
    symbol_record: NormalizedTopLevelSymbol | NormalizedChildSymbol,
    parent_symbol: NormalizedTopLevelSymbol | None = None,
) -> list[str]:

    """ Render Api Signature Block """

    signature_title = "Declaration"
    signature_text = build_symbol_signature_text(symbol_record, parent_symbol)

    return [
        signature_title,
        SUBSECTION_UNDERLINE * len(signature_title),
        "",
        ".. code-block:: text",
        "",
        f"   {signature_text}",
        "",
    ]


# Render Symbol Description Block
def render_symbol_description_block(normalized_symbol: NormalizedTopLevelSymbol) -> list[str]:

    """ Render Symbol Description Block """

    lines = [
        "Description",
        SUBSECTION_UNDERLINE * len("Description"),
        "",
    ]
    description_paragraphs = build_symbol_description_paragraphs(
        normalized_symbol.leading_comment,
        normalized_symbol.inline_comment,
        normalized_symbol.semantic_description,
    )

    if not description_paragraphs:

        lines.extend(["No curated description is currently available for this element.", ""])
        return lines

    for paragraph_text in description_paragraphs:

        lines.extend([paragraph_text, ""])

    return lines


# Render Child Symbol Description Block
def render_child_symbol_description_block(child_symbol: NormalizedChildSymbol) -> list[str]:

    """ Render Child Symbol Description Block """

    lines = [
        "Description",
        SUBSECTION_UNDERLINE * len("Description"),
        "",
    ]
    description_paragraphs = build_symbol_description_paragraphs(
        child_symbol.leading_comment,
        child_symbol.inline_comment,
        child_symbol.semantic_description,
    )

    if not description_paragraphs:

        lines.extend(["No curated description is currently available for this callable member.", ""])
        return lines

    for paragraph_text in description_paragraphs:

        lines.extend([paragraph_text, ""])

    return lines


# Build Symbol Description Paragraphs
def build_symbol_description_paragraphs(
    leading_comment: str,
    inline_comment: str,
    semantic_description: SemanticDescription | None,
) -> list[str]:

    """ Build Symbol Description Paragraphs """

    description_paragraphs: list[str] = []
    normalized_leading_comment = sanitize_rst_paragraph_text(leading_comment)
    normalized_inline_comment = sanitize_rst_paragraph_text(inline_comment)

    if normalized_leading_comment:

        description_paragraphs.append(normalized_leading_comment)

    if semantic_description is not None and semantic_description.purpose_summary:

        purpose_summary = sanitize_rst_paragraph_text(semantic_description.purpose_summary)
        if purpose_summary and purpose_summary not in description_paragraphs:

            description_paragraphs.append(purpose_summary)

    if semantic_description is not None and semantic_description.behavior_summary:

        behavior_summary = sanitize_rst_paragraph_text(semantic_description.behavior_summary)
        if behavior_summary and behavior_summary not in description_paragraphs:

            description_paragraphs.append(behavior_summary)

    if normalized_inline_comment and normalized_inline_comment not in description_paragraphs:

        description_paragraphs.append(normalized_inline_comment)

    return description_paragraphs


# Render Symbol Notes Block
def render_symbol_notes_block(normalized_symbol: NormalizedTopLevelSymbol) -> list[str]:

    """ Render Symbol Notes Block """

    return render_notes_block(
        semantic_description=normalized_symbol.semantic_description,
        manual_override_text=normalized_symbol.manual_override_text,
    )


# Render Child Symbol Notes Block
def render_child_symbol_notes_block(child_symbol: NormalizedChildSymbol) -> list[str]:

    """ Render Child Symbol Notes Block """

    return render_notes_block(
        semantic_description=child_symbol.semantic_description,
        manual_override_text=child_symbol.manual_override_text,
    )


# Render Notes Block
def render_notes_block(
    semantic_description: SemanticDescription | None,
    manual_override_text: str,
) -> list[str]:

    """ Render Notes Block """

    lines: list[str] = []
    note_entries: list[str] = []

    if semantic_description is not None and semantic_description.clarification_needed and semantic_description.clarification_reason:

        note_entries.append(sanitize_rst_paragraph_text(semantic_description.clarification_reason))

    if note_entries:

        lines.extend(["Note", SUBSECTION_UNDERLINE * len("Note"), ""])
        for note_entry in note_entries:

            lines.extend([".. note::", "", f"   {note_entry}", ""])

    if manual_override_text:

        lines.extend(render_manual_override_block(manual_override_text))

    return lines


# Render Symbol Overview Block
def render_symbol_overview_block(
    project_name: str,
    file_page_name: str,
    symbol_kind: str,
    folder_path: str,
    source_relative_path: str,
    source_object_type: str,
    normalization_status: str,
) -> list[str]:

    """ Render Symbol Overview Block """

    return [
        "Overview",
        SUBSECTION_UNDERLINE * len("Overview"),
        "",
        f"Project: ``{project_name}``",
        "",
        f"Element Kind: ``{symbol_kind}``",
        "",
        f"Folder Path: ``{folder_path or 'root'}``",
        "",
        f"Source File: :doc:`../files/{file_page_name}`",
        "",
        f"Source Relative Path: ``{source_relative_path}``",
        "",
        f"Source Object Type: ``{source_object_type}``",
        "",
        f"Normalization Status: ``{normalization_status}``",
        "",
    ]


# Render Child Symbol Overview Block
def render_child_symbol_overview_block(
    project_name: str,
    parent_page_name: str,
    parent_symbol: NormalizedTopLevelSymbol,
    child_symbol: NormalizedChildSymbol,
    file_page_name: str,
) -> list[str]:

    """ Render Child Symbol Overview Block """

    return [
        "Overview",
        SUBSECTION_UNDERLINE * len("Overview"),
        "",
        f"Project: ``{project_name}``",
        "",
        f"Parent Element: :doc:`../symbols/{parent_page_name}`",
        "",
        f"Parent Kind: ``{parent_symbol.symbol_kind}``",
        "",
        f"Child Kind: ``{child_symbol.child_kind}``",
        "",
        f"Source File: :doc:`../files/{file_page_name}`",
        "",
        f"Source Relative Path: ``{parent_symbol.source_relative_path}``",
        "",
        f"Folder Path: ``{child_symbol.folder_path or 'root'}``",
        "",
        f"Implementation Present: ``{child_symbol.implementation_present}``",
        "",
    ]


# Render Member Sections
def render_member_sections(symbol_kind: str, normalized_members: list) -> list[str]:

    """ Render Member Sections """

    lines: list[str] = []
    for member_group, grouped_members in group_members_by_section(normalized_members):

        section_title = resolve_member_section_title(symbol_kind, member_group, grouped_members)
        lines.extend([section_title, SUBSECTION_UNDERLINE * len(section_title), ""])

        for normalized_member in grouped_members:

            lines.extend(render_normalized_member(normalized_member))

        lines.append("")

    return lines


# Group Members By Section
def group_members_by_section(normalized_members: list) -> list[tuple[str, list]]:

    """ Group Members By Section """

    grouped_members: dict[str, list] = {}

    for normalized_member in normalized_members:

        grouped_members.setdefault(normalized_member.member_group, []).append(normalized_member)

    return sorted(grouped_members.items(), key=lambda grouped_entry: resolve_member_group_sort_key(grouped_entry[0]))


# Render Normalized Member
def render_normalized_member(normalized_member) -> list[str]:

    """ Render Normalized Member """

    normalized_member_name = sanitize_inline_text(normalized_member.member_name)
    normalized_member_type = sanitize_inline_text(normalized_member.member_type)
    type_fragment = f" ({normalized_member_type})" if normalized_member_type else ""
    member_label = format_member_label(normalized_member_name)
    lines = [f"- {member_label}{type_fragment}"]

    description_parts: list[str] = []
    if normalized_member.leading_comment:

        description_parts.append(sanitize_rst_paragraph_text(normalized_member.leading_comment))

    if normalized_member.inline_comment:

        inline_comment = sanitize_rst_paragraph_text(normalized_member.inline_comment)
        if inline_comment not in description_parts:

            description_parts.append(inline_comment)

    if description_parts:

        lines.append(f"  Description: {' '.join(description_parts)}")

    if normalized_member.initial_value:

        lines.append(f"  Initial Value: ``{sanitize_inline_text(normalized_member.initial_value)}``")

    if normalized_member.member_kind and normalized_member.member_kind not in {"variable", "field", "enum-value"}:

        lines.append(f"  Kind: ``{normalized_member.member_kind}``")

    return lines


# Render Comment Block
def render_comment_block(leading_comment: str, inline_comment: str) -> list[str]:

    """ Render Comment Block """

    lines = [
        "Comments",
        SUBSECTION_UNDERLINE * len("Comments"),
        "",
    ]

    if leading_comment:

        lines.append(f"Comment: ``{sanitize_inline_text(leading_comment)}``")
        lines.append("")

    if inline_comment:

        lines.append(f"Inline Comment: ``{sanitize_inline_text(inline_comment)}``")
        lines.append("")

    return lines


# Render Semantic Description
def render_semantic_description(semantic_description: SemanticDescription) -> list[str]:

    """ Render Semantic Description """

    lines = [
        "Semantic Summary",
        SUBSECTION_UNDERLINE * len("Semantic Summary"),
        "",
        f"Status: ``{semantic_description.description_status}``",
        "",
    ]

    if semantic_description.purpose_summary:

        lines.append(f"Purpose: {sanitize_rst_paragraph_text(semantic_description.purpose_summary)}")
        lines.append("")

    if semantic_description.behavior_summary:

        lines.append(f"Behavior: {sanitize_rst_paragraph_text(semantic_description.behavior_summary)}")
        lines.append("")

    if semantic_description.input_contract_items:

        lines.extend(["Inputs", "^" * len("Inputs"), ""])
        for contract_item in semantic_description.input_contract_items:

            lines.append(f"- {sanitize_rst_paragraph_text(contract_item)}")
        lines.append("")

    if semantic_description.output_contract_items:

        lines.extend(["Outputs", "^" * len("Outputs"), ""])
        for contract_item in semantic_description.output_contract_items:

            lines.append(f"- {sanitize_rst_paragraph_text(contract_item)}")
        lines.append("")

    if semantic_description.side_effect_items:

        lines.extend(["Side Effects", "^" * len("Side Effects"), ""])
        for side_effect_item in semantic_description.side_effect_items:

            lines.append(f"- {sanitize_rst_paragraph_text(side_effect_item)}")
        lines.append("")

    if semantic_description.constraint_items:

        lines.extend(["Constraints", "^" * len("Constraints"), ""])
        for constraint_item in semantic_description.constraint_items:

            lines.append(f"- {sanitize_rst_paragraph_text(constraint_item)}")
        lines.append("")

    if semantic_description.clarification_needed and semantic_description.clarification_reason:

        lines.append(f"Clarification Needed: {sanitize_rst_paragraph_text(semantic_description.clarification_reason)}")
        lines.append("")

    if semantic_description.evidence_items:

        lines.append("Evidence")
        lines.append("^" * len("Evidence"))
        lines.append("")

        for evidence_item in semantic_description.evidence_items:

            lines.append(f"- ``{sanitize_inline_text(evidence_item)}``")

        lines.append("")

    return lines


# Render Child Symbol
def render_child_symbol_summary(
    parent_symbol: NormalizedTopLevelSymbol,
    child_symbol: NormalizedChildSymbol,
) -> list[str]:

    """ Render Child Symbol Summary """

    child_page_name = build_child_symbol_page_name(parent_symbol, child_symbol)

    signature_text = build_symbol_signature_text(child_symbol, parent_symbol)
    lines = [
        f"- :doc:`{signature_text} <../symbols/{child_page_name}>`",
        f"  Folder Path: ``{child_symbol.folder_path or 'root'}``",
        f"  Implementation Present: ``{child_symbol.implementation_present}``",
    ]

    summary_text = resolve_child_symbol_summary_text(child_symbol)
    if summary_text:

        lines.append(f"  Summary: {summary_text}")

    if child_symbol.members:

        lines.append(f"  Variables: ``{len(child_symbol.members)}``")

    lines.append("")

    return lines


# Group Child Symbols By Kind
def group_child_symbols_by_kind(child_symbols: list[NormalizedChildSymbol]) -> dict[str, list[NormalizedChildSymbol]]:

    """ Group Child Symbols By Kind """

    grouped_child_symbols: dict[str, list[NormalizedChildSymbol]] = {}

    for child_symbol in child_symbols:

        grouped_child_symbols.setdefault(child_symbol.child_kind, []).append(child_symbol)

    return grouped_child_symbols


# Render Declaration Section
def render_declaration_section(declaration_section: STDeclarationSection) -> list[str]:

    """ Render Declaration Section """

    lines = [
        resolve_declaration_section_title(declaration_section),
        "^" * len(resolve_declaration_section_title(declaration_section)),
        "",
    ]

    if not declaration_section.entries:

        lines.extend(["No entries parsed in this section.", ""])
        return lines

    for declaration_entry in declaration_section.entries:

        lines.extend(render_declaration_entry(declaration_entry))

    lines.append("")
    return lines


# Render Declaration Entry
def render_declaration_entry(declaration_entry: STDeclarationEntry) -> list[str]:

    """ Render Declaration Entry """

    normalized_entry_name = sanitize_inline_text(declaration_entry.entry_name)
    normalized_entry_type = sanitize_inline_text(declaration_entry.entry_type)
    type_fragment = f" ({normalized_entry_type})" if normalized_entry_type else ""
    entry_label = format_member_label(normalized_entry_name)
    entry_lines = [f"- {entry_label}{type_fragment}"]

    if declaration_entry.address_spec:

        entry_lines.append(f"  Address: ``{declaration_entry.address_spec}``")

    if declaration_entry.initial_value:

        entry_lines.append(f"  Initial Value: ``{declaration_entry.initial_value}``")

    if declaration_entry.leading_comment:

        entry_lines.append(f"  Comment: ``{sanitize_inline_text(declaration_entry.leading_comment)}``")

    if declaration_entry.inline_comment:

        entry_lines.append(f"  Inline Comment: ``{sanitize_inline_text(declaration_entry.inline_comment)}``")

    if declaration_entry.entry_status != "parsed":

        entry_lines.append(f"  Status: ``{declaration_entry.entry_status}``")

    if declaration_entry.raw_text and declaration_entry.entry_status != "parsed":

        entry_lines.append(f"  Raw: ``{sanitize_inline_text(declaration_entry.raw_text)}``")

    return entry_lines


# Resolve Member Group Sort Key
def resolve_member_group_sort_key(member_group: str) -> tuple[int, str]:

    """ Resolve Member Group Sort Key """

    preferred_order = {
        "VAR_INPUT": 0,
        "VAR_IN_OUT": 1,
        "VAR_OUTPUT": 2,
        "VAR": 3,
        "STRUCT": 4,
        "ENUM": 5,
        "VAR_GLOBAL": 6,
        "VAR_GLOBAL CONSTANT": 7,
    }

    return (preferred_order.get(member_group, 99), member_group)


# Resolve Member Section Title
def resolve_member_section_title(symbol_kind: str, member_group: str, grouped_members: list) -> str:

    """ Resolve Member Section Title """

    normalized_group = member_group.upper()

    if "CONSTANT" in normalized_group:

        return "Constants"

    if symbol_kind in {"STRUCT"} or normalized_group == "STRUCT":

        return "Fields"

    if symbol_kind in {"ENUMERATE"} or normalized_group == "ENUM":

        return "Values"

    if symbol_kind == "VAR_GLOBAL":

        return "Global Variables"

    if normalized_group == "VAR_INPUT":

        return "Parameters"

    if normalized_group == "VAR_IN_OUT":

        return "In/Out Parameters"

    if normalized_group == "VAR_OUTPUT":

        if symbol_kind in CALLABLE_SYMBOL_KINDS and not any(resolve_member_name(member) == "RETURN" for member in grouped_members):

            return "Output Variables"

        return "Returns"

    if normalized_group == "VAR":

        if symbol_kind in CLASS_LIKE_SYMBOL_KINDS:

            return "State Variables"

        return "Local Variables"

    return humanize_st_section_name(member_group)


# Resolve Member Name
def resolve_member_name(member_record) -> str:

    """ Resolve Member Name """

    if hasattr(member_record, "member_name"):

        return str(member_record.member_name)

    if hasattr(member_record, "entry_name"):

        return str(member_record.entry_name)

    return ""


# Resolve Declaration Section Title
def resolve_declaration_section_title(declaration_section: STDeclarationSection) -> str:

    """ Resolve Declaration Section Title """

    pseudo_symbol_kind = "FUNCTION"
    if declaration_section.section_kind == "struct":

        pseudo_symbol_kind = "STRUCT"

    elif declaration_section.section_kind == "enum":

        pseudo_symbol_kind = "ENUMERATE"

    elif declaration_section.section_name.upper().startswith("VAR_GLOBAL"):

        pseudo_symbol_kind = "VAR_GLOBAL"

    return resolve_member_section_title(pseudo_symbol_kind, declaration_section.section_name, declaration_section.entries)


# Humanize St Section Name
def humanize_st_section_name(section_name: str) -> str:

    """ Humanize St Section Name """

    normalized_name = sanitize_inline_text(section_name.replace("_", " "))
    return normalized_name.title() if normalized_name else "Members"


# Build Symbol Signature Text
def build_symbol_signature_text(
    symbol_record: NormalizedTopLevelSymbol | NormalizedChildSymbol,
    parent_symbol: NormalizedTopLevelSymbol | None = None,
) -> str:

    """ Build Symbol Signature Text """

    if isinstance(symbol_record, NormalizedTopLevelSymbol):

        symbol_name = symbol_record.symbol_name
        symbol_kind = symbol_record.symbol_kind
        return_type = symbol_record.return_type
        normalized_members = symbol_record.members
        qualified_name = symbol_name

    else:

        symbol_name = symbol_record.child_name
        symbol_kind = symbol_record.child_kind
        return_type = symbol_record.return_type
        normalized_members = symbol_record.members
        qualified_name = f"{parent_symbol.symbol_name}.{symbol_name}" if parent_symbol is not None else symbol_name

    if symbol_kind in TWINCAT_DECLARATION_SIGNATURE_LABELS:

        declaration_label = TWINCAT_DECLARATION_SIGNATURE_LABELS[symbol_kind]

        if symbol_kind == "FUNCTION":

            parameter_signature = build_parameter_signature(normalized_members)
            return_fragment = f" -> {return_type}" if return_type else ""
            return f"{declaration_label} {qualified_name}({parameter_signature}){return_fragment}"

        return f"{declaration_label} {qualified_name}"

    if symbol_kind == "ACTION":

        return f"{qualified_name}()"

    parameter_signature = build_parameter_signature(normalized_members)
    return_fragment = f" -> {return_type}" if return_type else ""
    return f"{qualified_name}({parameter_signature}){return_fragment}"


# Build Parameter Signature
def build_parameter_signature(normalized_members: list) -> str:

    """ Build Parameter Signature """

    parameter_entries: list[str] = []

    for normalized_member in normalized_members:

        if normalized_member.member_group not in {"VAR_INPUT", "VAR_IN_OUT"}:

            continue

        if normalized_member.member_type:

            parameter_entries.append(f"{normalized_member.member_name}: {normalized_member.member_type}")

        else:

            parameter_entries.append(normalized_member.member_name)

    return ", ".join(parameter_entries)


# Build Method Record Signature Text
def build_method_record_signature_text(method_record: TwinCATPouMethodRecord) -> str:

    """ Build Method Record Signature Text """

    parameter_entries: list[str] = []
    return_type = ""

    if method_record.parsed_declaration is not None:

        return_type = method_record.parsed_declaration.return_type

        for declaration_section in method_record.parsed_declaration.sections:

            if declaration_section.section_name not in {"VAR_INPUT", "VAR_IN_OUT"}:

                continue

            for declaration_entry in declaration_section.entries:

                if declaration_entry.entry_type:

                    parameter_entries.append(f"{declaration_entry.entry_name}: {declaration_entry.entry_type}")

                else:

                    parameter_entries.append(declaration_entry.entry_name)

    return_fragment = f" -> {return_type}" if return_type else ""
    return f"{method_record.method_name}({', '.join(parameter_entries)}){return_fragment}"


# Resolve Child Symbol Summary Text
def resolve_child_symbol_summary_text(child_symbol: NormalizedChildSymbol) -> str:

    """ Resolve Child Symbol Summary Text """

    if child_symbol.semantic_description is not None and child_symbol.semantic_description.purpose_summary:

        return sanitize_rst_paragraph_text(child_symbol.semantic_description.purpose_summary)

    if child_symbol.leading_comment:

        return sanitize_rst_paragraph_text(child_symbol.leading_comment)

    if child_symbol.inline_comment:

        return sanitize_rst_paragraph_text(child_symbol.inline_comment)

    return ""


# Sanitize Inline Text
def sanitize_inline_text(text: str) -> str:

    """ Sanitize Inline Text """

    normalized_text = text.replace("\r", "\n")
    normalized_text = normalized_text.replace("\n", " ")
    return " ".join(normalized_text.split())


# Format Member Label
def format_member_label(text: str) -> str:

    """ Format Member Label """

    if is_identifier_like_text(text):

        return f"``{text}``"

    return sanitize_rst_paragraph_text(text)


# Is Identifier Like Text
def is_identifier_like_text(text: str) -> bool:

    """ Is Identifier Like Text """

    if not text or len(text) > 96 or "``" in text:

        return False

    return bool(re.fullmatch(r"[A-Za-z0-9_.$#/:\-\[\]]+", text))


# Sanitize Rst Paragraph Text
def sanitize_rst_paragraph_text(text: str) -> str:

    """ Sanitize Rst Paragraph Text """

    normalized_text = text.replace("\r\n", "\n").replace("\r", "\n")
    normalized_lines: list[str] = []

    for raw_line in normalized_text.split("\n"):

        normalized_line = normalize_rst_text_line(raw_line)
        if normalized_line:

            normalized_lines.append(normalized_line)

    normalized_text = " ".join(normalized_lines)
    normalized_text = re.sub(r"\s+", " ", normalized_text).strip()
    if not normalized_text:

        return ""

    escaped_parts: list[str] = []
    for text_part in re.split(r"(``[^`]+``)", normalized_text):

        if not text_part:

            continue

        if text_part.startswith("``") and text_part.endswith("``"):

            literal_text = sanitize_inline_text(text_part[2:-2])
            if is_identifier_like_text(literal_text):

                escaped_parts.append(f"``{literal_text}``")
                continue

            text_part = literal_text

        escaped_text_part = text_part.replace("\\", r"\\")
        for special_character in ["*", "_", "|"]:

            escaped_text_part = escaped_text_part.replace(special_character, rf"\{special_character}")

        escaped_parts.append(escaped_text_part)

    return "".join(escaped_parts)


# Normalize Rst Text Line
def normalize_rst_text_line(raw_line: str) -> str:

    """ Normalize Rst Text Line """

    normalized_line = raw_line.replace("(*", " ").replace("*)", " ")
    normalized_line = " ".join(normalized_line.split())
    if not normalized_line:

        return ""

    if re.fullmatch(r"[=\-~_*#/\\|:.]{3,}", normalized_line):

        return ""

    surrounded_heading_match = re.fullmatch(r"[=\-~_*#/\\|:. ]{3,}(.*?)[=\-~_*#/\\|:. ]{3,}", normalized_line)
    if surrounded_heading_match:

        normalized_line = " ".join(surrounded_heading_match.group(1).split())

    return normalized_line.strip()


# Build Symbol Page Name
def build_symbol_page_name(normalized_symbol: NormalizedTopLevelSymbol) -> str:

    """ Build Symbol Page Name """

    identity_text = (
        f"top_level::{normalized_symbol.symbol_kind}::"
        f"{normalized_symbol.symbol_name}::"
        f"{normalized_symbol.source_relative_path}"
    )
    readable_stem = f"{normalized_symbol.symbol_name}_{normalized_symbol.symbol_kind}"
    return build_bounded_page_name(readable_stem, identity_text)


# Build Child Symbol Page Name
def build_child_symbol_page_name(
    parent_symbol: NormalizedTopLevelSymbol,
    child_symbol: NormalizedChildSymbol,
) -> str:

    """ Build Child Symbol Page Name """

    identity_text = (
        f"child::{parent_symbol.symbol_kind}::{parent_symbol.symbol_name}::"
        f"{parent_symbol.source_relative_path}::"
        f"{child_symbol.child_kind}::{child_symbol.child_name}"
    )
    readable_stem = (
        f"{parent_symbol.symbol_name}_"
        f"{child_symbol.child_kind}_"
        f"{child_symbol.child_name}"
    )
    return build_bounded_page_name(readable_stem, identity_text)


# Build Extra Artifact Page Name
def build_extra_artifact_page_name(extra_artifact_record: ProjectExtraArtifactRecord) -> str:

    """ Build Extra Artifact Page Name """

    identity_text = (
        f"extra-artifact::{extra_artifact_record.artifact_language}::"
        f"{extra_artifact_record.artifact_kind}::{extra_artifact_record.relative_path}"
    )
    readable_stem = extra_artifact_record.artifact_name or Path(extra_artifact_record.relative_path).stem
    return build_bounded_page_name(readable_stem, identity_text)


# Build Extra Artifact Language Page Name
def build_extra_artifact_language_page_name(artifact_language: str) -> str:

    """ Build Extra Artifact Language Page Name """

    return f"extra_{build_page_name(artifact_language)}"


# Build Page Name
def build_page_name(relative_path: str) -> str:

    """ Build Page Name """

    normalized_name = re.sub(r"[^A-Za-z0-9]+", "_", relative_path).strip("_")
    return normalized_name.lower()


# Build Bounded Page Name
def build_bounded_page_name(readable_stem: str, identity_text: str) -> str:

    """ Build Bounded Page Name """

    # Normalize Readable Stem
    normalized_stem = re.sub(r"[^A-Za-z0-9]+", "_", readable_stem).strip("_").lower()
    normalized_stem = normalized_stem[:MAX_SYMBOL_PAGE_STEM_LENGTH].rstrip("_")

    if not normalized_stem:

        normalized_stem = "page"

    # Build Stable Suffix
    identity_digest = hashlib.sha1(identity_text.encode("utf-8")).hexdigest()[:12]
    return f"{normalized_stem}_{identity_digest}"
