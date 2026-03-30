""" CLI """

from argparse import ArgumentParser, Namespace
from pathlib import Path
import shutil
import sys

from twincat_docs_generator import PACKAGE_VERSION
from twincat_docs_generator.config import load_generate_command_config
from twincat_docs_generator.model import (
    SUPPORTED_EXTRA_ARTIFACT_DECISIONS,
    SUPPORTED_SITE_MODES,
    SUPPORTED_SITE_SECTION_KEYS,
    resolve_absolute_path,
)
from twincat_docs_generator.rst_renderer import count_by_status
from twincat_docs_generator.rst_renderer import render_project
from twincat_docs_generator.sphinx_builder import (
    build_sphinx_html,
    prepare_publish_target,
    write_project_self_documentation,
    write_sphinx_project,
)
from twincat_docs_generator.twincat_project import (
    build_project_model,
    clone_git_repository,
    detect_project_root,
    discover_local_project_candidates,
)
from twincat_docs_generator.workspace_state import (
    build_workspace_state,
    find_review_item,
    find_workspace_target,
    load_workspace_state,
    apply_workspace_review_state_to_project_model,
    save_workspace_state,
    summarize_extra_artifact_decisions,
    summarize_manual_override_merge_statuses,
    summarize_review_items,
    SUPPORTED_GENERATION_MODES,
    SUPPORTED_REVIEW_STATUSES,
    update_manual_override,
    update_review_item,
    write_workspace_state,
)

DEFAULT_PUBLISH_TARGET = "local"
SUPPORTED_PUBLISH_TARGETS = ("local", "github-pages", "generic-static", "gitlab-pages")
SUPPORTED_VERBOSITY_LEVELS = ("normal", "verbose")
CLI_SUBCOMMANDS = (
    "generate",
    "project-discover",
    "project-acquire",
    "review-list",
    "review-show",
    "review-update",
    "override-update",
    "project-docs",
)
PROJECT_ROOT = Path(__file__).resolve().parents[2]


# Build Argument Parser
def build_argument_parser() -> ArgumentParser:

    """ Build Argument Parser """

    argument_parser = ArgumentParser(description="Generate and review TwinCAT project documentation.")
    argument_parser.add_argument("--verbosity", choices=SUPPORTED_VERBOSITY_LEVELS, default="normal", help="Console output verbosity.")
    subparsers = argument_parser.add_subparsers(dest="command")

    # Generate Command
    generate_parser = subparsers.add_parser("generate", help="Generate TwinCAT project documentation.")
    generate_parser.add_argument("project_path", type=Path, nargs="?", help="TwinCAT project root or a path inside the project. Required unless provided by config.")
    generate_parser.add_argument("--config", type=Path, help="Optional TOML config file for the generate command.")
    generate_parser.add_argument("--output-root", type=Path, help="Output folder for generated documentation artifacts. Required unless provided by config.")
    generate_parser.add_argument("--publish-target", choices=SUPPORTED_PUBLISH_TARGETS, default=DEFAULT_PUBLISH_TARGET, help="Publishing target prepared by the generator.")
    generate_parser.add_argument("--site-mode", choices=SUPPORTED_SITE_MODES, default="debug", help="Generated documentation visibility mode.")
    generate_parser.add_argument("--release-hidden-sections", nargs="*", choices=SUPPORTED_SITE_SECTION_KEYS, help="Section keys hidden from visible navigation when --site-mode release is used.")
    generate_parser.add_argument("--skip-sphinx-build", action="store_true", help="Generate documentation sources without running the local Sphinx HTML build.")
    generate_parser.add_argument("--clean-output", action="store_true", help="Run in clean mode and delete the output directory before generation.")

    # Project Discover Command
    project_discover_parser = subparsers.add_parser("project-discover", help="Discover likely local TwinCAT project roots under a search directory.")
    project_discover_parser.add_argument("search_root", type=Path, nargs="?", default=Path("."), help="Directory to inspect for likely local TwinCAT projects.")

    # Project Acquire Command
    project_acquire_parser = subparsers.add_parser("project-acquire", help="Clone a remote Git project and run the standard documentation generation flow.")
    project_acquire_parser.add_argument("repository_url", help="Git repository URL or cloneable local repository path.")
    project_acquire_parser.add_argument("--clone-root", type=Path, required=True, help="Local directory under which the repository should be cloned.")
    project_acquire_parser.add_argument("--directory-name", help="Optional target directory name for the cloned repository.")
    project_acquire_parser.add_argument("--branch", default="", help="Optional Git branch name to clone.")
    project_acquire_parser.add_argument("--output-root", type=Path, required=True, help="Output folder for generated documentation artifacts.")
    project_acquire_parser.add_argument("--publish-target", choices=SUPPORTED_PUBLISH_TARGETS, default=DEFAULT_PUBLISH_TARGET, help="Publishing target prepared by the generator.")
    project_acquire_parser.add_argument("--site-mode", choices=SUPPORTED_SITE_MODES, default="debug", help="Generated documentation visibility mode.")
    project_acquire_parser.add_argument("--release-hidden-sections", nargs="*", choices=SUPPORTED_SITE_SECTION_KEYS, help="Section keys hidden from visible navigation when --site-mode release is used.")
    project_acquire_parser.add_argument("--skip-sphinx-build", action="store_true", help="Generate documentation sources without running the local Sphinx HTML build.")
    project_acquire_parser.add_argument("--clean-output", action="store_true", help="Run in clean mode and delete the output directory before generation.")

    # Review List Command
    review_list_parser = subparsers.add_parser("review-list", help="List persisted review items from a workspace.")
    review_list_parser.add_argument("--output-root", type=Path, required=True, help="Output folder that contains the generated workspace.")
    review_list_parser.add_argument("--status", choices=SUPPORTED_REVIEW_STATUSES, help="Filter review items by status.")
    review_list_parser.add_argument("--severity", choices=("warning", "error"), help="Filter review items by severity.")
    review_list_parser.add_argument("--kind", help="Filter review items by review kind.")
    review_list_parser.add_argument("--search", help="Filter review items by matching text.")

    # Review Show Command
    review_show_parser = subparsers.add_parser("review-show", help="Show one persisted review item in detail.")
    review_show_parser.add_argument("--output-root", type=Path, required=True, help="Output folder that contains the generated workspace.")
    review_show_parser.add_argument("--review-key", required=True, help="Stable review item key to display.")

    # Review Update Command
    review_update_parser = subparsers.add_parser("review-update", help="Update a persisted review item in a workspace.")
    review_update_parser.add_argument("--output-root", type=Path, required=True, help="Output folder that contains the generated workspace.")
    review_update_parser.add_argument("--review-key", required=True, help="Stable review item key to update.")
    review_update_parser.add_argument("--status", choices=SUPPORTED_REVIEW_STATUSES, required=True, help="New review item status.")
    review_update_parser.add_argument("--resolution-notes", help="Optional resolution notes to store with the review item.")
    review_update_parser.add_argument("--clear-resolution-notes", action="store_true", help="Clear any previously stored resolution notes.")
    review_update_parser.add_argument(
        "--extra-artifact-decision",
        choices=SUPPORTED_EXTRA_ARTIFACT_DECISIONS,
        help="Explicit documentation decision for extra-language artifact review items.",
    )

    # Override Update Command
    override_update_parser = subparsers.add_parser("override-update", help="Create, update, or clear a manual documentation override.")
    override_update_parser.add_argument("--output-root", type=Path, required=True, help="Output folder that contains the generated workspace.")
    override_update_parser.add_argument("--target-key", required=True, help="Tracked target key that should receive the manual override.")
    override_update_parser.add_argument("--section-name", help="Optional curated section name for structured override updates.")
    override_update_parser.add_argument("--override-text", help="Plain-text manual override block to persist for the target.")
    override_update_parser.add_argument("--clear", action="store_true", help="Remove the persisted override for the target.")

    # Project Docs Command
    project_docs_parser = subparsers.add_parser("project-docs", help="Build Sphinx documentation for this generator project.")
    project_docs_parser.add_argument("--output-root", type=Path, required=True, help="Output folder for the generated project documentation.")
    project_docs_parser.add_argument("--skip-sphinx-build", action="store_true", help="Generate project documentation sources without running the local Sphinx HTML build.")
    project_docs_parser.add_argument("--clean-output", action="store_true", help="Delete the output directory before generating the project documentation bundle.")

    argument_parser.add_argument("--version", action="version", version=f"%(prog)s {PACKAGE_VERSION}")
    return argument_parser


# Main
def main() -> None:

    """ Main """

    argument_parser = build_argument_parser()
    argument_namespace = parse_cli_namespace(argument_parser)
    dispatch_command(argument_namespace)


# Parse Cli Namespace
def parse_cli_namespace(argument_parser: ArgumentParser) -> Namespace:

    """ Parse Cli Namespace """

    raw_arguments = sys.argv[1:]
    raw_arguments = normalize_generate_arguments(raw_arguments)
    raw_arguments = apply_generate_config_values(raw_arguments)

    return argument_parser.parse_args(raw_arguments)


# Normalize Generate Arguments
def normalize_generate_arguments(raw_arguments: list[str]) -> list[str]:

    """ Normalize Generate Arguments """

    if raw_arguments and raw_arguments[0] not in CLI_SUBCOMMANDS and not raw_arguments[0].startswith("-"):

        return ["generate", *raw_arguments]

    return raw_arguments


# Dispatch Command
def dispatch_command(argument_namespace: Namespace) -> None:

    """ Dispatch Command """

    if argument_namespace.command in (None, "generate"):

        run_generation(argument_namespace)
        return

    if argument_namespace.command == "review-list":

        run_review_list(argument_namespace)
        return

    if argument_namespace.command == "project-discover":

        run_project_discover(argument_namespace)
        return

    if argument_namespace.command == "project-acquire":

        run_project_acquire(argument_namespace)
        return

    if argument_namespace.command == "review-show":

        run_review_show(argument_namespace)
        return

    if argument_namespace.command == "review-update":

        run_review_update(argument_namespace)
        return

    if argument_namespace.command == "override-update":

        run_override_update(argument_namespace)
        return

    if argument_namespace.command == "project-docs":

        run_project_docs(argument_namespace)
        return

    raise ValueError(f"Unsupported CLI command: {argument_namespace.command}")


# Run Generation
def run_generation(argument_namespace: Namespace) -> None:

    """ Run Generation """

    validate_generate_arguments(argument_namespace)
    execute_generation(
        project_path=argument_namespace.project_path,
        output_root=argument_namespace.output_root,
        publish_target=argument_namespace.publish_target,
        site_mode=argument_namespace.site_mode,
        release_hidden_section_keys=argument_namespace.release_hidden_sections,
        skip_sphinx_build=argument_namespace.skip_sphinx_build,
        clean_output=argument_namespace.clean_output,
        verbosity=argument_namespace.verbosity,
        config_path=argument_namespace.config,
    )


# Execute Generation
def execute_generation(
    project_path: Path,
    output_root: Path,
    publish_target: str,
    site_mode: str,
    release_hidden_section_keys: list[str] | None,
    skip_sphinx_build: bool,
    clean_output: bool,
    verbosity: str,
    config_path: Path | None = None,
) -> None:

    """ Execute Generation """

    # Resolve Paths
    project_root = detect_project_root(project_path)
    output_root = output_root.resolve()
    normalized_output_root = resolve_absolute_path(output_root)
    generation_mode = resolve_generation_mode(clean_output)

    # Clean Output
    if clean_output and output_root.exists():

        shutil.rmtree(output_root)

    # Create Output Root
    output_root.mkdir(parents=True, exist_ok=True)
    previous_workspace_state = None
    resume_enabled = generation_mode == "incremental"
    incremental_state_loaded = False

    # Load Existing Workspace State
    if resume_enabled:

        previous_workspace_state = load_workspace_state(output_root)
        incremental_state_loaded = previous_workspace_state is not None

    # Build Model
    project_model = build_project_model(
        project_root,
        output_root,
        publish_target,
        site_mode,
        release_hidden_section_keys=release_hidden_section_keys,
    )
    project_model = apply_workspace_review_state_to_project_model(project_model, previous_workspace_state)

    workspace_state = build_workspace_state(
        project_model=project_model,
        generation_mode=generation_mode,
        resume_enabled=resume_enabled,
        previous_workspace_state=previous_workspace_state,
    )
    review_summary = summarize_review_items(workspace_state)
    extra_artifact_decision_summary = summarize_extra_artifact_decisions(workspace_state)
    manual_override_summary = summarize_manual_override_merge_statuses(workspace_state)

    # Render Project
    render_project(project_model, output_root, workspace_state)

    # Write Sphinx Project
    write_sphinx_project(output_root, project_model.project_name)

    # Build Sphinx Html
    if not skip_sphinx_build:

        build_sphinx_html(output_root)

    # Prepare Publish Target
    publish_root = prepare_publish_target(output_root, publish_target)

    # Persist Workspace State
    workspace_state_path = write_workspace_state(output_root, workspace_state)

    # Print Summary
    print(f"Project Root      : {project_model.project_root}")
    print(f"Output Root       : {normalized_output_root}")
    print(f"Generation Mode   : {generation_mode}")
    print(f"Extraction Mode   : {project_model.extraction_mode}")
    print(f"Publish Target    : {publish_target}")
    print(f"Site Mode        : {site_mode}")
    print(f"Release Hidden    : {', '.join(project_model.release_hidden_section_keys) if project_model.release_hidden_section_keys else '<none>'}")
    print(f"Extracted Files   : {count_by_status(project_model.file_records, 'extracted')}")
    print(f"Unsupported Files : {len(project_model.unsupported_file_records)}")
    print(f"Project Artifacts : {len(project_model.project_artifact_records)}")
    print(f"Libraries         : {len(project_model.library_dependency_records)}")
    print(f"Extra Artifacts   : {len(project_model.extra_artifact_records)}")
    print(
        "Extra Decisions   : "
        f"pending={extra_artifact_decision_summary['pending']}, "
        f"summary={extra_artifact_decision_summary['general-summary-only']}, "
        f"detailed={extra_artifact_decision_summary['detailed-documentation-approved']}"
    )
    print(f"Diagnostics       : {len(project_model.diagnostics)}")
    print(f"Review Items Open : {review_summary['open']}")
    print(f"Open Errors       : {review_summary['open_errors']}")
    print(
        "Manual Overrides  : "
        f"preserved={manual_override_summary['preserved']}, "
        f"review-needed={manual_override_summary['review-needed']}, "
        f"blocked={manual_override_summary['blocked']}, "
        f"incompatible={manual_override_summary['incompatible']}"
    )
    print(f"Publish Policy    : allowed with open review items")
    print(f"Sphinx Build Skip : {skip_sphinx_build}")
    print(f"Publish Root      : {publish_root}")
    print(f"Resume Enabled    : {resume_enabled}")
    print(f"Workspace Reused  : {incremental_state_loaded}")
    print(f"Workspace State   : {workspace_state_path}")
    print_verbose_generation_details(
        verbosity=verbosity,
        config_path=config_path,
        project_model=project_model,
        previous_workspace_state=previous_workspace_state,
    )


# Run Project Discover
def run_project_discover(argument_namespace: Namespace) -> None:

    """ Run Project Discover """

    search_root = argument_namespace.search_root.resolve()
    normalized_search_root = resolve_absolute_path(search_root)
    discovered_candidates = discover_local_project_candidates(search_root)

    print(f"Search Root       : {normalized_search_root}")
    print(f"Project Candidates: {len(discovered_candidates)}")
    if argument_namespace.verbosity == "verbose":

        print("Command           : project-discover")

    for discovered_candidate in discovered_candidates:

        indicator_suffix = ",".join(discovered_candidate.project_indicators) if discovered_candidate.project_indicators else "<none>"
        print(
            "candidate | "
            f"name={discovered_candidate.project_name} | "
            f"root={discovered_candidate.project_root} | "
            f"confidence={discovered_candidate.root_detection_confidence} | "
            f"sources={discovered_candidate.source_file_count} | "
            f"indicators={discovered_candidate.project_indicator_count} | "
            f"indicator_suffixes={indicator_suffix}"
        )


# Run Project Acquire
def run_project_acquire(argument_namespace: Namespace) -> None:

    """ Run Project Acquire """

    acquisition_record = clone_git_repository(
        repository_url=argument_namespace.repository_url,
        clone_root=argument_namespace.clone_root,
        directory_name=argument_namespace.directory_name or "",
        branch_name=argument_namespace.branch or "",
    )

    print(f"Repository URL    : {acquisition_record.repository_url}")
    print(f"Clone Root        : {resolve_absolute_path(argument_namespace.clone_root)}")
    print(f"Cloned Project    : {acquisition_record.cloned_project_root}")
    print(f"Clone Branch      : {acquisition_record.branch_name or '<default>'}")
    if argument_namespace.verbosity == "verbose":

        print("Command           : project-acquire")

    execute_generation(
        project_path=Path(acquisition_record.cloned_project_root),
        output_root=argument_namespace.output_root,
        publish_target=argument_namespace.publish_target,
        site_mode=argument_namespace.site_mode,
        release_hidden_section_keys=argument_namespace.release_hidden_sections,
        skip_sphinx_build=argument_namespace.skip_sphinx_build,
        clean_output=argument_namespace.clean_output,
        verbosity=argument_namespace.verbosity,
    )


# Resolve Generation Mode
def resolve_generation_mode(clean_output_enabled: bool) -> str:

    """ Resolve Generation Mode """

    generation_mode = "clean" if clean_output_enabled else "incremental"
    assert generation_mode in SUPPORTED_GENERATION_MODES, f"Unsupported generation mode: {generation_mode}"
    return generation_mode


# Validate Generate Arguments
def validate_generate_arguments(argument_namespace: Namespace) -> None:

    """ Validate Generate Arguments """

    assert argument_namespace.project_path is not None, "Generate command requires project_path directly or through --config."
    assert argument_namespace.output_root is not None, "Generate command requires --output-root directly or through --config."


# Apply Generate Config Values
def apply_generate_config_values(raw_arguments: list[str]) -> list[str]:

    """ Apply Generate Config Values """

    if not raw_arguments or raw_arguments[0] != "generate":

        return raw_arguments

    config_path = extract_config_path(raw_arguments)
    if config_path is None:

        return raw_arguments

    config_values = load_generate_command_config(config_path)
    explicit_project_path_present = has_explicit_project_path(raw_arguments)
    explicit_output_root_present = "--output-root" in raw_arguments
    explicit_publish_target_present = "--publish-target" in raw_arguments
    explicit_site_mode_present = "--site-mode" in raw_arguments
    explicit_release_hidden_sections_present = "--release-hidden-sections" in raw_arguments
    explicit_skip_sphinx_build_present = "--skip-sphinx-build" in raw_arguments
    explicit_clean_output_present = "--clean-output" in raw_arguments

    merged_arguments = ["generate"]

    # Add Config Positional Values
    if not explicit_project_path_present and config_values.project_path:

        merged_arguments.append(config_values.project_path)

    # Add Config Optional Values
    if not explicit_output_root_present and config_values.output_root:

        merged_arguments.extend(["--output-root", config_values.output_root])

    if not explicit_publish_target_present and config_values.publish_target:

        merged_arguments.extend(["--publish-target", config_values.publish_target])

    if not explicit_site_mode_present and config_values.site_mode:

        merged_arguments.extend(["--site-mode", config_values.site_mode])

    if not explicit_release_hidden_sections_present and config_values.release_hidden_section_keys:

        merged_arguments.extend(["--release-hidden-sections", *config_values.release_hidden_section_keys])

    if not explicit_skip_sphinx_build_present and config_values.skip_sphinx_build:

        merged_arguments.append("--skip-sphinx-build")

    if not explicit_clean_output_present and config_values.clean_output:

        merged_arguments.append("--clean-output")

    return [*merged_arguments, *raw_arguments[1:]]


# Extract Config Path
def extract_config_path(raw_arguments: list[str]) -> Path | None:

    """ Extract Config Path """

    if "--config" not in raw_arguments:

        return None

    config_index = raw_arguments.index("--config")
    assert config_index + 1 < len(raw_arguments), "Expected a path after --config."
    return Path(raw_arguments[config_index + 1])


# Has Explicit Project Path
def has_explicit_project_path(raw_arguments: list[str]) -> bool:

    """ Has Explicit Project Path """

    remaining_arguments = raw_arguments[1:]
    skip_next_argument = False
    skip_release_hidden_sections = False

    for argument in remaining_arguments:

        if skip_release_hidden_sections:

            if argument.startswith("-"):

                skip_release_hidden_sections = False
            else:

                continue

        if skip_next_argument:

            skip_next_argument = False
            continue

        if argument == "--release-hidden-sections":

            skip_release_hidden_sections = True
            continue

        if argument in ("--config", "--output-root", "--publish-target", "--site-mode"):

            skip_next_argument = True
            continue

        if argument.startswith("-"):

            continue

        return True

    return False


# Run Review List
def run_review_list(argument_namespace: Namespace) -> None:

    """ Run Review List """

    # Load Workspace
    output_root = argument_namespace.output_root.resolve()
    normalized_output_root = resolve_absolute_path(output_root)
    workspace_state = load_workspace_state(output_root)
    assert workspace_state is not None, f"Workspace state not found under: {output_root}"

    # Filter Review Items
    filtered_review_items = []
    search_text = (argument_namespace.search or "").lower()

    for review_item in workspace_state.review_items:

        if argument_namespace.status and review_item.status != argument_namespace.status:

            continue

        if argument_namespace.severity and review_item.severity != argument_namespace.severity:

            continue

        if argument_namespace.kind and review_item.review_kind != argument_namespace.kind:

            continue

        review_text = " | ".join(
            [
                review_item.review_key,
                review_item.review_kind,
                review_item.subject,
                review_item.relative_path,
                review_item.message,
            ]
        ).lower()
        if search_text and search_text not in review_text:

            continue

        filtered_review_items.append(review_item)

    # Print Summary
    print(f"Workspace Project : {workspace_state.manifest.project_name}")
    print(f"Output Root       : {normalized_output_root}")
    print(f"Review Items      : {len(filtered_review_items)} / {len(workspace_state.review_items)}")
    print_verbose_workspace_details(argument_namespace.verbosity, workspace_state)

    # Print Items
    for review_item in filtered_review_items:

        subject_suffix = f" | {review_item.subject}" if review_item.subject else ""
        path_suffix = f" | {review_item.relative_path}" if review_item.relative_path else ""
        decision_suffix = (
            f" | decision={review_item.extra_artifact_decision}"
            if review_item.review_kind == "extra-artifact-documentation-decision"
            else ""
        )
        print(
            f"{review_item.review_key} | {review_item.status} | {review_item.severity} | "
            f"{review_item.review_kind}{subject_suffix}{path_suffix}{decision_suffix} | {review_item.message}"
        )


# Run Review Show
def run_review_show(argument_namespace: Namespace) -> None:

    """ Run Review Show """

    # Load Workspace
    output_root = argument_namespace.output_root.resolve()
    normalized_output_root = resolve_absolute_path(output_root)
    workspace_state = load_workspace_state(output_root)
    assert workspace_state is not None, f"Workspace state not found under: {output_root}"

    # Resolve Review Item
    review_item = find_review_item(workspace_state, argument_namespace.review_key)

    # Print Detail
    print(f"Workspace Project : {workspace_state.manifest.project_name}")
    print(f"Output Root       : {normalized_output_root}")
    print(f"Review Key        : {review_item.review_key}")
    print(f"Status            : {review_item.status}")
    print(f"Severity          : {review_item.severity}")
    print(f"Review Kind       : {review_item.review_kind}")
    print(f"Target Key        : {review_item.target_key}")
    print(f"Relative Path     : {review_item.relative_path}")
    print(f"Subject           : {review_item.subject}")
    print(f"Message           : {review_item.message}")
    print(f"Decision          : {review_item.extra_artifact_decision}")
    print(f"Resolution Notes  : {review_item.resolution_notes}")
    print(f"Source Diagnostic : {review_item.source_diagnostic}")
    print_verbose_workspace_details(argument_namespace.verbosity, workspace_state)


# Run Review Update
def run_review_update(argument_namespace: Namespace) -> None:

    """ Run Review Update """

    # Load Workspace
    output_root = argument_namespace.output_root.resolve()
    normalized_output_root = resolve_absolute_path(output_root)
    workspace_state = load_workspace_state(output_root)
    assert workspace_state is not None, f"Workspace state not found under: {output_root}"
    assert not (
        argument_namespace.clear_resolution_notes and argument_namespace.resolution_notes is not None
    ), "Cannot use --resolution-notes together with --clear-resolution-notes."

    # Update Review Item
    updated_workspace_state = update_review_item(
        workspace_state=workspace_state,
        review_key=argument_namespace.review_key,
        status=argument_namespace.status,
        resolution_notes=argument_namespace.resolution_notes,
        clear_resolution_notes=argument_namespace.clear_resolution_notes,
        extra_artifact_decision=argument_namespace.extra_artifact_decision,
    )
    workspace_state_path = save_workspace_state(output_root, updated_workspace_state)
    updated_review_item = find_review_item(updated_workspace_state, argument_namespace.review_key)

    # Print Summary
    print(f"Workspace Project : {updated_workspace_state.manifest.project_name}")
    print(f"Output Root       : {normalized_output_root}")
    print(f"Updated Review    : {argument_namespace.review_key}")
    print(f"New Status        : {argument_namespace.status}")
    print(f"Decision          : {updated_review_item.extra_artifact_decision}")
    print(f"Resolution Notes  : {updated_review_item.resolution_notes}")
    print(f"Workspace State   : {workspace_state_path}")
    print_verbose_workspace_details(argument_namespace.verbosity, updated_workspace_state)


# Run Override Update
def run_override_update(argument_namespace: Namespace) -> None:

    """ Run Override Update """

    output_root = argument_namespace.output_root.resolve()
    normalized_output_root = resolve_absolute_path(output_root)
    workspace_state = load_workspace_state(output_root)
    assert workspace_state is not None, f"Workspace state not found under: {output_root}"
    assert not (
        argument_namespace.clear and argument_namespace.override_text is not None
    ), "Cannot use --override-text together with --clear."
    assert argument_namespace.clear or argument_namespace.override_text is not None, (
        "Override update requires --override-text or --clear."
    )

    tracked_target = find_workspace_target(workspace_state, argument_namespace.target_key)
    updated_workspace_state = update_manual_override(
        workspace_state=workspace_state,
        target_key=argument_namespace.target_key,
        override_text=argument_namespace.override_text,
        section_name=argument_namespace.section_name or "",
        clear_override=argument_namespace.clear,
    )
    workspace_state_path = save_workspace_state(output_root, updated_workspace_state)

    print(f"Workspace Project : {updated_workspace_state.manifest.project_name}")
    print(f"Output Root       : {normalized_output_root}")
    print(f"Target Key        : {tracked_target.target_key}")
    print(f"Target Kind       : {tracked_target.target_kind}")
    print(f"Section Name      : {argument_namespace.section_name or '<full override>'}")
    print(f"Override Action   : {'cleared' if argument_namespace.clear else 'upserted'}")
    if not argument_namespace.clear:

        persisted_override = next(
            manual_override
            for manual_override in updated_workspace_state.manual_overrides
            if manual_override.target_key == tracked_target.target_key
        )
        print(f"Merge Status      : {persisted_override.merge_status}")
        print(f"Curated Sections  : {len(persisted_override.curated_sections)}")
        print(f"Status Detail     : {persisted_override.status_detail}")
    print(f"Workspace State   : {workspace_state_path}")
    print_verbose_workspace_details(argument_namespace.verbosity, updated_workspace_state)


# Run Project Docs
def run_project_docs(argument_namespace: Namespace) -> None:

    """ Run Project Docs """

    output_root = argument_namespace.output_root.resolve()
    normalized_output_root = resolve_absolute_path(output_root)

    # Clean Output
    if argument_namespace.clean_output and output_root.exists():

        shutil.rmtree(output_root)

    # Create Output Root
    output_root.mkdir(parents=True, exist_ok=True)

    # Write Project Documentation Sources
    write_project_self_documentation(PROJECT_ROOT, output_root)

    # Build Sphinx Html
    if not argument_namespace.skip_sphinx_build:

        build_sphinx_html(output_root)

    # Print Summary
    print(f"Project Root      : {PROJECT_ROOT}")
    print(f"Output Root       : {normalized_output_root}")
    print(f"Sphinx Build Skip : {argument_namespace.skip_sphinx_build}")
    print(f"Source Root       : {resolve_absolute_path(output_root / 'source')}")
    print(f"Build Root        : {resolve_absolute_path(output_root / '_build' / 'html')}")
    if argument_namespace.verbosity == "verbose":

        print(f"Command           : project-docs")
        print(f"Clean Output      : {argument_namespace.clean_output}")


# Print Verbose Generation Details
def print_verbose_generation_details(
    verbosity: str,
    config_path: Path | None,
    project_model,
    previous_workspace_state,
) -> None:

    """ Print Verbose Generation Details """

    if verbosity != "verbose":

        return

    print(f"Command           : generate")
    print(f"Config Path       : {resolve_absolute_path(config_path) if config_path else '<none>'}")
    print(f"Project Name      : {project_model.project_name}")
    print(f"Root Confidence   : {project_model.root_detection_confidence}")
    print(f"Extraction Mode   : {project_model.extraction_mode}")
    print(f"Site Mode        : {project_model.site_mode}")
    print(f"Release Hidden    : {', '.join(project_model.release_hidden_section_keys) if project_model.release_hidden_section_keys else '<none>'}")
    print(f"Source Dir        : {project_model.generated_source_dir}")
    print(f"Build Dir         : {project_model.generated_build_dir}")
    print(f"Publish Dir       : {project_model.generated_publish_dir}")
    print(f"Previous State    : {'loaded' if previous_workspace_state is not None else 'not loaded'}")


# Print Verbose Workspace Details
def print_verbose_workspace_details(verbosity: str, workspace_state) -> None:

    """ Print Verbose Workspace Details """

    if verbosity != "verbose":

        return

    print(f"Command           : workspace")
    print(f"Publish Target    : {workspace_state.manifest.publish_target}")
    print(f"Site Mode         : {workspace_state.manifest.site_mode}")
    print(
        f"Release Hidden    : {', '.join(workspace_state.manifest.release_hidden_section_keys) if workspace_state.manifest.release_hidden_section_keys else '<none>'}"
    )
    print(f"Generation Mode   : {workspace_state.manifest.generation_mode}")
    print(f"Tracked Targets   : {len(workspace_state.tracked_targets)}")
    print(f"Review Items All  : {len(workspace_state.review_items)}")
    print(f"Manual Overrides  : {len(workspace_state.manual_overrides)}")
    extra_artifact_decision_summary = summarize_extra_artifact_decisions(workspace_state)
    manual_override_summary = summarize_manual_override_merge_statuses(workspace_state)
    print(
        "Decision Summary  : "
        f"pending={extra_artifact_decision_summary['pending']}, "
        f"summary={extra_artifact_decision_summary['general-summary-only']}, "
        f"detailed={extra_artifact_decision_summary['detailed-documentation-approved']}"
    )
    print(
        "Override Summary  : "
        f"preserved={manual_override_summary['preserved']}, "
        f"review-needed={manual_override_summary['review-needed']}, "
        f"blocked={manual_override_summary['blocked']}, "
        f"incompatible={manual_override_summary['incompatible']}"
    )
