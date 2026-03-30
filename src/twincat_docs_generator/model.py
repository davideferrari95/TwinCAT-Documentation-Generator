""" Project Model """

from dataclasses import asdict, dataclass, field, replace
from pathlib import Path

SUPPORTED_MODEL_PUBLISH_TARGETS = ("local", "github-pages", "generic-static", "gitlab-pages")
SUPPORTED_SITE_MODES = ("debug", "release")
SUPPORTED_SITE_SECTION_KEYS = (
    "project_overview",
    "plc_reference",
    "safety_project",
    "drive_manager",
    "scope_project",
    "extra_artifacts",
    "diagnostics",
)
DEFAULT_RELEASE_HIDDEN_SECTION_KEYS = ("diagnostics", "extra_artifacts")
SUPPORTED_EXTRA_ARTIFACT_DECISIONS = (
    "pending",
    "general-summary-only",
    "detailed-documentation-approved",
)
RELEASE_VISIBLE_EXTRA_ARTIFACT_DECISIONS = (
    "general-summary-only",
    "detailed-documentation-approved",
)
SUPPORTED_MANUAL_OVERRIDE_MERGE_STATUSES = (
    "preserved",
    "review-needed",
    "blocked",
    "incompatible",
)
SUPPORTED_SEMANTIC_RUNTIME_MODES = ("tool-native",)
SUPPORTED_SEMANTIC_ANALYZER_KINDS = ("rule-based-local",)
SUPPORTED_SEMANTIC_EVIDENCE_POLICIES = ("deterministic-local-evidence",)


@dataclass(frozen=True)
class TwinCATProjectFileRecord:

    """ TwinCAT Project File Record """

    relative_path: str
    suffix: str
    file_category: str


@dataclass(frozen=True)
class TwinCATLibraryDependencyRecord:

    """ TwinCAT Library Dependency Record """

    library_name: str
    source_relative_path: str
    namespace_name: str = ""
    default_resolution: str = ""
    vendor_name: str = ""
    dependency_category: str = "plc-library"


@dataclass(frozen=True)
class TwinCATProjectArtifactDetailRecord:

    """ TwinCAT Project Artifact Detail Record """

    relative_path: str
    suffix: str
    artifact_category: str
    artifact_name: str
    extraction_status: str = "parsed"
    status_detail: str = ""
    metadata_items: list[str] = field(default_factory=list)
    related_paths: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class SafetyProjectArtifactDetailRecord:

    """ Safety Project Artifact Detail Record """

    relative_path: str
    suffix: str
    artifact_category: str
    artifact_name: str
    extraction_status: str = "parsed"
    status_detail: str = ""
    metadata_items: list[str] = field(default_factory=list)
    related_paths: list[str] = field(default_factory=list)
    diagram_bounds_by_moniker: dict[str, str] = field(default_factory=dict)
    network_records: list["SafetyNetworkRecord"] = field(default_factory=list)
    group_alias_ports: list["SafetyGroupAliasPortRecord"] = field(default_factory=list)
    variable_records: list["SafetyVariableRecord"] = field(default_factory=list)
    alias_device_id: str = ""
    alias_device_io_records: list["SafetyAliasDeviceIoRecord"] = field(default_factory=list)


@dataclass(frozen=True)
class SafetyPortRecord:

    """ Safety Port Record """

    port_name: str
    port_kind: str
    moniker_name: str = ""
    port_num: str = ""
    object_index: str = ""
    var_id: str = ""
    channel_interface: str = ""
    replacement_value: str = ""
    timing: str = ""
    absolute_bounds: str = ""


@dataclass(frozen=True)
class SafetyFunctionBlockRecord:

    """ Safety Function Block Record """

    instance_name: str
    function_name: str
    order_of_execution: str = ""
    absolute_bounds: str = ""
    in_ports: list["SafetyPortRecord"] = field(default_factory=list)
    out_ports: list["SafetyPortRecord"] = field(default_factory=list)
    parameter_ports: list["SafetyPortRecord"] = field(default_factory=list)


@dataclass(frozen=True)
class SafetyNetworkRecord:

    """ Safety Network Record """

    network_name: str
    network_moniker_name: str = ""
    absolute_bounds: str = ""
    function_blocks: list["SafetyFunctionBlockRecord"] = field(default_factory=list)


@dataclass(frozen=True)
class SafetyGroupAliasPortRecord:

    """ Safety Group Alias Port Record """

    port_name: str
    group_moniker_name: str = ""
    sds_id: str = ""
    channel_id: str = ""
    function_id: str = ""


@dataclass(frozen=True)
class SafetyVariableUsageRecord:

    """ Safety Variable Usage Record """

    usage_kind: str
    reference_name: str = ""
    sds_id: str = ""
    channel_id: str = ""
    function_id: str = ""


@dataclass(frozen=True)
class SafetyVariableRecord:

    """ Safety Variable Record """

    variable_name: str
    is_local: bool
    source_usages: list["SafetyVariableUsageRecord"] = field(default_factory=list)
    target_usages: list["SafetyVariableUsageRecord"] = field(default_factory=list)


@dataclass(frozen=True)
class SafetyAliasDeviceIoRecord:

    """ Safety Alias Device Io Record """

    io_name: str
    data_type: str = ""
    bit_size: str = ""
    bit_offset_message: str = ""


@dataclass(frozen=True)
class DriveManagerArtifactDetailRecord:

    """ Drive Manager Artifact Detail Record """

    relative_path: str
    suffix: str
    artifact_category: str
    artifact_name: str
    extraction_status: str = "parsed"
    status_detail: str = ""
    metadata_items: list[str] = field(default_factory=list)
    related_paths: list[str] = field(default_factory=list)
    linked_tc_project_path: str = ""
    io_item_path: str = ""
    drive_section_records: list["DriveManagerSectionRecord"] = field(default_factory=list)


@dataclass(frozen=True)
class DriveManagerParameterRecord:

    """ Drive Manager Parameter Record """

    parameter_name: str
    parameter_value: str


@dataclass(frozen=True)
class DriveManagerSectionRecord:

    """ Drive Manager Section Record """

    section_name: str
    section_path: str = ""
    attributes: list[str] = field(default_factory=list)
    parameter_records: list["DriveManagerParameterRecord"] = field(default_factory=list)
    child_sections: list["DriveManagerSectionRecord"] = field(default_factory=list)


@dataclass(frozen=True)
class ScopeArtifactDetailRecord:

    """ Scope Artifact Detail Record """

    relative_path: str
    suffix: str
    artifact_category: str
    artifact_name: str
    extraction_status: str = "parsed"
    status_detail: str = ""
    metadata_items: list[str] = field(default_factory=list)
    related_paths: list[str] = field(default_factory=list)
    scope_signal_names: list[str] = field(default_factory=list)
    scope_description: str = ""


@dataclass(frozen=True)
class ProjectExtraArtifactRecord:

    """ Project Extra Artifact Record """

    relative_path: str
    suffix: str
    artifact_language: str
    artifact_kind: str
    artifact_name: str = ""
    folder_path: str = ""
    documentation_decision_required: bool = True
    documentation_decision_status: str = "pending"


@dataclass(frozen=True)
class SemanticDescription:

    """ Semantic Description """

    description_status: str
    purpose_summary: str = ""
    behavior_summary: str = ""
    input_contract_items: list[str] = field(default_factory=list)
    output_contract_items: list[str] = field(default_factory=list)
    side_effect_items: list[str] = field(default_factory=list)
    constraint_items: list[str] = field(default_factory=list)
    evidence_items: list[str] = field(default_factory=list)
    clarification_needed: bool = False
    clarification_reason: str = ""


@dataclass(frozen=True)
class SemanticGenerationContract:

    """ Semantic Generation Contract """

    runtime_mode: str
    analyzer_kind: str
    evidence_policy: str
    codex_runtime_required: bool
    release_ready: bool
    contract_note: str = ""


@dataclass(frozen=True)
class FileSemanticSummary:

    """ File Semantic Summary """

    summary_status: str
    artifact_kind: str = ""
    subsystem_hint: str = ""
    purpose_summary: str = ""
    responsibility_summary: str = ""
    subsystem_role_summary: str = ""
    collaboration_summary: str = ""
    evidence_items: list[str] = field(default_factory=list)
    clarification_needed: bool = False
    clarification_reason: str = ""


@dataclass(frozen=True)
class ProjectSemanticSummary:

    """ Project Semantic Summary """

    summary_status: str
    purpose_summary: str = ""
    organization_summary: str = ""
    collaboration_summary: str = ""
    prominent_symbols: list[str] = field(default_factory=list)
    subsystem_groups: list[str] = field(default_factory=list)
    collaboration_items: list[str] = field(default_factory=list)
    evidence_items: list[str] = field(default_factory=list)
    clarification_needed: bool = False
    clarification_reason: str = ""


@dataclass(frozen=True)
class STDeclarationEntry:

    """ ST Declaration Entry """

    entry_name: str
    entry_type: str = ""
    address_spec: str = ""
    initial_value: str = ""
    inline_comment: str = ""
    leading_comment: str = ""
    entry_status: str = "parsed"
    raw_text: str = ""


@dataclass(frozen=True)
class STDeclarationSection:

    """ ST Declaration Section """

    section_name: str
    section_kind: str
    entries: list[STDeclarationEntry] = field(default_factory=list)


@dataclass(frozen=True)
class STParsedDeclaration:

    """ ST Parsed Declaration """

    symbol_kind: str
    symbol_name: str
    return_type: str = ""
    header_line: str = ""
    leading_comment: str = ""
    inline_comment: str = ""
    attributes: list[str] = field(default_factory=list)
    sections: list[STDeclarationSection] = field(default_factory=list)
    parser_diagnostics: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class TwinCATPouMethodRecord:

    """ TwinCAT POU Method Record """

    method_name: str
    folder_path: str
    implementation_present: bool
    implementation_text: str
    declaration_preview: str
    parsed_declaration: STParsedDeclaration | None = None


@dataclass(frozen=True)
class TwinCATPouActionRecord:

    """ TwinCAT POU Action Record """

    action_name: str
    folder_path: str
    implementation_present: bool
    implementation_text: str = ""


@dataclass(frozen=True)
class NormalizedSymbolMember:

    """ Normalized Symbol Member """

    member_name: str
    member_group: str
    member_kind: str
    member_type: str = ""
    initial_value: str = ""
    inline_comment: str = ""
    leading_comment: str = ""


@dataclass(frozen=True)
class NormalizedChildSymbol:

    """ Normalized Child Symbol """

    child_name: str
    child_kind: str
    folder_path: str
    return_type: str = ""
    implementation_present: bool = False
    leading_comment: str = ""
    inline_comment: str = ""
    attributes: list[str] = field(default_factory=list)
    members: list[NormalizedSymbolMember] = field(default_factory=list)
    semantic_description: SemanticDescription | None = None
    manual_override_text: str = ""


@dataclass(frozen=True)
class NormalizedTopLevelSymbol:

    """ Normalized Top Level Symbol """

    symbol_name: str
    symbol_kind: str
    source_relative_path: str
    folder_path: str
    source_object_type: str
    return_type: str = ""
    leading_comment: str = ""
    inline_comment: str = ""
    attributes: list[str] = field(default_factory=list)
    members: list[NormalizedSymbolMember] = field(default_factory=list)
    child_symbols: list[NormalizedChildSymbol] = field(default_factory=list)
    semantic_description: SemanticDescription | None = None
    normalization_status: str = "normalized"
    normalization_note: str = ""
    manual_override_text: str = ""


@dataclass(frozen=True)
class TwinCATFileRecord:

    """ TwinCAT File Record """

    relative_path: str
    folder_path: str
    suffix: str
    extraction_status: str
    container_tag: str
    object_name: str
    top_level_group: str
    implementation_present: bool
    implementation_text: str
    declaration_preview: str
    status_detail: str = ""
    parsed_declaration: STParsedDeclaration | None = None
    pou_method_records: list[TwinCATPouMethodRecord] = field(default_factory=list)
    pou_action_records: list[TwinCATPouActionRecord] = field(default_factory=list)
    file_semantic_summary: FileSemanticSummary | None = None
    manual_override_text: str = ""


@dataclass(frozen=True)
class TwinCATProjectModel:

    """ TwinCAT Project Model """

    project_name: str
    resolved_input_path: str
    project_root: str
    root_detection_confidence: str
    extraction_mode: str
    semantic_generation_contract: SemanticGenerationContract
    publish_target: str
    site_mode: str
    release_hidden_section_keys: list[str]
    generated_source_dir: str
    generated_build_dir: str
    generated_publish_dir: str
    manual_override_text: str = ""
    project_directory_paths: list[str] = field(default_factory=list)
    project_structure_indicators: list[str] = field(default_factory=list)
    plcopen_candidate_records: list[TwinCATProjectFileRecord] = field(default_factory=list)
    file_records: list[TwinCATFileRecord] = field(default_factory=list)
    normalized_symbols: list[NormalizedTopLevelSymbol] = field(default_factory=list)
    project_semantic_summary: ProjectSemanticSummary | None = None
    ignored_file_records: list[TwinCATProjectFileRecord] = field(default_factory=list)
    project_artifact_records: list[TwinCATProjectFileRecord] = field(default_factory=list)
    project_artifact_detail_records: list[TwinCATProjectArtifactDetailRecord] = field(default_factory=list)
    safety_artifact_detail_records: list[SafetyProjectArtifactDetailRecord] = field(default_factory=list)
    drive_manager_artifact_detail_records: list[DriveManagerArtifactDetailRecord] = field(default_factory=list)
    scope_artifact_detail_records: list[ScopeArtifactDetailRecord] = field(default_factory=list)
    library_dependency_records: list[TwinCATLibraryDependencyRecord] = field(default_factory=list)
    extra_artifact_records: list[ProjectExtraArtifactRecord] = field(default_factory=list)
    unsupported_file_records: list[TwinCATProjectFileRecord] = field(default_factory=list)
    diagnostics: list[str] = field(default_factory=list)

    # Serialize Model
    def to_dictionary(self) -> dict:

        """ To Dictionary """

        return {
            "project_name": self.project_name,
            "resolved_input_path": self.resolved_input_path,
            "project_root": self.project_root,
            "root_detection_confidence": self.root_detection_confidence,
            "extraction_mode": self.extraction_mode,
            "semantic_generation_contract": asdict(self.semantic_generation_contract),
            "publish_target": self.publish_target,
            "site_mode": self.site_mode,
            "release_hidden_section_keys": list(self.release_hidden_section_keys),
            "generated_source_dir": self.generated_source_dir,
            "generated_build_dir": self.generated_build_dir,
            "generated_publish_dir": self.generated_publish_dir,
            "manual_override_text": self.manual_override_text,
            "project_directory_paths": list(self.project_directory_paths),
            "project_structure_indicators": list(self.project_structure_indicators),
            "plcopen_candidate_records": [asdict(file_record) for file_record in self.plcopen_candidate_records],
            "file_records": [asdict(file_record) for file_record in self.file_records],
            "normalized_symbols": [asdict(normalized_symbol) for normalized_symbol in self.normalized_symbols],
            "project_semantic_summary": asdict(self.project_semantic_summary) if self.project_semantic_summary is not None else None,
            "ignored_file_records": [asdict(file_record) for file_record in self.ignored_file_records],
            "project_artifact_records": [asdict(file_record) for file_record in self.project_artifact_records],
            "project_artifact_detail_records": [asdict(detail_record) for detail_record in self.project_artifact_detail_records],
            "safety_artifact_detail_records": [asdict(detail_record) for detail_record in self.safety_artifact_detail_records],
            "drive_manager_artifact_detail_records": [asdict(detail_record) for detail_record in self.drive_manager_artifact_detail_records],
            "scope_artifact_detail_records": [asdict(detail_record) for detail_record in self.scope_artifact_detail_records],
            "library_dependency_records": [asdict(library_record) for library_record in self.library_dependency_records],
            "extra_artifact_records": [asdict(extra_artifact_record) for extra_artifact_record in self.extra_artifact_records],
            "unsupported_file_records": [asdict(file_record) for file_record in self.unsupported_file_records],
            "diagnostics": list(self.diagnostics),
        }


# Validate Project Model
def validate_project_model(project_model: TwinCATProjectModel) -> TwinCATProjectModel:

    """ Validate Project Model """

    # Validate Root Fields
    assert project_model.project_name.strip(), "Project model must include a non-empty project_name."
    assert project_model.project_root.strip(), "Project model must include a non-empty project_root."
    assert project_model.resolved_input_path.strip(), "Project model must include a non-empty resolved_input_path."
    assert project_model.extraction_mode in ("native-twincat", "plcopen-assisted"), (
        f"Unsupported project model extraction_mode: {project_model.extraction_mode}"
    )
    assert project_model.semantic_generation_contract.runtime_mode in SUPPORTED_SEMANTIC_RUNTIME_MODES, (
        f"Unsupported semantic runtime mode: {project_model.semantic_generation_contract.runtime_mode}"
    )
    assert project_model.semantic_generation_contract.analyzer_kind in SUPPORTED_SEMANTIC_ANALYZER_KINDS, (
        f"Unsupported semantic analyzer kind: {project_model.semantic_generation_contract.analyzer_kind}"
    )
    assert project_model.semantic_generation_contract.evidence_policy in SUPPORTED_SEMANTIC_EVIDENCE_POLICIES, (
        f"Unsupported semantic evidence policy: {project_model.semantic_generation_contract.evidence_policy}"
    )
    assert not project_model.semantic_generation_contract.codex_runtime_required, (
        "Released semantic extraction must not require Codex runtime interpretation."
    )
    assert project_model.semantic_generation_contract.release_ready, (
        "Semantic generation contract must be marked release-ready for supported project models."
    )
    assert project_model.publish_target in SUPPORTED_MODEL_PUBLISH_TARGETS, (
        f"Unsupported project model publish_target: {project_model.publish_target}"
    )
    assert project_model.site_mode in SUPPORTED_SITE_MODES, (
        f"Unsupported project model site_mode: {project_model.site_mode}"
    )
    assert len(project_model.release_hidden_section_keys) == len(set(project_model.release_hidden_section_keys)), (
        "Project model release_hidden_section_keys must be unique."
    )
    assert all(section_key in SUPPORTED_SITE_SECTION_KEYS for section_key in project_model.release_hidden_section_keys), (
        "Project model release_hidden_section_keys contains unsupported section keys."
    )
    assert Path(project_model.generated_source_dir).parts[-1:] == ("source",), (
        "Project model generated_source_dir must end with 'source'."
    )
    assert Path(project_model.generated_build_dir).parts[-2:] == ("_build", "html"), (
        "Project model generated_build_dir must end with '_build/html'."
    )
    assert Path(project_model.generated_publish_dir).parts[-2:] == ("publish", project_model.publish_target), (
        "Project model generated_publish_dir must end with 'publish/<target>'."
    )

    # Validate File Records
    file_record_paths = [file_record.relative_path for file_record in project_model.file_records]
    assert all(relative_path.strip() for relative_path in file_record_paths), "Project model file records must have non-empty relative_path values."
    assert len(file_record_paths) == len(set(file_record_paths)), "Project model file record paths must be unique."

    file_record_map = {file_record.relative_path: file_record for file_record in project_model.file_records}

    # Validate Normalized Symbols
    normalized_symbol_keys = [
        (normalized_symbol.source_relative_path, normalized_symbol.symbol_name)
        for normalized_symbol in project_model.normalized_symbols
    ]
    assert len(normalized_symbol_keys) == len(set(normalized_symbol_keys)), "Normalized symbols must be unique by source path and symbol name."

    for normalized_symbol in project_model.normalized_symbols:

        assert normalized_symbol.symbol_name.strip(), "Normalized symbols must include a non-empty symbol_name."
        assert normalized_symbol.source_relative_path in file_record_map, (
            f"Normalized symbol source file not found in file records: {normalized_symbol.source_relative_path}"
        )

    # Validate Extra Artifact Records
    for extra_artifact_record in project_model.extra_artifact_records:

        assert extra_artifact_record.documentation_decision_status in SUPPORTED_EXTRA_ARTIFACT_DECISIONS, (
            "Extra artifact decision status must be one of the supported explicit policy states."
        )

    return project_model


# Apply Extra Artifact Decisions
def apply_extra_artifact_decisions(
    project_model: TwinCATProjectModel,
    decision_by_relative_path: dict[str, str],
) -> TwinCATProjectModel:

    """ Apply Extra Artifact Decisions """

    updated_extra_artifact_records = [
        replace(
            extra_artifact_record,
            documentation_decision_status=decision_by_relative_path.get(
                extra_artifact_record.relative_path,
                extra_artifact_record.documentation_decision_status,
            ),
        )
        for extra_artifact_record in project_model.extra_artifact_records
    ]

    return replace(
        project_model,
        extra_artifact_records=updated_extra_artifact_records,
    )


# Resolve Relative Path
def resolve_relative_path(root_path: Path, candidate_path: Path) -> str:

    """ Resolve Relative Path """

    return candidate_path.relative_to(root_path).as_posix()


# Resolve Absolute Path
def resolve_absolute_path(path_value: Path) -> str:

    """ Resolve Absolute Path """

    return path_value.resolve().as_posix()
