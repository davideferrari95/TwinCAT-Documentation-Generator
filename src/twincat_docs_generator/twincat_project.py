""" TwinCAT Project Helpers """

from dataclasses import dataclass
from pathlib import Path
import re
import shutil
import subprocess
import xml.etree.ElementTree as xml_tree

from twincat_docs_generator.model import (
    DEFAULT_RELEASE_HIDDEN_SECTION_KEYS,
    DriveManagerArtifactDetailRecord,
    DriveManagerParameterRecord,
    DriveManagerSectionRecord,
    ProjectExtraArtifactRecord,
    SafetyAliasDeviceIoRecord,
    SafetyFunctionBlockRecord,
    SafetyGroupAliasPortRecord,
    SafetyNetworkRecord,
    SafetyPortRecord,
    SafetyProjectArtifactDetailRecord,
    SafetyVariableRecord,
    SafetyVariableUsageRecord,
    ScopeArtifactDetailRecord,
    TwinCATLibraryDependencyRecord,
    TwinCATPouActionRecord,
    TwinCATPouMethodRecord,
    TwinCATFileRecord,
    TwinCATProjectArtifactDetailRecord,
    TwinCATProjectFileRecord,
    TwinCATProjectModel,
    resolve_absolute_path,
    resolve_relative_path,
    validate_project_model,
)
from twincat_docs_generator.semantic_analyzer import (
    build_aggregated_file_semantic_summary,
    build_project_semantic_summary,
    build_semantic_generation_contract,
)
from twincat_docs_generator.st_declaration_parser import parse_declaration_text
from twincat_docs_generator.symbol_normalizer import build_normalized_symbols

SUPPORTED_TWINCAT_SOURCE_SUFFIXES = {
    ".tcpou",
    ".tcdut",
    ".tcgvl",
    ".tctleo",
}

PARTIALLY_SUPPORTED_TWINCAT_SUFFIXES = {
    ".tctlo",
    ".tcio",
}

PROJECT_INDICATOR_SUFFIXES = {
    ".plcproj",
    ".sln",
    ".tmc",
    ".tsproj",
    ".tctto",
    ".xti",
}

PROJECT_SURFACE_SUFFIX_CATEGORY_MAP = {
    ".sln": "twincat-solution",
    ".tsproj": "twincat-project",
    ".plcproj": "plc-project",
    ".tmc": "plc-module-class",
    ".tctto": "plc-task-object",
    ".splcproj": "safety-project",
    ".sal": "safety-logic",
    ".sal.diagram": "safety-diagram",
    ".sds": "safety-alias-device",
    ".xml": "safety-configuration",
    ".tcdmproj": "drive-manager-project",
    ".tcdmdrv": "drive-manager-drive",
    ".tcmproj": "scope-project",
    ".tcscopex": "scope-configuration",
}

PLCOPEN_CANDIDATE_FILENAMES = {
    "plcopen.xml",
    "plcopenexport.xml",
}

EXTRA_ARTIFACT_SUFFIX_LANGUAGE_MAP = {
    ".py": ("python", "script"),
    ".m": ("matlab", "script"),
    ".mlx": ("matlab", "live-script"),
    ".c": ("c-cpp", "source"),
    ".cc": ("c-cpp", "source"),
    ".cpp": ("c-cpp", "source"),
    ".cxx": ("c-cpp", "source"),
    ".h": ("c-cpp", "header"),
    ".hh": ("c-cpp", "header"),
    ".hpp": ("c-cpp", "header"),
}

SUPPORTED_XML_TAGS = {"POU", "DUT", "GVL", "EnumerationTextList"}
PREVIEW_LINE_COUNT = 12


@dataclass(frozen=True)
class LocalProjectCandidate:

    """ Local Project Candidate """

    project_root: str
    project_name: str
    root_detection_confidence: str
    source_file_count: int
    project_indicator_count: int
    project_indicators: list[str]


@dataclass(frozen=True)
class GitAcquisitionRecord:

    """ Git Acquisition Record """

    repository_url: str
    cloned_project_root: str
    branch_name: str = ""


# Detect Project Root
def detect_project_root(project_path: Path) -> Path:

    """ Detect Project Root """

    candidate_path = project_path.resolve()

    if candidate_path.is_file():

        candidate_path = candidate_path.parent

    assert candidate_path.exists(), f"Project Path does not exist | {candidate_path}"
    assert candidate_path.is_dir(), f"Project Path must be a directory | {candidate_path}"

    discovered_source_files = list(iter_source_files(candidate_path))
    assert discovered_source_files, f"No supported TwinCAT source files detected under | {candidate_path}"

    return candidate_path


# Discover Local Project Candidates
def discover_local_project_candidates(search_root: Path) -> list[LocalProjectCandidate]:

    """ Discover Local Project Candidates """

    resolved_search_root = search_root.resolve()
    assert resolved_search_root.exists(), f"Search root does not exist | {resolved_search_root}"
    assert resolved_search_root.is_dir(), f"Search root must be a directory | {resolved_search_root}"

    candidate_directories: list[Path] = []
    try:

        detect_project_root(resolved_search_root)

    except AssertionError:

        candidate_directories.extend(
            child_path
            for child_path in sorted(resolved_search_root.iterdir())
            if child_path.is_dir()
        )

    else:

        if has_direct_project_files(resolved_search_root):

            candidate_directories.append(resolved_search_root)

        else:

            candidate_directories.extend(
                child_path
                for child_path in sorted(resolved_search_root.iterdir())
                if child_path.is_dir()
            )

    discovered_candidates: list[LocalProjectCandidate] = []
    seen_project_roots: set[str] = set()

    for candidate_directory in candidate_directories:

        try:

            project_root = detect_project_root(candidate_directory)

        except AssertionError:

            continue

        normalized_project_root = resolve_absolute_path(project_root)
        if normalized_project_root in seen_project_roots:

            continue

        source_file_count = sum(1 for _ in iter_source_files(project_root))
        project_indicators = discover_project_structure_indicators(project_root)
        discovered_candidates.append(
            LocalProjectCandidate(
                project_root=normalized_project_root,
                project_name=project_root.name,
                root_detection_confidence=resolve_root_detection_confidence(project_indicators),
                source_file_count=source_file_count,
                project_indicator_count=len(project_indicators),
                project_indicators=project_indicators,
            )
        )
        seen_project_roots.add(normalized_project_root)

    return sorted(
        discovered_candidates,
        key=lambda candidate: (
            candidate.project_name.lower(),
            candidate.project_root.lower(),
        ),
    )


# Clone Git Repository
def clone_git_repository(
    repository_url: str,
    clone_root: Path,
    directory_name: str = "",
    branch_name: str = "",
) -> GitAcquisitionRecord:

    """ Clone Git Repository """

    normalized_repository_url = repository_url.strip()
    assert normalized_repository_url, "Repository URL must be non-empty."

    resolved_clone_root = clone_root.resolve()
    resolved_clone_root.mkdir(parents=True, exist_ok=True)

    target_directory_name = directory_name.strip() or resolve_repository_directory_name(normalized_repository_url)
    target_clone_path = resolved_clone_root / target_directory_name
    assert not target_clone_path.exists(), f"Clone destination already exists | {target_clone_path}"

    local_repository_path = Path(normalized_repository_url)
    is_local_repository = local_repository_path.exists()
    if is_local_repository:

        shutil.copytree(local_repository_path, target_clone_path)
        return GitAcquisitionRecord(
            repository_url=normalized_repository_url,
            cloned_project_root=resolve_absolute_path(target_clone_path),
            branch_name=branch_name.strip(),
        )

    clone_command = ["git", "clone"]
    clone_command.extend(["--depth", "1"])

    if branch_name.strip():

        clone_command.extend(["--branch", branch_name.strip()])

    clone_command.extend([normalized_repository_url, str(target_clone_path)])

    try:

        subprocess.run(
            clone_command,
            check=True,
            capture_output=True,
            text=True,
        )

    except FileNotFoundError as missing_git_error:

        raise RuntimeError("Git is not available in the current environment.") from missing_git_error

    except subprocess.CalledProcessError as clone_error:

        clone_error_text = (clone_error.stderr or clone_error.stdout or "").strip()
        raise RuntimeError(f"Git clone failed | {clone_error_text}") from clone_error

    return GitAcquisitionRecord(
        repository_url=normalized_repository_url,
        cloned_project_root=resolve_absolute_path(target_clone_path),
        branch_name=branch_name.strip(),
    )


# Resolve Repository Directory Name
def resolve_repository_directory_name(repository_url: str) -> str:

    """ Resolve Repository Directory Name """

    normalized_repository_url = repository_url.strip().rstrip("/")
    if normalized_repository_url.endswith(".git"):

        normalized_repository_url = normalized_repository_url[:-4]

    normalized_repository_url = normalized_repository_url.replace("\\", "/")
    directory_name = normalized_repository_url.rsplit("/", 1)[-1].rsplit(":", 1)[-1].strip()
    assert directory_name, f"Could not infer repository directory name from URL | {repository_url}"
    return directory_name


# Has Direct Project Files
def has_direct_project_files(candidate_root: Path) -> bool:

    """ Has Direct Project Files """

    for child_path in candidate_root.iterdir():

        if not child_path.is_file():

            continue

        artifact_suffix = resolve_project_surface_suffix(child_path)
        normalized_suffix = child_path.suffix.lower()
        if artifact_suffix in PROJECT_INDICATOR_SUFFIXES:

            return True

        if normalized_suffix in SUPPORTED_TWINCAT_SOURCE_SUFFIXES:

            return True

    return False


# Build Project Model
def build_project_model(
    project_root: Path,
    output_root: Path,
    publish_target: str,
    site_mode: str = "debug",
    release_hidden_section_keys: list[str] | None = None,
) -> TwinCATProjectModel:

    """ Build Project Model """

    diagnostics: list[str] = []
    file_records: list[TwinCATFileRecord] = []
    ignored_file_records: list[TwinCATProjectFileRecord] = []
    project_artifact_records: list[TwinCATProjectFileRecord] = []
    library_dependency_records: list[TwinCATLibraryDependencyRecord] = []
    extra_artifact_records: list[ProjectExtraArtifactRecord] = []
    unsupported_file_records: list[TwinCATProjectFileRecord] = []

    # Discover Project Structure
    project_structure_indicators = discover_project_structure_indicators(project_root)
    project_directory_paths = discover_project_directory_paths(project_root)
    root_detection_confidence = resolve_root_detection_confidence(project_structure_indicators)
    plcopen_candidate_records = discover_plcopen_candidates(project_root)
    extraction_mode = resolve_extraction_mode(plcopen_candidate_records)

    if root_detection_confidence != "strong":

        diagnostics.append(
            "Project root confidence is weak because no higher-level TwinCAT project indicators were found. "
            "The lightweight source extractor can still run on source-only folders."
        )

    # Report Extraction Policy
    if extraction_mode == "plcopen-assisted":

        diagnostics.append(
            "PlcOpen XML candidate detected. The current run keeps native TwinCAT extraction as the baseline "
            "and records PlcOpen XML as an optional augmentation source."
        )

    else:

        diagnostics.append(
            "No PlcOpen XML candidate detected. The current run uses native TwinCAT extraction only."
        )

    # Discover Project Surface
    project_artifact_records = discover_project_artifacts(project_root)
    project_artifact_detail_records = discover_project_artifact_details(project_root, diagnostics)
    safety_artifact_detail_records = discover_safety_artifact_details(project_root, diagnostics)
    drive_manager_artifact_detail_records = discover_drive_manager_artifact_details(project_root, diagnostics)
    scope_artifact_detail_records = discover_scope_artifact_details(project_root, diagnostics)
    library_dependency_records = discover_library_dependencies(project_root, diagnostics)
    extra_artifact_records = discover_extra_artifacts(project_root, diagnostics)

    for extra_artifact_record in extra_artifact_records:

        diagnostics.append(
            "Extra artifact documentation decision needed | "
            f"{extra_artifact_record.relative_path} | {extra_artifact_record.artifact_language} | "
            "Choose whether to generate detailed documentation or only a general description. "
            "Any generated text must be manually approved or corrected."
        )

    # Classify Files
    for file_path in iter_relevant_files(project_root):

        relative_path = resolve_relative_path(project_root, file_path)
        suffix = file_path.suffix.lower()

        # Track Project Indicators
        if suffix in PROJECT_INDICATOR_SUFFIXES:

            ignored_file_records.append(
                TwinCATProjectFileRecord(
                    relative_path=relative_path,
                    suffix=file_path.suffix,
                    file_category="project-indicator",
                )
            )
            continue

        # Track Partially Supported Files
        if suffix in PARTIALLY_SUPPORTED_TWINCAT_SUFFIXES:

            unsupported_file_records.append(
                TwinCATProjectFileRecord(
                    relative_path=relative_path,
                    suffix=file_path.suffix,
                    file_category="unsupported-source",
                )
            )
            continue

        # Extract Supported Source Files
        if suffix in SUPPORTED_TWINCAT_SOURCE_SUFFIXES:

            file_records.append(extract_file_record(project_root, file_path, diagnostics))

    # Resolve Output Paths
    generated_source_dir = output_root / "source"
    generated_build_dir = output_root / "_build" / "html"
    generated_publish_dir = output_root / "publish" / publish_target
    if release_hidden_section_keys is None:

        effective_release_hidden_section_keys = list(DEFAULT_RELEASE_HIDDEN_SECTION_KEYS)
    else:

        effective_release_hidden_section_keys = list(release_hidden_section_keys)
    normalized_symbols = build_normalized_symbols(file_records, diagnostics)
    file_records = attach_file_semantic_summaries(file_records, normalized_symbols, diagnostics)
    project_semantic_summary = build_project_semantic_summary(
        project_name=project_root.name,
        file_records=file_records,
        normalized_symbols=normalized_symbols,
        root_detection_confidence=root_detection_confidence,
    )

    if project_semantic_summary.clarification_needed:

        diagnostics.append(
            f"Project semantic clarification needed | {project_root.name} | {project_semantic_summary.clarification_reason}"
        )

    project_model = TwinCATProjectModel(
        project_name=project_root.name,
        resolved_input_path=resolve_absolute_path(project_root),
        project_root=resolve_absolute_path(project_root),
        root_detection_confidence=root_detection_confidence,
        extraction_mode=extraction_mode,
        semantic_generation_contract=build_semantic_generation_contract(),
        publish_target=publish_target,
        site_mode=site_mode,
        release_hidden_section_keys=effective_release_hidden_section_keys,
        generated_source_dir=resolve_absolute_path(generated_source_dir),
        generated_build_dir=resolve_absolute_path(generated_build_dir),
        generated_publish_dir=resolve_absolute_path(generated_publish_dir),
        project_directory_paths=project_directory_paths,
        project_structure_indicators=project_structure_indicators,
        plcopen_candidate_records=plcopen_candidate_records,
        file_records=file_records,
        normalized_symbols=normalized_symbols,
        project_semantic_summary=project_semantic_summary,
        ignored_file_records=ignored_file_records,
        project_artifact_records=project_artifact_records,
        project_artifact_detail_records=project_artifact_detail_records,
        safety_artifact_detail_records=safety_artifact_detail_records,
        drive_manager_artifact_detail_records=drive_manager_artifact_detail_records,
        scope_artifact_detail_records=scope_artifact_detail_records,
        library_dependency_records=library_dependency_records,
        extra_artifact_records=extra_artifact_records,
        unsupported_file_records=unsupported_file_records,
        diagnostics=diagnostics,
    )
    return validate_project_model(project_model)


# Iterate Relevant Files
def iter_relevant_files(project_root: Path):

    """ Iterate Relevant Files """

    for file_path in sorted(project_root.rglob("*")):

        if not file_path.is_file():

            continue

        suffix = file_path.suffix.lower()
        if suffix not in SUPPORTED_TWINCAT_SOURCE_SUFFIXES and suffix not in PARTIALLY_SUPPORTED_TWINCAT_SUFFIXES and suffix not in PROJECT_INDICATOR_SUFFIXES:

            continue

        yield file_path


# Iterate Source Files
def iter_source_files(project_root: Path):

    """ Iterate Source Files """

    for file_path in iter_relevant_files(project_root):

        if file_path.suffix.lower() in SUPPORTED_TWINCAT_SOURCE_SUFFIXES:

            yield file_path


# Discover Project Structure Indicators
def discover_project_structure_indicators(project_root: Path) -> list[str]:

    """ Discover Project Structure Indicators """

    discovered_indicators: set[str] = set()

    for file_path in project_root.rglob("*"):

        if not file_path.is_file():

            continue

        artifact_suffix = resolve_project_surface_suffix(file_path)
        if artifact_suffix not in PROJECT_INDICATOR_SUFFIXES:

            continue

        discovered_indicators.add(file_path.suffix)

    return sorted(discovered_indicators)


# Discover Project Directory Paths
def discover_project_directory_paths(project_root: Path) -> list[str]:

    """ Discover Project Directory Paths """

    discovered_paths: list[str] = []

    for directory_path in sorted(project_root.rglob("*")):

        if not directory_path.is_dir():

            continue

        discovered_paths.append(resolve_relative_path(project_root, directory_path))

    return discovered_paths


# Resolve Root Detection Confidence
def resolve_root_detection_confidence(project_structure_indicators: list[str]) -> str:

    """ Resolve Root Detection Confidence """

    if project_structure_indicators:

        return "strong"

    return "weak"


# Discover PlcOpen Candidates
def discover_plcopen_candidates(project_root: Path) -> list[TwinCATProjectFileRecord]:

    """ Discover PlcOpen Candidates """

    plcopen_candidate_records: list[TwinCATProjectFileRecord] = []

    for file_path in sorted(project_root.rglob("*.xml")):

        if not file_path.is_file():

            continue

        if is_safety_xml_artifact(file_path):

            continue

        if not is_plcopen_candidate_artifact(file_path):

            continue

        plcopen_candidate_records.append(
            TwinCATProjectFileRecord(
                relative_path=resolve_relative_path(project_root, file_path),
                suffix=file_path.suffix,
                file_category="plcopen-candidate",
            )
        )

    return plcopen_candidate_records


# Resolve Extraction Mode
def resolve_extraction_mode(plcopen_candidate_records: list[TwinCATProjectFileRecord]) -> str:

    """ Resolve Extraction Mode """

    if plcopen_candidate_records:

        return "plcopen-assisted"

    return "native-twincat"


# Discover Project Artifacts
def discover_project_artifacts(project_root: Path) -> list[TwinCATProjectFileRecord]:

    """ Discover Project Artifacts """

    project_artifact_records: list[TwinCATProjectFileRecord] = []

    for file_path in sorted(project_root.rglob("*")):

        if not file_path.is_file():

            continue

        artifact_suffix = resolve_project_surface_suffix(file_path)
        artifact_category = PROJECT_SURFACE_SUFFIX_CATEGORY_MAP.get(artifact_suffix)
        if artifact_category is None:

            continue

        project_artifact_records.append(
            TwinCATProjectFileRecord(
                relative_path=resolve_relative_path(project_root, file_path),
                suffix=artifact_suffix,
                file_category=artifact_category,
            )
        )

    return project_artifact_records


# Discover Project Artifact Details
def discover_project_artifact_details(
    project_root: Path,
    diagnostics: list[str],
) -> list[TwinCATProjectArtifactDetailRecord]:

    """ Discover Project Artifact Details """

    detail_records: list[TwinCATProjectArtifactDetailRecord] = []

    for file_path in sorted(project_root.rglob("*")):

        if not file_path.is_file():

            continue

        artifact_suffix = resolve_project_surface_suffix(file_path)
        artifact_category = PROJECT_SURFACE_SUFFIX_CATEGORY_MAP.get(artifact_suffix)
        if artifact_category not in {
            "twincat-solution",
            "twincat-project",
            "plc-project",
            "plc-module-class",
            "plc-task-object",
        }:

            continue

        detail_records.append(parse_project_artifact_detail_record(project_root, file_path, artifact_suffix, artifact_category, diagnostics))

    return detail_records


# Parse Project Artifact Detail Record
def parse_project_artifact_detail_record(
    project_root: Path,
    file_path: Path,
    artifact_suffix: str,
    artifact_category: str,
    diagnostics: list[str],
) -> TwinCATProjectArtifactDetailRecord:

    """ Parse Project Artifact Detail Record """

    if artifact_suffix == ".sln":

        return parse_solution_artifact_detail(project_root, file_path, artifact_category, diagnostics)

    if artifact_suffix == ".tsproj":

        return parse_tsproj_artifact_detail(project_root, file_path, artifact_category, diagnostics)

    if artifact_suffix == ".plcproj":

        return parse_plcproj_artifact_detail(project_root, file_path, artifact_category, diagnostics)

    if artifact_suffix == ".tmc":

        return parse_tmc_artifact_detail(project_root, file_path, artifact_category, diagnostics)

    if artifact_suffix == ".tctto":

        return parse_tctto_artifact_detail(project_root, file_path, artifact_category, diagnostics)

    return TwinCATProjectArtifactDetailRecord(
        relative_path=resolve_relative_path(project_root, file_path),
        suffix=artifact_suffix,
        artifact_category=artifact_category,
        artifact_name=file_path.stem,
        extraction_status="unsupported",
        status_detail="No detail parser is available for this TwinCAT project artifact.",
    )


# Parse Solution Artifact Detail
def parse_solution_artifact_detail(
    project_root: Path,
    file_path: Path,
    artifact_category: str,
    diagnostics: list[str],
) -> TwinCATProjectArtifactDetailRecord:

    """ Parse Solution Artifact Detail """

    relative_path = resolve_relative_path(project_root, file_path)

    try:

        solution_text = file_path.read_text(encoding="utf-8")

    except Exception as read_error:

        diagnostics.append(f"Project artifact parse warning | {relative_path} | {read_error}")
        return build_project_artifact_parse_failure_record(project_root, file_path, artifact_category, read_error)

    project_matches = re.findall(r'^Project\(".*?"\)\s*=\s*"([^"]+)",\s*"([^"]+)",\s*"([^"]+)"', solution_text, flags=re.MULTILINE)
    solution_configurations = re.findall(r'^\s*([A-Za-z][^=]+?)\s*=\s*\1\s*$', solution_text, flags=re.MULTILINE)
    format_match = re.search(r"Format Version\s+([0-9.]+)", solution_text)
    visual_studio_match = re.search(r"VisualStudioVersion\s*=\s*([0-9.]+)", solution_text)

    return TwinCATProjectArtifactDetailRecord(
        relative_path=relative_path,
        suffix=file_path.suffix,
        artifact_category=artifact_category,
        artifact_name=file_path.stem,
        metadata_items=[
            f"solution-format={format_match.group(1) if format_match else 'unknown'}",
            f"visual-studio-version={visual_studio_match.group(1) if visual_studio_match else 'unknown'}",
            f"project-count={len(project_matches)}",
            f"solution-configuration-count={len(solution_configurations)}",
        ],
        related_paths=[normalize_embedded_relative_path(project_path) for _, project_path, _ in project_matches],
        status_detail="Solution-level project references and configuration metadata extracted.",
    )


# Parse Tsproj Artifact Detail
def parse_tsproj_artifact_detail(
    project_root: Path,
    file_path: Path,
    artifact_category: str,
    diagnostics: list[str],
) -> TwinCATProjectArtifactDetailRecord:

    """ Parse Tsproj Artifact Detail """

    relative_path = resolve_relative_path(project_root, file_path)

    try:

        xml_root = xml_tree.parse(file_path).getroot()

    except Exception as parse_error:

        diagnostics.append(f"Project artifact parse warning | {relative_path} | {parse_error}")
        return build_project_artifact_parse_failure_record(project_root, file_path, artifact_category, parse_error)

    project_nodes = list(iter_xml_nodes_by_local_name(xml_root, "Project"))
    data_type_count = sum(1 for _ in iter_xml_nodes_by_local_name(xml_root, "DataType"))
    referenced_paths: list[str] = []
    project_names: list[str] = []

    for project_node in project_nodes:

        project_name = project_node.attrib.get("Name", "").strip()
        prj_file_path = normalize_embedded_relative_path(project_node.attrib.get("PrjFilePath", ""))
        tmc_file_path = normalize_embedded_relative_path(project_node.attrib.get("TmcFilePath", ""))
        if project_name:

            project_names.append(project_name)

        if prj_file_path:

            referenced_paths.append(prj_file_path)

        if tmc_file_path:

            referenced_paths.append(tmc_file_path)

    return TwinCATProjectArtifactDetailRecord(
        relative_path=relative_path,
        suffix=file_path.suffix,
        artifact_category=artifact_category,
        artifact_name=file_path.stem,
        metadata_items=[
            f"tc-version={xml_root.attrib.get('TcVersion', 'unknown')}",
            f"tcsm-version={xml_root.attrib.get('TcSmVersion', 'unknown')}",
            f"data-type-count={data_type_count}",
            f"nested-project-count={len(project_nodes)}",
        ],
        related_paths=deduplicate_preserve_order(referenced_paths),
        status_detail=(
            "Top-level TwinCAT system project metadata extracted."
            f" Nested projects: {', '.join(project_names[:4])}" if project_names else
            "Top-level TwinCAT system project metadata extracted."
        ),
    )


# Parse Plcproj Artifact Detail
def parse_plcproj_artifact_detail(
    project_root: Path,
    file_path: Path,
    artifact_category: str,
    diagnostics: list[str],
) -> TwinCATProjectArtifactDetailRecord:

    """ Parse Plcproj Artifact Detail """

    relative_path = resolve_relative_path(project_root, file_path)

    try:

        xml_root = xml_tree.parse(file_path).getroot()

    except Exception as parse_error:

        diagnostics.append(f"Project artifact parse warning | {relative_path} | {parse_error}")
        return build_project_artifact_parse_failure_record(project_root, file_path, artifact_category, parse_error)

    compile_paths = [
        normalize_embedded_relative_path(compile_node.attrib.get("Include", ""))
        for compile_node in iter_xml_nodes_by_local_name(xml_root, "Compile")
        if compile_node.attrib.get("Include", "").strip()
    ]
    task_object_paths = [compile_path for compile_path in compile_paths if compile_path.lower().endswith(".tctto")]
    placeholder_count = sum(1 for _ in iter_xml_nodes_by_local_name(xml_root, "PlaceholderReference"))

    return TwinCATProjectArtifactDetailRecord(
        relative_path=relative_path,
        suffix=file_path.suffix,
        artifact_category=artifact_category,
        artifact_name=extract_xml_value_by_local_name(xml_root, "Name") or file_path.stem,
        metadata_items=[
            f"schema-version={extract_xml_value_by_local_name(xml_root, 'SchemaVersion') or 'unknown'}",
            f"program-version={extract_xml_value_by_local_name(xml_root, 'ProgramVersion') or 'unknown'}",
            f"compile-item-count={len(compile_paths)}",
            f"task-object-reference-count={len(task_object_paths)}",
            f"placeholder-reference-count={placeholder_count}",
        ],
        related_paths=task_object_paths,
        status_detail="PLC project metadata, compile inventory counts, and task-object references extracted.",
    )


# Parse Tmc Artifact Detail
def parse_tmc_artifact_detail(
    project_root: Path,
    file_path: Path,
    artifact_category: str,
    diagnostics: list[str],
) -> TwinCATProjectArtifactDetailRecord:

    """ Parse Tmc Artifact Detail """

    relative_path = resolve_relative_path(project_root, file_path)

    try:

        xml_root = xml_tree.parse(file_path).getroot()

    except Exception as parse_error:

        diagnostics.append(f"Project artifact parse warning | {relative_path} | {parse_error}")
        return build_project_artifact_parse_failure_record(project_root, file_path, artifact_category, parse_error)

    data_type_count = sum(1 for _ in iter_xml_nodes_by_local_name(xml_root, "DataType"))
    symbol_count = sum(1 for _ in iter_xml_nodes_by_local_name(xml_root, "Symbol"))

    return TwinCATProjectArtifactDetailRecord(
        relative_path=relative_path,
        suffix=file_path.suffix,
        artifact_category=artifact_category,
        artifact_name=file_path.stem,
        metadata_items=[
            f"hash={xml_root.attrib.get('Hash', 'unknown')}",
            f"generated-by={xml_root.attrib.get('GeneratedBy', 'unknown')}",
            f"data-type-count={data_type_count}",
            f"symbol-count={symbol_count}",
        ],
        status_detail="TMC module-class metadata, type inventory count, and symbol count extracted.",
    )


# Parse Tctto Artifact Detail
def parse_tctto_artifact_detail(
    project_root: Path,
    file_path: Path,
    artifact_category: str,
    diagnostics: list[str],
) -> TwinCATProjectArtifactDetailRecord:

    """ Parse Tctto Artifact Detail """

    relative_path = resolve_relative_path(project_root, file_path)

    try:

        xml_root = xml_tree.parse(file_path).getroot()

    except Exception as parse_error:

        diagnostics.append(f"Project artifact parse warning | {relative_path} | {parse_error}")
        return build_project_artifact_parse_failure_record(project_root, file_path, artifact_category, parse_error)

    task_node = next(iter_xml_nodes_by_local_name(xml_root, "Task"), None)
    pou_call_node = next(iter_xml_nodes_by_local_name(xml_root, "PouCall"), None)
    task_name = task_node.attrib.get("Name", file_path.stem).strip() if task_node is not None else file_path.stem
    task_pou_name = extract_xml_child_text_by_local_name(pou_call_node, "Name").strip() if pou_call_node is not None else ""
    cycle_time = extract_xml_child_text_by_local_name(task_node, "CycleTime").strip() if task_node is not None else ""
    priority = extract_xml_child_text_by_local_name(task_node, "Priority").strip() if task_node is not None else ""

    return TwinCATProjectArtifactDetailRecord(
        relative_path=relative_path,
        suffix=file_path.suffix,
        artifact_category=artifact_category,
        artifact_name=task_name,
        metadata_items=[
            f"product-version={xml_root.attrib.get('ProductVersion', 'unknown')}",
            f"task-id={task_node.attrib.get('Id', 'unknown') if task_node is not None else 'unknown'}",
            f"cycle-time-us={cycle_time or 'unknown'}",
            f"priority={priority or 'unknown'}",
            f"pou-call={task_pou_name or 'unknown'}",
        ],
        status_detail="PLC task object metadata extracted.",
    )


# Build Project Artifact Parse Failure Record
def build_project_artifact_parse_failure_record(
    project_root: Path,
    file_path: Path,
    artifact_category: str,
    parse_error: Exception,
) -> TwinCATProjectArtifactDetailRecord:

    """ Build Project Artifact Parse Failure Record """

    return TwinCATProjectArtifactDetailRecord(
        relative_path=resolve_relative_path(project_root, file_path),
        suffix=file_path.suffix,
        artifact_category=artifact_category,
        artifact_name=file_path.stem,
        extraction_status="parse-failed",
        status_detail=str(parse_error),
    )


# Discover Safety Artifact Details
def discover_safety_artifact_details(
    project_root: Path,
    diagnostics: list[str],
) -> list[SafetyProjectArtifactDetailRecord]:

    """ Discover Safety Artifact Details """

    detail_records: list[SafetyProjectArtifactDetailRecord] = []

    for file_path in sorted(project_root.rglob("*")):

        if not file_path.is_file():

            continue

        artifact_suffix = resolve_project_surface_suffix(file_path)
        artifact_category = PROJECT_SURFACE_SUFFIX_CATEGORY_MAP.get(artifact_suffix)
        if artifact_category not in {
            "safety-project",
            "safety-logic",
            "safety-diagram",
            "safety-alias-device",
            "safety-configuration",
        }:

            continue

        detail_records.append(parse_safety_artifact_detail_record(project_root, file_path, artifact_suffix, artifact_category, diagnostics))

    return enrich_safety_detail_records_with_diagram_data(detail_records)


# Parse Safety Artifact Detail Record
def parse_safety_artifact_detail_record(
    project_root: Path,
    file_path: Path,
    artifact_suffix: str,
    artifact_category: str,
    diagnostics: list[str],
) -> SafetyProjectArtifactDetailRecord:

    """ Parse Safety Artifact Detail Record """

    if artifact_suffix == ".splcproj":

        return parse_splcproj_artifact_detail(project_root, file_path, artifact_category, diagnostics)

    if artifact_suffix == ".sal":

        return parse_sal_artifact_detail(project_root, file_path, artifact_category, diagnostics)

    if artifact_suffix == ".sal.diagram":

        return parse_sal_diagram_artifact_detail(project_root, file_path, artifact_category, diagnostics)

    if artifact_suffix == ".sds":

        return parse_sds_artifact_detail(project_root, file_path, artifact_category, diagnostics)

    if artifact_suffix == ".xml":

        return parse_safety_xml_artifact_detail(project_root, file_path, artifact_category, diagnostics)

    return SafetyProjectArtifactDetailRecord(
        relative_path=resolve_relative_path(project_root, file_path),
        suffix=artifact_suffix,
        artifact_category=artifact_category,
        artifact_name=file_path.stem,
        extraction_status="unsupported",
        status_detail="No detail parser is available for this Safety project artifact.",
    )


# Parse Splcproj Artifact Detail
def parse_splcproj_artifact_detail(
    project_root: Path,
    file_path: Path,
    artifact_category: str,
    diagnostics: list[str],
) -> SafetyProjectArtifactDetailRecord:

    """ Parse Splcproj Artifact Detail """

    relative_path = resolve_relative_path(project_root, file_path)

    try:

        xml_root = xml_tree.parse(file_path).getroot()

    except Exception as parse_error:

        diagnostics.append(f"Safety artifact parse warning | {relative_path} | {parse_error}")
        return build_safety_artifact_parse_failure_record(project_root, file_path, artifact_category, parse_error)

    included_paths: list[str] = []
    for none_node in iter_xml_nodes_by_local_name(xml_root, "None"):

        include_path = normalize_embedded_relative_path(none_node.attrib.get("Include", ""))
        if include_path:

            included_paths.append(include_path)

    sal_paths = [included_path for included_path in included_paths if included_path.lower().endswith(".sal")]
    sds_paths = [included_path for included_path in included_paths if included_path.lower().endswith(".sds")]
    xml_paths = [included_path for included_path in included_paths if included_path.lower().endswith(".xml")]

    return SafetyProjectArtifactDetailRecord(
        relative_path=relative_path,
        suffix=file_path.suffix,
        artifact_category=artifact_category,
        artifact_name=extract_xml_value_by_local_name(xml_root, "IntProjName") or file_path.stem,
        metadata_items=[
            f"schema-version={extract_xml_value_by_local_name(xml_root, 'SchemaVersion') or 'unknown'}",
            f"target-system={extract_xml_value_by_local_name(xml_root, 'TargetSystem') or 'unknown'}",
            f"programming-language={extract_xml_value_by_local_name(xml_root, 'ProgrammingLanguage') or 'unknown'}",
            f"logic-file-count={len(sal_paths)}",
            f"alias-device-count={len(sds_paths)}",
            f"configuration-file-count={len(xml_paths)}",
        ],
        related_paths=deduplicate_preserve_order(included_paths),
        status_detail="Safety project metadata and referenced logic, alias-device, and configuration files extracted.",
    )


# Parse Sal Artifact Detail
def parse_sal_artifact_detail(
    project_root: Path,
    file_path: Path,
    artifact_category: str,
    diagnostics: list[str],
) -> SafetyProjectArtifactDetailRecord:

    """ Parse Sal Artifact Detail """

    relative_path = resolve_relative_path(project_root, file_path)

    try:

        xml_root = xml_tree.parse(file_path).getroot()

    except Exception as parse_error:

        diagnostics.append(f"Safety artifact parse warning | {relative_path} | {parse_error}")
        return build_safety_artifact_parse_failure_record(project_root, file_path, artifact_category, parse_error)

    network_nodes = list(iter_xml_nodes_by_local_name(xml_root, "Network"))
    function_block_nodes = list(iter_xml_nodes_by_local_name(xml_root, "functionBlocks"))
    in_port_nodes = list(iter_xml_nodes_by_local_name(xml_root, "inPort"))
    out_port_nodes = list(iter_xml_nodes_by_local_name(xml_root, "outPort"))
    network_records = build_safety_network_records(xml_root)
    group_alias_ports = build_safety_group_alias_port_records(xml_root)
    variable_records = build_safety_variable_records(xml_root)

    return SafetyProjectArtifactDetailRecord(
        relative_path=relative_path,
        suffix=file_path.suffix,
        artifact_category=artifact_category,
        artifact_name=xml_root.attrib.get("name", "").strip() or file_path.stem,
        metadata_items=[
            f"dsl-version={xml_root.attrib.get('dslVersion', 'unknown')}",
            f"network-count={len(network_nodes)}",
            f"function-block-container-count={len(function_block_nodes)}",
            f"in-port-count={len(in_port_nodes)}",
            f"out-port-count={len(out_port_nodes)}",
        ],
        network_records=network_records,
        group_alias_ports=group_alias_ports,
        variable_records=variable_records,
        status_detail="Safety logic application metadata and network-level counts extracted.",
    )


# Parse Sal Diagram Artifact Detail
def parse_sal_diagram_artifact_detail(
    project_root: Path,
    file_path: Path,
    artifact_category: str,
    diagnostics: list[str],
) -> SafetyProjectArtifactDetailRecord:

    """ Parse Sal Diagram Artifact Detail """

    relative_path = resolve_relative_path(project_root, file_path)

    try:

        xml_root = xml_tree.parse(file_path).getroot()

    except Exception as parse_error:

        diagnostics.append(f"Safety artifact parse warning | {relative_path} | {parse_error}")
        return build_safety_artifact_parse_failure_record(project_root, file_path, artifact_category, parse_error)

    network_shape_count = sum(1 for _ in iter_xml_nodes_by_local_name(xml_root, "networkSwimLane"))
    function_block_shape_count = sum(1 for xml_node in xml_root.iter() if resolve_xml_local_name(xml_node.tag).lower().endswith("shape") and "moniker" not in resolve_xml_local_name(xml_node.tag).lower() and "portshape" not in resolve_xml_local_name(xml_node.tag).lower())
    port_shape_count = sum(1 for xml_node in xml_root.iter() if resolve_xml_local_name(xml_node.tag).lower().endswith("portshape"))
    related_logic_path = resolve_relative_path(
        project_root,
        file_path.parent / file_path.name[:-len(".diagram")],
    )
    diagram_bounds_by_moniker = build_safety_diagram_bounds_by_moniker(xml_root)

    return SafetyProjectArtifactDetailRecord(
        relative_path=relative_path,
        suffix=file_path.suffix,
        artifact_category=artifact_category,
        artifact_name=xml_root.attrib.get("name", "").strip() or file_path.stem,
        metadata_items=[
            f"dsl-version={xml_root.attrib.get('dslVersion', 'unknown')}",
            f"network-shape-count={network_shape_count}",
            f"function-block-shape-count={function_block_shape_count}",
            f"port-shape-count={port_shape_count}",
        ],
        related_paths=[related_logic_path],
        diagram_bounds_by_moniker=diagram_bounds_by_moniker,
        status_detail="Safety diagram layout metadata and shape counts extracted.",
    )


# Parse Sds Artifact Detail
def parse_sds_artifact_detail(
    project_root: Path,
    file_path: Path,
    artifact_category: str,
    diagnostics: list[str],
) -> SafetyProjectArtifactDetailRecord:

    """ Parse Sds Artifact Detail """

    relative_path = resolve_relative_path(project_root, file_path)

    try:

        xml_root = xml_tree.parse(file_path).getroot()

    except Exception as parse_error:

        diagnostics.append(f"Safety artifact parse warning | {relative_path} | {parse_error}")
        return build_safety_artifact_parse_failure_record(project_root, file_path, artifact_category, parse_error)

    io_nodes = list(iter_xml_nodes_by_local_name(xml_root, "IO"))
    alias_device_id = extract_xml_value_by_local_name(xml_root, "SDSID") or ""
    alias_device_io_records = [
        SafetyAliasDeviceIoRecord(
            io_name=extract_xml_value_by_local_name(io_node, "Name") or "Unnamed IO",
            data_type=extract_xml_value_by_local_name(io_node, "DataType") or "",
            bit_size=extract_xml_value_by_local_name(io_node, "BitSize") or "",
            bit_offset_message=extract_xml_value_by_local_name(io_node, "BitOffsMessage") or "",
        )
        for io_node in io_nodes
    ]

    return SafetyProjectArtifactDetailRecord(
        relative_path=relative_path,
        suffix=file_path.suffix,
        artifact_category=artifact_category,
        artifact_name=extract_xml_value_by_local_name(xml_root, "Name") or file_path.stem,
        metadata_items=[
            f"file-format-version={xml_root.attrib.get('FileFormatVersion', 'unknown')}",
            f"alias-type={extract_xml_value_by_local_name(xml_root, 'Type') or 'unknown'}",
            f"alias-subtype={extract_xml_value_by_local_name(xml_root, 'SubType') or 'unknown'}",
            f"vendor-id={extract_xml_value_by_local_name(xml_root, 'VendorId') or 'unknown'}",
            f"io-count={len(io_nodes)}",
        ],
        alias_device_id=alias_device_id,
        alias_device_io_records=alias_device_io_records,
        status_detail="Safety alias-device type metadata and IO count extracted.",
    )


# Parse Safety Xml Artifact Detail
def parse_safety_xml_artifact_detail(
    project_root: Path,
    file_path: Path,
    artifact_category: str,
    diagnostics: list[str],
) -> SafetyProjectArtifactDetailRecord:

    """ Parse Safety Xml Artifact Detail """

    relative_path = resolve_relative_path(project_root, file_path)

    try:

        xml_root = xml_tree.parse(file_path).getroot()

    except Exception as parse_error:

        diagnostics.append(f"Safety artifact parse warning | {relative_path} | {parse_error}")
        return build_safety_artifact_parse_failure_record(project_root, file_path, artifact_category, parse_error)

    xml_root_name = resolve_xml_local_name(xml_root.tag)
    if xml_root_name == "TargetSystemConfig":

        return SafetyProjectArtifactDetailRecord(
            relative_path=relative_path,
            suffix=file_path.suffix,
            artifact_category=artifact_category,
            artifact_name=extract_xml_value_by_local_name(xml_root, "TargetSystemObjectName") or file_path.stem,
            metadata_items=[
                f"target-system-type={extract_xml_value_by_local_name(xml_root, 'TargetSystemType') or 'unknown'}",
                f"target-system-subtype={extract_xml_value_by_local_name(xml_root, 'TargetSystemSubType') or 'unknown'}",
                f"software-version={extract_xml_value_by_local_name(xml_root, 'SoftwareVersion') or 'unknown'}",
                f"fsoe-address={extract_xml_value_by_local_name(xml_root, 'FSOEAddress') or 'unknown'}",
                f"ams-net-id={extract_xml_value_by_local_name(xml_root, 'AmsNetID') or 'unknown'}",
            ],
            status_detail="Safety target-system configuration metadata extracted.",
        )

    return SafetyProjectArtifactDetailRecord(
        relative_path=relative_path,
        suffix=file_path.suffix,
        artifact_category=artifact_category,
        artifact_name=file_path.stem,
        extraction_status="unsupported",
        status_detail=f"Unsupported safety XML root tag: {xml_root_name}",
    )


# Enrich Safety Detail Records With Diagram Data
def enrich_safety_detail_records_with_diagram_data(
    detail_records: list[SafetyProjectArtifactDetailRecord],
) -> list[SafetyProjectArtifactDetailRecord]:

    """ Enrich Safety Detail Records With Diagram Data """

    diagram_bounds_by_logic_path: dict[str, dict[str, str]] = {}
    for detail_record in detail_records:

        if detail_record.artifact_category != "safety-diagram":

            continue

        for related_path in detail_record.related_paths:

            diagram_bounds_by_logic_path[related_path] = dict(detail_record.diagram_bounds_by_moniker)

    enriched_records: list[SafetyProjectArtifactDetailRecord] = []
    for detail_record in detail_records:

        if detail_record.artifact_category != "safety-logic":

            enriched_records.append(detail_record)
            continue

        diagram_bounds_by_moniker = diagram_bounds_by_logic_path.get(detail_record.relative_path, {})
        if not diagram_bounds_by_moniker:

            enriched_records.append(detail_record)
            continue

        enriched_records.append(
            SafetyProjectArtifactDetailRecord(
                relative_path=detail_record.relative_path,
                suffix=detail_record.suffix,
                artifact_category=detail_record.artifact_category,
                artifact_name=detail_record.artifact_name,
                extraction_status=detail_record.extraction_status,
                status_detail=detail_record.status_detail,
                metadata_items=list(detail_record.metadata_items),
                related_paths=list(detail_record.related_paths),
                diagram_bounds_by_moniker=diagram_bounds_by_moniker,
                network_records=apply_diagram_bounds_to_network_records(detail_record.network_records, diagram_bounds_by_moniker),
                group_alias_ports=list(detail_record.group_alias_ports),
                variable_records=list(detail_record.variable_records),
            )
        )

    return enriched_records


# Apply Diagram Bounds To Network Records
def apply_diagram_bounds_to_network_records(
    network_records: list[SafetyNetworkRecord],
    diagram_bounds_by_moniker: dict[str, str],
) -> list[SafetyNetworkRecord]:

    """ Apply Diagram Bounds To Network Records """

    updated_network_records: list[SafetyNetworkRecord] = []
    for network_record in network_records:

        updated_function_blocks: list[SafetyFunctionBlockRecord] = []
        for function_block_record in network_record.function_blocks:

            updated_function_blocks.append(
                SafetyFunctionBlockRecord(
                    instance_name=function_block_record.instance_name,
                    function_name=function_block_record.function_name,
                    order_of_execution=function_block_record.order_of_execution,
                    absolute_bounds=diagram_bounds_by_moniker.get(
                        f"{network_record.network_moniker_name}/{function_block_record.instance_name}",
                        "",
                    ),
                    in_ports=apply_diagram_bounds_to_port_records(function_block_record.in_ports, diagram_bounds_by_moniker),
                    out_ports=apply_diagram_bounds_to_port_records(function_block_record.out_ports, diagram_bounds_by_moniker),
                    parameter_ports=apply_diagram_bounds_to_port_records(function_block_record.parameter_ports, diagram_bounds_by_moniker),
                )
            )

        updated_network_records.append(
            SafetyNetworkRecord(
                network_name=network_record.network_name,
                network_moniker_name=network_record.network_moniker_name,
                absolute_bounds=diagram_bounds_by_moniker.get(network_record.network_moniker_name, ""),
                function_blocks=updated_function_blocks,
            )
        )

    return updated_network_records


# Apply Diagram Bounds To Port Records
def apply_diagram_bounds_to_port_records(
    port_records: list[SafetyPortRecord],
    diagram_bounds_by_moniker: dict[str, str],
) -> list[SafetyPortRecord]:

    """ Apply Diagram Bounds To Port Records """

    return [
        SafetyPortRecord(
            port_name=port_record.port_name,
            port_kind=port_record.port_kind,
            moniker_name=port_record.moniker_name,
            port_num=port_record.port_num,
            object_index=port_record.object_index,
            var_id=port_record.var_id,
            channel_interface=port_record.channel_interface,
            replacement_value=port_record.replacement_value,
            timing=port_record.timing,
            absolute_bounds=diagram_bounds_by_moniker.get(port_record.moniker_name, ""),
        )
        for port_record in port_records
    ]


# Build Safety Network Records
def build_safety_network_records(xml_root: xml_tree.Element) -> list[SafetyNetworkRecord]:

    """ Build Safety Network Records """

    network_records: list[SafetyNetworkRecord] = []
    for network_node in iter_xml_nodes_by_local_name(xml_root, "Network"):

        network_name = network_node.attrib.get("networkName", "").strip() or network_node.attrib.get("name", "").strip() or "Unnamed Network"
        network_moniker_name = f"//{network_name}"
        function_block_records: list[SafetyFunctionBlockRecord] = []

        for function_block_node in network_node.iter():

            local_name = resolve_xml_local_name(function_block_node.tag)
            if not local_name.startswith("fB"):

                continue

            function_block_records.append(build_safety_function_block_record(function_block_node))

        network_records.append(
            SafetyNetworkRecord(
                network_name=network_name,
                network_moniker_name=network_moniker_name,
                function_blocks=sorted(
                    function_block_records,
                    key=lambda record: (
                        int(record.order_of_execution) if record.order_of_execution.isdigit() else 999999,
                        record.instance_name.lower(),
                    ),
                ),
            )
        )

    return network_records


# Build Safety Function Block Record
def build_safety_function_block_record(function_block_node: xml_tree.Element) -> SafetyFunctionBlockRecord:

    """ Build Safety Function Block Record """

    return SafetyFunctionBlockRecord(
        instance_name=function_block_node.attrib.get("instanceName", "").strip() or function_block_node.attrib.get("name", "").strip() or "Unnamed FB",
        function_name=function_block_node.attrib.get("functionName", "").strip() or resolve_xml_local_name(function_block_node.tag),
        order_of_execution=function_block_node.attrib.get("orderOfExecution", "").strip(),
        in_ports=build_safety_port_records(function_block_node, "inPort"),
        out_ports=build_safety_port_records(function_block_node, "outPort"),
        parameter_ports=build_safety_port_records(function_block_node, "parameterPort"),
    )


# Build Safety Port Records
def build_safety_port_records(function_block_node: xml_tree.Element, port_tag_name: str) -> list[SafetyPortRecord]:

    """ Build Safety Port Records """

    port_records: list[SafetyPortRecord] = []
    for port_node in iter_xml_nodes_by_local_name(function_block_node, port_tag_name):

        moniker_name = resolve_safety_moniker_name(port_node)
        port_records.append(
            SafetyPortRecord(
                port_name=port_node.attrib.get("portName", "").strip() or port_node.attrib.get("name", "").strip() or "Unnamed Port",
                port_kind=port_tag_name,
                moniker_name=moniker_name,
                port_num=port_node.attrib.get("portNum", "").strip(),
                object_index=port_node.attrib.get("objectIndex", "").strip(),
                var_id=port_node.attrib.get("varId", "").strip(),
                channel_interface=port_node.attrib.get("channelInterface", "").strip(),
                replacement_value=port_node.attrib.get("replacementValue", "").strip(),
                timing=port_node.attrib.get("timing", "").strip(),
            )
        )

    return port_records


# Build Safety Group Alias Port Records
def build_safety_group_alias_port_records(xml_root: xml_tree.Element) -> list[SafetyGroupAliasPortRecord]:

    """ Build Safety Group Alias Port Records """

    group_alias_port_records: list[SafetyGroupAliasPortRecord] = []
    for port_node in iter_xml_nodes_by_local_name(xml_root, "twinSAFEGroupAliasPort"):

        port_name = port_node.attrib.get("portName", "").strip() or port_node.attrib.get("name", "").strip()
        if not port_name:

            continue

        group_alias_port_records.append(
            SafetyGroupAliasPortRecord(
                port_name=port_name,
                group_moniker_name=f"//{port_name}",
                sds_id=port_node.attrib.get("sdsId", "").strip(),
                channel_id=port_node.attrib.get("channelId", "").strip(),
                function_id=port_node.attrib.get("functionId", "").strip(),
            )
        )

    return group_alias_port_records


# Build Safety Variable Records
def build_safety_variable_records(xml_root: xml_tree.Element) -> list[SafetyVariableRecord]:

    """ Build Safety Variable Records """

    variable_records: list[SafetyVariableRecord] = []
    for variable_node in iter_xml_nodes_by_local_name(xml_root, "variable"):

        variable_records.append(
            SafetyVariableRecord(
                variable_name=variable_node.attrib.get("name", "").strip() or "Unnamed Variable",
                is_local=variable_node.attrib.get("isLocal", "").strip().lower() == "true",
                source_usages=build_safety_variable_usage_records(variable_node, "sourceUsages"),
                target_usages=build_safety_variable_usage_records(variable_node, "targetUsages"),
            )
        )

    return variable_records


# Build Safety Variable Usage Records
def build_safety_variable_usage_records(
    variable_node: xml_tree.Element,
    usage_section_name: str,
) -> list[SafetyVariableUsageRecord]:

    """ Build Safety Variable Usage Records """

    usage_records: list[SafetyVariableUsageRecord] = []
    seen_usage_keys: set[tuple[str, str, str, str, str]] = set()
    for usage_section in iter_xml_nodes_by_local_name(variable_node, usage_section_name):

        for usage_node in usage_section.iter():

            local_name = resolve_xml_local_name(usage_node.tag)
            if local_name == "aliasDeviceIoUsage":

                usage_record = SafetyVariableUsageRecord(
                    usage_kind="alias-device-io",
                    sds_id=usage_node.attrib.get("sdsId", "").strip(),
                    channel_id=usage_node.attrib.get("channelId", "").strip(),
                    function_id=usage_node.attrib.get("functionId", "").strip(),
                )
            elif local_name == "fbPortUsage":

                usage_record = SafetyVariableUsageRecord(
                    usage_kind="function-block-port",
                    reference_name=resolve_safety_moniker_name(usage_node),
                )
            elif local_name == "groupPortUsage":

                usage_record = SafetyVariableUsageRecord(
                    usage_kind="group-port",
                    reference_name=resolve_safety_moniker_name(usage_node),
                )
            else:

                continue

            usage_key = (
                usage_record.usage_kind,
                usage_record.reference_name,
                usage_record.sds_id,
                usage_record.channel_id,
                usage_record.function_id,
            )
            if usage_key in seen_usage_keys:

                continue

            seen_usage_keys.add(usage_key)
            usage_records.append(usage_record)

    return usage_records


# Build Safety Diagram Bounds By Moniker
def build_safety_diagram_bounds_by_moniker(xml_root: xml_tree.Element) -> dict[str, str]:

    """ Build Safety Diagram Bounds By Moniker """

    diagram_bounds_by_moniker: dict[str, str] = {}
    for xml_node in xml_root.iter():

        absolute_bounds = xml_node.attrib.get("absoluteBounds", "").strip()
        if not absolute_bounds:

            continue

        for child_node in xml_node:

            local_name = resolve_xml_local_name(child_node.tag)
            if not local_name.endswith("Moniker"):

                continue

            moniker_name = child_node.attrib.get("name", "").strip()
            if moniker_name:

                diagram_bounds_by_moniker[moniker_name] = absolute_bounds

    return diagram_bounds_by_moniker


# Resolve Safety Moniker Name
def resolve_safety_moniker_name(xml_node: xml_tree.Element) -> str:

    """ Resolve Safety Moniker Name """

    for descendant_node in xml_node.iter():

        local_name = resolve_xml_local_name(descendant_node.tag)
        if not local_name.endswith("Moniker"):

            continue

        moniker_name = descendant_node.attrib.get("name", "").strip()
        if moniker_name:

            return moniker_name

    return ""


# Build Safety Artifact Parse Failure Record
def build_safety_artifact_parse_failure_record(
    project_root: Path,
    file_path: Path,
    artifact_category: str,
    parse_error: Exception,
) -> SafetyProjectArtifactDetailRecord:

    """ Build Safety Artifact Parse Failure Record """

    return SafetyProjectArtifactDetailRecord(
        relative_path=resolve_relative_path(project_root, file_path),
        suffix=file_path.suffix,
        artifact_category=artifact_category,
        artifact_name=file_path.stem,
        extraction_status="parse-failed",
        status_detail=str(parse_error),
    )


# Discover Drive Manager Artifact Details
def discover_drive_manager_artifact_details(
    project_root: Path,
    diagnostics: list[str],
) -> list[DriveManagerArtifactDetailRecord]:

    """ Discover Drive Manager Artifact Details """

    detail_records: list[DriveManagerArtifactDetailRecord] = []

    for file_path in sorted(project_root.rglob("*")):

        if not file_path.is_file():

            continue

        artifact_suffix = resolve_project_surface_suffix(file_path)
        artifact_category = PROJECT_SURFACE_SUFFIX_CATEGORY_MAP.get(artifact_suffix)
        if artifact_category not in {
            "drive-manager-project",
            "drive-manager-drive",
        }:

            continue

        detail_records.append(parse_drive_manager_artifact_detail_record(project_root, file_path, artifact_suffix, artifact_category, diagnostics))

    return detail_records


# Parse Drive Manager Artifact Detail Record
def parse_drive_manager_artifact_detail_record(
    project_root: Path,
    file_path: Path,
    artifact_suffix: str,
    artifact_category: str,
    diagnostics: list[str],
) -> DriveManagerArtifactDetailRecord:

    """ Parse Drive Manager Artifact Detail Record """

    if artifact_suffix == ".tcdmproj":

        return parse_tcdmproj_artifact_detail(project_root, file_path, artifact_category, diagnostics)

    if artifact_suffix == ".tcdmdrv":

        return parse_tcdmdrv_artifact_detail(project_root, file_path, artifact_category, diagnostics)

    return DriveManagerArtifactDetailRecord(
        relative_path=resolve_relative_path(project_root, file_path),
        suffix=artifact_suffix,
        artifact_category=artifact_category,
        artifact_name=file_path.stem,
        extraction_status="unsupported",
        status_detail="No detail parser is available for this Drive Manager artifact.",
    )


# Parse Tcdmproj Artifact Detail
def parse_tcdmproj_artifact_detail(
    project_root: Path,
    file_path: Path,
    artifact_category: str,
    diagnostics: list[str],
) -> DriveManagerArtifactDetailRecord:

    """ Parse Tcdmproj Artifact Detail """

    relative_path = resolve_relative_path(project_root, file_path)

    try:

        xml_root = xml_tree.parse(file_path).getroot()

    except Exception as parse_error:

        diagnostics.append(f"Drive Manager artifact parse warning | {relative_path} | {parse_error}")
        return build_drive_manager_artifact_parse_failure_record(project_root, file_path, artifact_category, parse_error)

    included_drive_paths: list[str] = []
    dependent_paths: list[str] = []
    io_item_paths: list[str] = []

    for content_node in iter_xml_nodes_by_local_name(xml_root, "Content"):

        include_path = normalize_embedded_relative_path(content_node.attrib.get("Include", ""))
        dependent_path = normalize_embedded_relative_path(extract_xml_child_text_by_local_name(content_node, "DependentUpon"))
        io_item_path = extract_xml_child_text_by_local_name(content_node, "IoItemPathName").strip()

        if include_path:

            included_drive_paths.append(include_path)

        if dependent_path:

            dependent_paths.append(dependent_path)

        if io_item_path:

            io_item_paths.append(io_item_path)

    return DriveManagerArtifactDetailRecord(
        relative_path=relative_path,
        suffix=file_path.suffix,
        artifact_category=artifact_category,
        artifact_name=extract_xml_value_by_local_name(xml_root, "Name") or file_path.stem,
        metadata_items=[
            f"schema-version={extract_xml_value_by_local_name(xml_root, 'SchemaVersion') or 'unknown'}",
            f"drive-entry-count={len(included_drive_paths)}",
            f"dependent-drive-count={len(dependent_paths)}",
            f"io-item-path-count={len(io_item_paths)}",
        ],
        related_paths=deduplicate_preserve_order(included_drive_paths),
        status_detail="Drive Manager project metadata and referenced drive-file entries extracted.",
    )


# Parse Tcdmdrv Artifact Detail
def parse_tcdmdrv_artifact_detail(
    project_root: Path,
    file_path: Path,
    artifact_category: str,
    diagnostics: list[str],
) -> DriveManagerArtifactDetailRecord:

    """ Parse Tcdmdrv Artifact Detail """

    relative_path = resolve_relative_path(project_root, file_path)

    try:

        xml_root = xml_tree.parse(file_path).getroot()

    except Exception as parse_error:

        diagnostics.append(f"Drive Manager artifact parse warning | {relative_path} | {parse_error}")
        return build_drive_manager_artifact_parse_failure_record(project_root, file_path, artifact_category, parse_error)

    tree_item_name = extract_xml_value_by_local_name(xml_root, "ItemName") or file_path.stem
    tc_drive_node = next(iter_xml_nodes_by_local_name(xml_root, "TcDMDrive"), None)
    tc_link_node = next(iter_xml_nodes_by_local_name(xml_root, "TcLink"), None)

    related_paths: list[str] = []
    tc_project_path = extract_xml_child_text_by_local_name(tc_link_node, "TcPrjPath").strip() if tc_link_node is not None else ""
    if tc_project_path:

        related_paths.append(normalize_embedded_relative_path(tc_project_path))

    parent_drive_name = file_path.parent.name if file_path.parent != project_root else ""
    if parent_drive_name and file_path.parent != project_root / file_path.parent.name:

        related_paths.append(parent_drive_name)

    drive_section_records = build_drive_manager_section_records(tc_drive_node) if tc_drive_node is not None else []
    io_item_path = extract_xml_child_text_by_local_name(tc_link_node, "IoItemPathName").strip() if tc_link_node is not None else ""

    return DriveManagerArtifactDetailRecord(
        relative_path=relative_path,
        suffix=file_path.suffix,
        artifact_category=artifact_category,
        artifact_name=tree_item_name,
        metadata_items=[
            f"item-id={extract_xml_value_by_local_name(xml_root, 'ItemId') or 'unknown'}",
            f"item-subtype={extract_xml_value_by_local_name(xml_root, 'ItemSubTypeName') or 'unknown'}",
            f"child-count={extract_xml_value_by_local_name(xml_root, 'ChildCount') or 'unknown'}",
            f"drive-module-type={extract_xml_child_text_by_local_name(tc_drive_node, 'DriveModuleType').strip() if tc_drive_node is not None else 'unknown'}",
            f"order-code={extract_xml_child_text_by_local_name(tc_drive_node, 'OrderCode').strip() if tc_drive_node is not None else 'unknown'}",
            f"io-item-path={io_item_path or 'unknown'}",
        ],
        related_paths=deduplicate_preserve_order(related_paths),
        linked_tc_project_path=normalize_embedded_relative_path(tc_project_path) if tc_project_path else "",
        io_item_path=io_item_path,
        drive_section_records=drive_section_records,
        status_detail="Drive Manager tree-item metadata and TwinCAT linkage fields extracted.",
    )


# Build Drive Manager Artifact Parse Failure Record
def build_drive_manager_artifact_parse_failure_record(
    project_root: Path,
    file_path: Path,
    artifact_category: str,
    parse_error: Exception,
) -> DriveManagerArtifactDetailRecord:

    """ Build Drive Manager Artifact Parse Failure Record """

    return DriveManagerArtifactDetailRecord(
        relative_path=resolve_relative_path(project_root, file_path),
        suffix=file_path.suffix,
        artifact_category=artifact_category,
        artifact_name=file_path.stem,
        extraction_status="parse-failed",
        status_detail=str(parse_error),
    )


# Build Drive Manager Section Records
def build_drive_manager_section_records(parent_node: xml_tree.Element | None) -> list[DriveManagerSectionRecord]:

    """ Build Drive Manager Section Records """

    if parent_node is None:

        return []

    section_records: list[DriveManagerSectionRecord] = []
    for child_node in parent_node:

        section_record = build_drive_manager_section_record(child_node, "")
        if section_record is not None:

            section_records.append(section_record)

    return section_records


# Build Drive Manager Section Record
def build_drive_manager_section_record(
    xml_node: xml_tree.Element,
    parent_path: str,
) -> DriveManagerSectionRecord | None:

    """ Build Drive Manager Section Record """

    local_name = resolve_xml_local_name(xml_node.tag)
    if local_name in {"SortId", "DriveModuleType", "OrderCode", "Name", "FirmwareVersion", "BootloaderVersion", "CatalogNo", "HardwareVersion", "SerialNr", "ProductRevision", "HasDualUseInfo", "OperatingFrequencyLimitation"}:

        return None

    section_name = resolve_drive_manager_section_name(xml_node)
    section_path = f"{parent_path}/{section_name}" if parent_path else section_name
    attribute_items = [f"{attribute_name}={attribute_value}" for attribute_name, attribute_value in sorted(xml_node.attrib.items()) if attribute_value.strip()]

    parameter_records: list[DriveManagerParameterRecord] = []
    child_sections: list[DriveManagerSectionRecord] = []

    for child_node in xml_node:

        child_local_name = resolve_xml_local_name(child_node.tag)
        parameter_record = try_build_drive_manager_parameter_record(child_node)
        if parameter_record is not None:

            parameter_records.append(parameter_record)
            continue

        if child_local_name == "Name":

            continue

        child_section_record = build_drive_manager_section_record(child_node, section_path)
        if child_section_record is not None:

            child_sections.append(child_section_record)

    direct_text = (xml_node.text or "").strip()
    if direct_text and not child_sections and not parameter_records:

        parameter_records.append(
            DriveManagerParameterRecord(
                parameter_name=local_name,
                parameter_value=direct_text,
            )
        )

    if not attribute_items and not parameter_records and not child_sections:

        return None

    return DriveManagerSectionRecord(
        section_name=section_name,
        section_path=section_path,
        attributes=attribute_items,
        parameter_records=parameter_records,
        child_sections=child_sections,
    )


# Try Build Drive Manager Parameter Record
def try_build_drive_manager_parameter_record(xml_node: xml_tree.Element) -> DriveManagerParameterRecord | None:

    """ Try Build Drive Manager Parameter Record """

    local_name = resolve_xml_local_name(xml_node.tag)
    if local_name == "Parameter":

        property_name = extract_xml_child_text_by_local_name(xml_node, "PropertyName").strip()
        property_value = extract_xml_child_text_by_local_name(xml_node, "Value").strip()
        if property_name:

            return DriveManagerParameterRecord(
                parameter_name=property_name,
                parameter_value=property_value or "-",
            )

        return None

    if list(xml_node):

        return None

    node_text = (xml_node.text or "").strip()
    if not node_text:

        return None

    return DriveManagerParameterRecord(
        parameter_name=local_name,
        parameter_value=node_text,
    )


# Resolve Drive Manager Section Name
def resolve_drive_manager_section_name(xml_node: xml_tree.Element) -> str:

    """ Resolve Drive Manager Section Name """

    local_name = resolve_xml_local_name(xml_node.tag)
    if local_name == "Channel" and xml_node.attrib.get("ChnId", "").strip():

        return f"Channel {xml_node.attrib.get('ChnId', '').strip()}"

    if local_name == "Block" and xml_node.attrib.get("Id", "").strip():

        return f"Block {xml_node.attrib.get('Id', '').strip()}"

    node_name = extract_xml_child_text_by_local_name(xml_node, "Name").strip()
    if node_name and node_name.lower() != local_name.lower():

        return f"{local_name}: {node_name}"

    return local_name


# Discover Scope Artifact Details
def discover_scope_artifact_details(
    project_root: Path,
    diagnostics: list[str],
) -> list[ScopeArtifactDetailRecord]:

    """ Discover Scope Artifact Details """

    detail_records: list[ScopeArtifactDetailRecord] = []

    for file_path in sorted(project_root.rglob("*")):

        if not file_path.is_file():

            continue

        artifact_suffix = resolve_project_surface_suffix(file_path)
        artifact_category = PROJECT_SURFACE_SUFFIX_CATEGORY_MAP.get(artifact_suffix)
        if artifact_category not in {
            "scope-project",
            "scope-configuration",
        }:

            continue

        detail_records.append(parse_scope_artifact_detail_record(project_root, file_path, artifact_suffix, artifact_category, diagnostics))

    return detail_records


# Parse Scope Artifact Detail Record
def parse_scope_artifact_detail_record(
    project_root: Path,
    file_path: Path,
    artifact_suffix: str,
    artifact_category: str,
    diagnostics: list[str],
) -> ScopeArtifactDetailRecord:

    """ Parse Scope Artifact Detail Record """

    if artifact_suffix == ".tcmproj":

        return parse_tcmproj_artifact_detail(project_root, file_path, artifact_category, diagnostics)

    if artifact_suffix == ".tcscopex":

        return parse_tcscopex_artifact_detail(project_root, file_path, artifact_category, diagnostics)

    return ScopeArtifactDetailRecord(
        relative_path=resolve_relative_path(project_root, file_path),
        suffix=artifact_suffix,
        artifact_category=artifact_category,
        artifact_name=file_path.stem,
        extraction_status="unsupported",
        status_detail="No detail parser is available for this Scope artifact.",
    )


# Parse Tcmproj Artifact Detail
def parse_tcmproj_artifact_detail(
    project_root: Path,
    file_path: Path,
    artifact_category: str,
    diagnostics: list[str],
) -> ScopeArtifactDetailRecord:

    """ Parse Tcmproj Artifact Detail """

    relative_path = resolve_relative_path(project_root, file_path)

    try:

        xml_root = xml_tree.parse(file_path).getroot()

    except Exception as parse_error:

        diagnostics.append(f"Scope artifact parse warning | {relative_path} | {parse_error}")
        return build_scope_artifact_parse_failure_record(project_root, file_path, artifact_category, parse_error)

    included_scope_paths: list[str] = []
    for content_node in iter_xml_nodes_by_local_name(xml_root, "Content"):

        include_path = normalize_embedded_relative_path(content_node.attrib.get("Include", ""))
        if include_path:

            included_scope_paths.append(include_path)

    return ScopeArtifactDetailRecord(
        relative_path=relative_path,
        suffix=file_path.suffix,
        artifact_category=artifact_category,
        artifact_name=extract_xml_value_by_local_name(xml_root, "Name") or file_path.stem,
        metadata_items=[
            f"assembly-name={extract_xml_value_by_local_name(xml_root, 'AssemblyName') or 'unknown'}",
            f"scope-entry-count={len(included_scope_paths)}",
        ],
        related_paths=deduplicate_preserve_order(included_scope_paths),
        status_detail="Scope project metadata and referenced scope-configuration files extracted.",
    )


# Parse Tcscopex Artifact Detail
def parse_tcscopex_artifact_detail(
    project_root: Path,
    file_path: Path,
    artifact_category: str,
    diagnostics: list[str],
) -> ScopeArtifactDetailRecord:

    """ Parse Tcscopex Artifact Detail """

    relative_path = resolve_relative_path(project_root, file_path)

    try:

        xml_root = xml_tree.parse(file_path).getroot()

    except Exception as parse_error:

        diagnostics.append(f"Scope artifact parse warning | {relative_path} | {parse_error}")
        return build_scope_artifact_parse_failure_record(project_root, file_path, artifact_category, parse_error)

    symbol_count = sum(1 for _ in iter_xml_nodes_by_local_name(xml_root, "Symbol"))
    submember_count = sum(1 for _ in iter_xml_nodes_by_local_name(xml_root, "SubMember"))
    transformation_count = sum(1 for _ in iter_xml_nodes_by_local_name(xml_root, "Transformation"))
    enabled_count = sum(1 for xml_node in iter_xml_nodes_by_local_name(xml_root, "Enabled") if (xml_node.text or "").strip().lower() == "true")
    scope_signal_names = deduplicate_preserve_order(
        [
            extract_xml_value_by_local_name(signal_node, "Name")
            for signal_node in iter_xml_nodes_by_local_name(xml_root, "AdsAcquisition")
            if extract_xml_value_by_local_name(signal_node, "Name")
        ]
    )
    scope_description = build_scope_description(scope_signal_names, symbol_count, transformation_count, enabled_count)

    return ScopeArtifactDetailRecord(
        relative_path=relative_path,
        suffix=file_path.suffix,
        artifact_category=artifact_category,
        artifact_name=extract_xml_child_text_by_local_name(xml_root, "Name").strip()
        or extract_xml_child_text_by_local_name(xml_root, "Title").strip()
        or file_path.stem,
        metadata_items=[
            f"assembly-name={xml_root.attrib.get('AssemblyName', 'unknown')}",
            f"autosave-mode={extract_xml_value_by_local_name(xml_root, 'AutoSaveMode') or 'unknown'}",
            f"autodelete-mode={extract_xml_value_by_local_name(xml_root, 'AutoDeleteMode') or 'unknown'}",
            f"symbol-count={symbol_count}",
            f"submember-count={submember_count}",
            f"transformation-count={transformation_count}",
            f"enabled-flag-count={enabled_count}",
        ],
        scope_signal_names=scope_signal_names,
        scope_description=scope_description,
        status_detail="Scope configuration metadata and signal-structure counts extracted.",
    )


# Build Scope Artifact Parse Failure Record
def build_scope_artifact_parse_failure_record(
    project_root: Path,
    file_path: Path,
    artifact_category: str,
    parse_error: Exception,
) -> ScopeArtifactDetailRecord:

    """ Build Scope Artifact Parse Failure Record """

    return ScopeArtifactDetailRecord(
        relative_path=resolve_relative_path(project_root, file_path),
        suffix=file_path.suffix,
        artifact_category=artifact_category,
        artifact_name=file_path.stem,
        extraction_status="parse-failed",
        status_detail=str(parse_error),
    )


# Build Scope Description
def build_scope_description(
    scope_signal_names: list[str],
    symbol_count: int,
    transformation_count: int,
    enabled_count: int,
) -> str:

    """ Build Scope Description """

    if scope_signal_names:

        preview_signal_names = ", ".join(scope_signal_names[:3])
        remaining_signal_count = max(len(scope_signal_names) - 3, 0)
        if remaining_signal_count > 0:

            preview_signal_names += f", and {remaining_signal_count} more"

        return (
            f"Demonstrative scope configuration covering {len(scope_signal_names)} named signals such as "
            f"{preview_signal_names}, with {enabled_count} enabled entries and {transformation_count} transformations."
        )

    return (
        f"Scope configuration with {symbol_count} symbol references, {enabled_count} enabled entries, "
        f"and {transformation_count} transformations."
    )


# Discover Library Dependencies
def discover_library_dependencies(
    project_root: Path,
    diagnostics: list[str],
) -> list[TwinCATLibraryDependencyRecord]:

    """ Discover Library Dependencies """

    discovered_records: dict[tuple[str, str, str], TwinCATLibraryDependencyRecord] = {}

    for plc_project_path in sorted(project_root.rglob("*.plcproj")):

        relative_path = resolve_relative_path(project_root, plc_project_path)

        try:

            xml_root = xml_tree.parse(plc_project_path).getroot()

        except Exception as parse_error:

            diagnostics.append(f"Project artifact parse warning | {relative_path} | {parse_error}")
            continue

        for placeholder_node in iter_xml_nodes_by_local_name(xml_root, "PlaceholderReference"):

            library_name = placeholder_node.attrib.get("Include", "").strip()
            namespace_name = extract_xml_child_text_by_local_name(placeholder_node, "Namespace").strip()
            default_resolution = extract_xml_child_text_by_local_name(placeholder_node, "DefaultResolution").strip()
            vendor_name = resolve_vendor_name(default_resolution)
            if not library_name:

                continue

            dependency_key = (library_name, namespace_name, default_resolution)
            discovered_records[dependency_key] = TwinCATLibraryDependencyRecord(
                library_name=library_name,
                source_relative_path=relative_path,
                namespace_name=namespace_name,
                default_resolution=default_resolution,
                vendor_name=vendor_name,
            )

    return sorted(
        discovered_records.values(),
        key=lambda library_record: (
            library_record.library_name.lower(),
            library_record.namespace_name.lower(),
            library_record.source_relative_path.lower(),
        ),
    )


# Discover Extra Artifacts
def discover_extra_artifacts(
    project_root: Path,
    diagnostics: list[str],
) -> list[ProjectExtraArtifactRecord]:

    """ Discover Extra Artifacts """

    extra_artifact_records: list[ProjectExtraArtifactRecord] = []

    for file_path in sorted(project_root.rglob("*")):

        if not file_path.is_file():

            continue

        suffix = file_path.suffix.lower()
        language_entry = EXTRA_ARTIFACT_SUFFIX_LANGUAGE_MAP.get(suffix)
        if language_entry is None:

            continue

        artifact_language, artifact_kind = language_entry
        extra_artifact_records.append(
            ProjectExtraArtifactRecord(
                relative_path=resolve_relative_path(project_root, file_path),
                suffix=suffix,
                artifact_language=artifact_language,
                artifact_kind=artifact_kind,
                artifact_name=file_path.stem,
                folder_path=resolve_relative_path(project_root, file_path.parent) if file_path.parent != project_root else "",
            )
        )

    return extra_artifact_records


# Resolve Project Surface Suffix
def resolve_project_surface_suffix(file_path: Path) -> str:

    """ Resolve Project Surface Suffix """

    normalized_name = file_path.name.lower()
    if normalized_name.endswith(".sal.diagram"):

        return ".sal.diagram"

    normalized_suffix = file_path.suffix.lower()
    if normalized_suffix == ".xml" and is_safety_xml_artifact(file_path):

        return ".xml"

    return normalized_suffix


# Is Safety Xml Artifact
def is_safety_xml_artifact(file_path: Path) -> bool:

    """ Is Safety Xml Artifact """

    normalized_parts = [path_part.lower() for path_part in file_path.parts]
    return "progsafety" in normalized_parts or file_path.name.lower() == "targetsystemconfig.xml"


# Is PlcOpen Candidate Artifact
def is_plcopen_candidate_artifact(file_path: Path) -> bool:

    """ Is PlcOpen Candidate Artifact """

    normalized_name = file_path.name.lower()
    normalized_parts = [path_part.lower() for path_part in file_path.parts]
    if normalized_name in PLCOPEN_CANDIDATE_FILENAMES:

        return True

    if "plcopen" in normalized_name:

        return True

    if any("plcopen" in path_part for path_part in normalized_parts[:-1]):

        return True

    return False


# Resolve Vendor Name
def resolve_vendor_name(default_resolution: str) -> str:

    """ Resolve Vendor Name """

    vendor_match = re.search(r"\(([^()]+)\)\s*$", default_resolution)
    if vendor_match is None:

        return ""

    return vendor_match.group(1).strip()


# Iterate Xml Nodes By Local Name
def iter_xml_nodes_by_local_name(xml_root: xml_tree.Element, local_name: str):

    """ Iterate Xml Nodes By Local Name """

    for xml_node in xml_root.iter():

        if resolve_xml_local_name(xml_node.tag) == local_name:

            yield xml_node


# Extract Xml Child Text By Local Name
def extract_xml_child_text_by_local_name(xml_node: xml_tree.Element, child_local_name: str) -> str:

    """ Extract Xml Child Text By Local Name """

    for child_node in xml_node:

        if resolve_xml_local_name(child_node.tag) == child_local_name:

            return child_node.text or ""

    return ""


# Resolve Xml Local Name
def resolve_xml_local_name(xml_tag: str) -> str:

    """ Resolve Xml Local Name """

    if "}" not in xml_tag:

        return xml_tag

    return xml_tag.rsplit("}", 1)[-1]


# Extract Xml Value By Local Name
def extract_xml_value_by_local_name(xml_root: xml_tree.Element, local_name: str) -> str:

    """ Extract Xml Value By Local Name """

    for xml_node in iter_xml_nodes_by_local_name(xml_root, local_name):

        return (xml_node.text or "").strip()

    return ""


# Normalize Embedded Relative Path
def normalize_embedded_relative_path(path_text: str) -> str:

    """ Normalize Embedded Relative Path """

    return path_text.strip().replace("\\", "/")


# Deduplicate Preserve Order
def deduplicate_preserve_order(items: list[str]) -> list[str]:

    """ Deduplicate Preserve Order """

    deduplicated_items: list[str] = []
    seen_items: set[str] = set()

    for item in items:

        if not item or item in seen_items:

            continue

        seen_items.add(item)
        deduplicated_items.append(item)

    return deduplicated_items


# Extract File Record
def extract_file_record(project_root: Path, file_path: Path, diagnostics: list[str]) -> TwinCATFileRecord:

    """ Extract File Record """

    relative_path = resolve_relative_path(project_root, file_path)
    folder_path = relative_path.rsplit("/", 1)[0] if "/" in relative_path else "root"
    top_level_group = relative_path.split("/", 1)[0] if "/" in relative_path else "root"

    # Parse XML Envelope
    try:

        xml_root = xml_tree.parse(file_path).getroot()

    except Exception as parse_error:

        diagnostics.append(f"Failed to parse XML envelope | {relative_path} | {parse_error}")
        return TwinCATFileRecord(
            relative_path=relative_path,
            folder_path=folder_path,
            suffix=file_path.suffix,
            extraction_status="xml-parse-failed",
            container_tag="Unknown",
            object_name=file_path.stem,
            top_level_group=top_level_group,
            implementation_present=False,
            implementation_text="",
            declaration_preview="",
            status_detail="XML envelope parsing failed.",
        )

    # Resolve Container
    container_node = find_container_node(xml_root)
    if container_node is None:

        diagnostics.append(f"Supported TwinCAT file has no recognized XML container | {relative_path}")
        return TwinCATFileRecord(
            relative_path=relative_path,
            suffix=file_path.suffix,
            extraction_status="container-unsupported",
            container_tag="Unknown",
            object_name=file_path.stem,
            top_level_group=top_level_group,
            implementation_present=False,
            implementation_text="",
            declaration_preview="",
            status_detail="No supported POU, DUT, GVL, or EnumerationTextList container was found in the XML envelope.",
        )

    container_tag = container_node.tag
    object_name = container_node.attrib.get("Name", file_path.stem)

    # Resolve Declaration And Implementation
    declaration_text = extract_node_text(container_node, "Declaration")
    implementation_text = extract_implementation_text(container_node)
    implementation_present = bool(implementation_text.strip())
    declaration_preview = build_declaration_preview(declaration_text)
    parsed_declaration = parse_declaration_text(declaration_text, object_name)
    pou_method_records = extract_pou_method_records(container_node, relative_path, diagnostics)
    pou_action_records = extract_pou_action_records(container_node)

    # Record Parser Diagnostics
    for parser_diagnostic in parsed_declaration.parser_diagnostics:

        diagnostics.append(f"Declaration parser fallback | {relative_path} | {parser_diagnostic}")

    return TwinCATFileRecord(
        relative_path=relative_path,
        folder_path=folder_path,
        suffix=file_path.suffix,
        extraction_status="extracted",
        container_tag=container_tag,
        object_name=object_name,
        top_level_group=top_level_group,
        implementation_present=implementation_present,
        implementation_text=implementation_text,
        declaration_preview=declaration_preview,
        status_detail="Lightweight XML envelope extraction completed successfully.",
        parsed_declaration=parsed_declaration,
        pou_method_records=pou_method_records,
        pou_action_records=pou_action_records,
    )


# Attach File Semantic Summaries
def attach_file_semantic_summaries(
    file_records: list[TwinCATFileRecord],
    normalized_symbols: list,
    diagnostics: list[str],
) -> list[TwinCATFileRecord]:

    """ Attach File Semantic Summaries """

    normalized_symbol_map = {
        normalized_symbol.source_relative_path: normalized_symbol
        for normalized_symbol in normalized_symbols
    }
    enriched_file_records: list[TwinCATFileRecord] = []

    for file_record in file_records:

        normalized_symbol = normalized_symbol_map.get(file_record.relative_path)
        file_semantic_summary = build_aggregated_file_semantic_summary(file_record, normalized_symbol, normalized_symbols)

        if file_semantic_summary.clarification_needed:

            diagnostics.append(
                f"File semantic clarification needed | {file_record.relative_path} | {file_semantic_summary.clarification_reason}"
            )

        enriched_file_records.append(
            TwinCATFileRecord(
                relative_path=file_record.relative_path,
                folder_path=file_record.folder_path,
                suffix=file_record.suffix,
                extraction_status=file_record.extraction_status,
                container_tag=file_record.container_tag,
                object_name=file_record.object_name,
                top_level_group=file_record.top_level_group,
                implementation_present=file_record.implementation_present,
                implementation_text=file_record.implementation_text,
                declaration_preview=file_record.declaration_preview,
                status_detail=file_record.status_detail,
                parsed_declaration=file_record.parsed_declaration,
                pou_method_records=file_record.pou_method_records,
                pou_action_records=file_record.pou_action_records,
                file_semantic_summary=file_semantic_summary,
            )
        )

    return enriched_file_records


# Find Container Node
def find_container_node(xml_root: xml_tree.Element) -> xml_tree.Element | None:

    """ Find Container Node """

    for child_node in xml_root:

        if child_node.tag in SUPPORTED_XML_TAGS:

            return child_node

    return None


# Extract Node Text
def extract_node_text(container_node: xml_tree.Element, child_tag: str) -> str:

    """ Extract Node Text """

    child_node = container_node.find(child_tag)
    return child_node.text or "" if child_node is not None else ""


# Extract Implementation Text
def extract_implementation_text(container_node: xml_tree.Element | None) -> str:

    """ Extract Implementation Text """

    if container_node is None:

        return ""

    implementation_node = container_node.find("Implementation")
    if implementation_node is None:

        return ""

    st_node = implementation_node.find("ST")
    return st_node.text or "" if st_node is not None else ""


# Extract POU Method Records
def extract_pou_method_records(
    container_node: xml_tree.Element,
    relative_path: str,
    diagnostics: list[str],
) -> list[TwinCATPouMethodRecord]:

    """ Extract POU Method Records """

    method_records: list[TwinCATPouMethodRecord] = []

    if container_node.tag != "POU":

        return method_records

    for method_node in container_node.findall("Method"):

        method_name = method_node.attrib.get("Name", "UnknownMethod")
        folder_path = method_node.attrib.get("FolderPath", "")
        declaration_text = extract_node_text(method_node, "Declaration")
        implementation_text = extract_implementation_text(method_node)
        parsed_declaration = parse_declaration_text(declaration_text, method_name) if declaration_text.strip() else None

        if parsed_declaration is not None:

            for parser_diagnostic in parsed_declaration.parser_diagnostics:

                diagnostics.append(
                    f"Method declaration parser fallback | {relative_path} | {method_name} | {parser_diagnostic}"
                )

        method_records.append(
                TwinCATPouMethodRecord(
                    method_name=method_name,
                    folder_path=folder_path,
                    implementation_present=bool(implementation_text.strip()),
                    implementation_text=implementation_text,
                    declaration_preview=build_declaration_preview(declaration_text),
                    parsed_declaration=parsed_declaration,
                )
        )

    return method_records


# Extract POU Action Records
def extract_pou_action_records(container_node: xml_tree.Element) -> list[TwinCATPouActionRecord]:

    """ Extract POU Action Records """

    action_records: list[TwinCATPouActionRecord] = []

    if container_node.tag != "POU":

        return action_records

    for action_node in container_node.findall("Action"):

        action_name = action_node.attrib.get("Name", "UnknownAction")
        folder_path = action_node.attrib.get("FolderPath", "")
        implementation_text = extract_implementation_text(action_node)

        action_records.append(
            TwinCATPouActionRecord(
                action_name=action_name,
                folder_path=folder_path,
                implementation_present=bool(implementation_text.strip()),
                implementation_text=implementation_text,
            )
        )

    return action_records


# Build Declaration Preview
def build_declaration_preview(declaration_text: str) -> str:

    """ Build Declaration Preview """

    preview_lines: list[str] = []

    for declaration_line in declaration_text.splitlines():

        stripped_line = declaration_line.rstrip()
        if not stripped_line and not preview_lines:

            continue

        preview_lines.append(stripped_line)

        if len(preview_lines) >= PREVIEW_LINE_COUNT:

            break

    return "\n".join(preview_lines).strip()
