""" Workspace State """

from dataclasses import asdict, dataclass, field, replace
from datetime import datetime, timezone
from hashlib import sha1
from pathlib import Path
import json

from twincat_docs_generator.model import (
    NormalizedChildSymbol,
    NormalizedTopLevelSymbol,
    SUPPORTED_MANUAL_OVERRIDE_MERGE_STATUSES,
    SUPPORTED_EXTRA_ARTIFACT_DECISIONS,
    TwinCATProjectModel,
    apply_extra_artifact_decisions,
)

WORKSPACE_STATE_VERSION = 1
WORKSPACE_DIRNAME = "workspace"
WORKSPACE_STATE_FILENAME = "workspace_state.json"
SUPPORTED_REVIEW_STATUSES = ("open", "resolved")
SUPPORTED_GENERATION_MODES = ("incremental", "clean")


@dataclass(frozen=True)
class WorkspaceManifest:

    """ Workspace Manifest """

    format_version: int
    project_name: str
    source_project_root: str
    resolved_input_path: str
    semantic_runtime_mode: str
    semantic_analyzer_kind: str
    semantic_evidence_policy: str
    semantic_codex_runtime_required: bool
    semantic_release_ready: bool
    publish_target: str
    site_mode: str
    release_hidden_section_keys: list[str]
    generated_source_dir: str
    generated_build_dir: str
    generated_publish_dir: str
    generated_at_utc: str
    generation_mode: str
    resume_enabled: bool


@dataclass(frozen=True)
class WorkspaceTarget:

    """ Workspace Target """

    target_key: str
    target_kind: str
    relative_path: str = ""
    display_name: str = ""
    parent_target_key: str = ""
    structure_fingerprint: str = ""
    parent_display_name: str = ""


@dataclass(frozen=True)
class ReviewItem:

    """ Review Item """

    review_key: str
    target_key: str
    review_kind: str
    severity: str
    status: str = "open"
    relative_path: str = ""
    subject: str = ""
    message: str = ""
    resolution_notes: str = ""
    source_diagnostic: str = ""
    extra_artifact_decision: str = "pending"


@dataclass(frozen=True)
class CuratedSectionRecord:

    """ Curated Section Record """

    section_name: str
    section_text: str


@dataclass(frozen=True)
class ManualOverrideRecord:

    """ Manual Override Record """

    override_key: str
    target_key: str
    target_kind: str
    override_text: str
    updated_at_utc: str
    curated_sections: list[CuratedSectionRecord] = field(default_factory=list)
    expected_structure_fingerprint: str = ""
    merge_status: str = "preserved"
    status_detail: str = ""


@dataclass(frozen=True)
class WorkspaceState:

    """ Workspace State """

    manifest: WorkspaceManifest
    tracked_targets: list[WorkspaceTarget] = field(default_factory=list)
    review_items: list[ReviewItem] = field(default_factory=list)
    manual_overrides: list[ManualOverrideRecord] = field(default_factory=list)

    # To Dictionary
    def to_dictionary(self) -> dict:

        """ To Dictionary """

        return {
            "manifest": asdict(self.manifest),
            "tracked_targets": [asdict(tracked_target) for tracked_target in self.tracked_targets],
            "review_items": [asdict(review_item) for review_item in self.review_items],
            "manual_overrides": [asdict(manual_override) for manual_override in self.manual_overrides],
        }


# Load Workspace State
def load_workspace_state(output_root: Path) -> WorkspaceState | None:

    """ Load Workspace State """

    workspace_state_path = resolve_workspace_state_path(output_root)
    if not workspace_state_path.exists():

        return None

    workspace_dictionary = json.loads(workspace_state_path.read_text(encoding="utf-8"))
    return build_workspace_state_from_dictionary(workspace_dictionary)


# Write Workspace State
def write_workspace_state(output_root: Path, workspace_state: WorkspaceState) -> Path:

    """ Write Workspace State """

    workspace_dir = output_root / WORKSPACE_DIRNAME
    workspace_dir.mkdir(parents=True, exist_ok=True)

    workspace_state_path = resolve_workspace_state_path(output_root)
    workspace_state_path.write_text(json.dumps(workspace_state.to_dictionary(), indent=2), encoding="utf-8")
    return workspace_state_path


# Save Workspace State
def save_workspace_state(output_root: Path, workspace_state: WorkspaceState) -> Path:

    """ Save Workspace State """

    return write_workspace_state(output_root, workspace_state)


# Resolve Workspace State Path
def resolve_workspace_state_path(output_root: Path) -> Path:

    """ Resolve Workspace State Path """

    return output_root / WORKSPACE_DIRNAME / WORKSPACE_STATE_FILENAME


# Build Workspace State
def build_workspace_state(
    project_model: TwinCATProjectModel,
    generation_mode: str,
    resume_enabled: bool,
    previous_workspace_state: WorkspaceState | None = None,
) -> WorkspaceState:

    """ Build Workspace State """

    # Build Current State
    tracked_targets = build_workspace_targets(project_model)
    current_override_records: list[ManualOverrideRecord] = []

    # Merge Previous State
    if previous_workspace_state is not None:

        current_override_records = merge_manual_overrides(
            current_override_records,
            previous_workspace_state.manual_overrides,
            tracked_targets,
        )

    current_review_items = build_review_items(project_model, tracked_targets)
    current_review_items.extend(build_manual_override_review_items(project_model.project_name, current_override_records))

    if previous_workspace_state is not None:

        current_review_items = merge_review_items(current_review_items, previous_workspace_state.review_items)

    workspace_manifest = WorkspaceManifest(
        format_version=WORKSPACE_STATE_VERSION,
        project_name=project_model.project_name,
        source_project_root=project_model.project_root,
        resolved_input_path=project_model.resolved_input_path,
        semantic_runtime_mode=project_model.semantic_generation_contract.runtime_mode,
        semantic_analyzer_kind=project_model.semantic_generation_contract.analyzer_kind,
        semantic_evidence_policy=project_model.semantic_generation_contract.evidence_policy,
        semantic_codex_runtime_required=project_model.semantic_generation_contract.codex_runtime_required,
        semantic_release_ready=project_model.semantic_generation_contract.release_ready,
        publish_target=project_model.publish_target,
        site_mode=project_model.site_mode,
        release_hidden_section_keys=list(project_model.release_hidden_section_keys),
        generated_source_dir=project_model.generated_source_dir,
        generated_build_dir=project_model.generated_build_dir,
        generated_publish_dir=project_model.generated_publish_dir,
        generated_at_utc=resolve_current_utc_timestamp(),
        generation_mode=generation_mode,
        resume_enabled=resume_enabled,
    )

    return WorkspaceState(
        manifest=workspace_manifest,
        tracked_targets=tracked_targets,
        review_items=current_review_items,
        manual_overrides=current_override_records,
    )


# Build Workspace State From Dictionary
def build_workspace_state_from_dictionary(workspace_dictionary: dict) -> WorkspaceState:

    """ Build Workspace State From Dictionary """

    manifest_dictionary = dict(workspace_dictionary["manifest"])
    manifest_dictionary.setdefault("generation_mode", "incremental")
    manifest_dictionary.setdefault("site_mode", "debug")
    manifest_dictionary.setdefault("release_hidden_section_keys", ["diagnostics", "extra_artifacts"])
    tracked_targets = [
        WorkspaceTarget(
            **{
                **tracked_target_dictionary,
                "structure_fingerprint": tracked_target_dictionary.get("structure_fingerprint", ""),
                "parent_display_name": tracked_target_dictionary.get("parent_display_name", ""),
            }
        )
        for tracked_target_dictionary in workspace_dictionary.get("tracked_targets", [])
    ]
    review_items = [ReviewItem(**review_item_dictionary) for review_item_dictionary in workspace_dictionary.get("review_items", [])]
    manual_overrides = [
        ManualOverrideRecord(**normalize_manual_override_dictionary(manual_override_dictionary))
        for manual_override_dictionary in workspace_dictionary.get("manual_overrides", [])
    ]

    return WorkspaceState(
        manifest=WorkspaceManifest(**manifest_dictionary),
        tracked_targets=tracked_targets,
        review_items=review_items,
        manual_overrides=manual_overrides,
    )


# Build Workspace Targets
def build_workspace_targets(project_model: TwinCATProjectModel) -> list[WorkspaceTarget]:

    """ Build Workspace Targets """

    tracked_targets: list[WorkspaceTarget] = []
    project_target_key = build_project_target_key(project_model.project_name)
    file_record_by_relative_path = {
        file_record.relative_path: file_record
        for file_record in project_model.file_records
    }

    tracked_targets.append(
        WorkspaceTarget(
            target_key=project_target_key,
            target_kind="project",
            display_name=project_model.project_name,
            structure_fingerprint=build_project_structure_fingerprint(project_model),
        )
    )

    for file_record in project_model.file_records:

        tracked_targets.append(
            WorkspaceTarget(
                target_key=build_file_target_key(file_record.relative_path),
                target_kind="file",
                relative_path=file_record.relative_path,
                display_name=file_record.object_name,
                parent_target_key=project_target_key,
                structure_fingerprint=build_file_structure_fingerprint(file_record),
                parent_display_name="",
            )
        )

    for normalized_symbol in project_model.normalized_symbols:

        symbol_target_key = build_symbol_target_key(normalized_symbol)
        tracked_targets.append(
            WorkspaceTarget(
                target_key=symbol_target_key,
                target_kind="symbol",
                relative_path=normalized_symbol.source_relative_path,
                display_name=normalized_symbol.symbol_name,
                parent_target_key=build_file_target_key(normalized_symbol.source_relative_path),
                structure_fingerprint=build_symbol_structure_fingerprint(normalized_symbol),
                parent_display_name=file_record_by_relative_path[normalized_symbol.source_relative_path].object_name,
            )
        )

        for child_symbol in normalized_symbol.child_symbols:

            tracked_targets.append(
                WorkspaceTarget(
                    target_key=build_child_symbol_target_key(normalized_symbol, child_symbol),
                    target_kind="child-symbol",
                    relative_path=normalized_symbol.source_relative_path,
                    display_name=f"{normalized_symbol.symbol_name}.{child_symbol.child_name}",
                    parent_target_key=symbol_target_key,
                    structure_fingerprint=build_child_symbol_structure_fingerprint(child_symbol),
                    parent_display_name=normalized_symbol.symbol_name,
                )
            )

    return tracked_targets


# Build Project Structure Fingerprint
def build_project_structure_fingerprint(project_model: TwinCATProjectModel) -> str:

    """ Build Project Structure Fingerprint """

    fingerprint_payload = {
        "project_name": project_model.project_name,
        "file_count": len(project_model.file_records),
        "symbol_count": len(project_model.normalized_symbols),
    }
    return build_structure_fingerprint(fingerprint_payload)


# Build File Structure Fingerprint
def build_file_structure_fingerprint(file_record) -> str:

    """ Build File Structure Fingerprint """

    fingerprint_payload = {
        "suffix": file_record.suffix,
        "object_name": file_record.object_name,
        "container_tag": file_record.container_tag,
        "top_level_group": file_record.top_level_group,
        "method_names": [method_record.method_name for method_record in file_record.pou_method_records],
        "action_names": [action_record.action_name for action_record in file_record.pou_action_records],
        "declaration": build_declaration_fingerprint_payload(file_record.parsed_declaration),
    }
    return build_structure_fingerprint(fingerprint_payload)


# Build Symbol Structure Fingerprint
def build_symbol_structure_fingerprint(normalized_symbol: NormalizedTopLevelSymbol) -> str:

    """ Build Symbol Structure Fingerprint """

    fingerprint_payload = {
        "symbol_kind": normalized_symbol.symbol_kind,
        "symbol_name": normalized_symbol.symbol_name,
        "return_type": normalized_symbol.return_type,
        "member_signature": build_member_signature_payload(normalized_symbol.members),
        "child_signature": [
            {
                "child_kind": child_symbol.child_kind,
                "child_name": child_symbol.child_name,
                "return_type": child_symbol.return_type,
                "member_signature": build_member_signature_payload(child_symbol.members),
            }
            for child_symbol in normalized_symbol.child_symbols
        ],
    }
    return build_structure_fingerprint(fingerprint_payload)


# Build Child Symbol Structure Fingerprint
def build_child_symbol_structure_fingerprint(child_symbol: NormalizedChildSymbol) -> str:

    """ Build Child Symbol Structure Fingerprint """

    fingerprint_payload = {
        "child_kind": child_symbol.child_kind,
        "child_name": child_symbol.child_name,
        "return_type": child_symbol.return_type,
        "member_signature": build_member_signature_payload(child_symbol.members),
    }
    return build_structure_fingerprint(fingerprint_payload)


# Build Declaration Fingerprint Payload
def build_declaration_fingerprint_payload(parsed_declaration) -> dict:

    """ Build Declaration Fingerprint Payload """

    if parsed_declaration is None:

        return {}

    return {
        "symbol_kind": parsed_declaration.symbol_kind,
        "symbol_name": parsed_declaration.symbol_name,
        "return_type": parsed_declaration.return_type,
        "attributes": list(parsed_declaration.attributes),
        "sections": [
            {
                "section_name": declaration_section.section_name,
                "section_kind": declaration_section.section_kind,
                "entries": [
                    {
                        "entry_name": declaration_entry.entry_name,
                        "entry_type": declaration_entry.entry_type,
                    }
                    for declaration_entry in declaration_section.entries
                ],
            }
            for declaration_section in parsed_declaration.sections
        ],
    }


# Build Member Signature Payload
def build_member_signature_payload(normalized_members) -> list[dict]:

    """ Build Member Signature Payload """

    return [
        {
            "member_group": normalized_member.member_group,
            "member_kind": normalized_member.member_kind,
            "member_name": normalized_member.member_name,
            "member_type": normalized_member.member_type,
        }
        for normalized_member in normalized_members
    ]


# Build Structure Fingerprint
def build_structure_fingerprint(fingerprint_payload: dict) -> str:

    """ Build Structure Fingerprint """

    normalized_payload = json.dumps(fingerprint_payload, sort_keys=True)
    return sha1(normalized_payload.encode("utf-8")).hexdigest()[:16]


# Build Review Items
def build_review_items(project_model: TwinCATProjectModel, tracked_targets: list[WorkspaceTarget]) -> list[ReviewItem]:

    """ Build Review Items """

    tracked_target_keys = {tracked_target.target_key for tracked_target in tracked_targets}
    tracked_target_by_name = {
        (tracked_target.relative_path, tracked_target.display_name): tracked_target.target_key
        for tracked_target in tracked_targets
        if tracked_target.display_name
    }
    review_items: list[ReviewItem] = []

    for diagnostic_entry in project_model.diagnostics:

        diagnostic_parts = [diagnostic_part.strip() for diagnostic_part in diagnostic_entry.split(" | ")]
        diagnostic_kind = diagnostic_parts[0]
        relative_path = diagnostic_parts[1] if len(diagnostic_parts) >= 2 and "/" in diagnostic_parts[1] else ""
        subject = diagnostic_parts[2] if len(diagnostic_parts) >= 3 else ""
        message = diagnostic_parts[-1] if len(diagnostic_parts) >= 2 else diagnostic_entry
        severity = "warning"

        if diagnostic_kind.startswith("Failed to parse"):

            review_kind = "xml-parse-failure"
            severity = "error"

        elif diagnostic_kind.startswith("Declaration parser fallback"):

            review_kind = "parser-warning"

        elif diagnostic_kind.startswith("Semantic clarification needed"):

            review_kind = "semantic-clarification"

        elif diagnostic_kind.startswith("File semantic clarification needed"):

            review_kind = "file-semantic-clarification"

        elif diagnostic_kind.startswith("Project semantic clarification needed"):

            review_kind = "project-semantic-clarification"

        elif diagnostic_kind.startswith("Extra artifact documentation decision needed"):

            review_kind = "extra-artifact-documentation-decision"

        elif diagnostic_kind.startswith("Project root confidence is weak"):

            review_kind = "root-detection-warning"

        else:

            review_kind = "general-warning"

        target_key = tracked_target_by_name.get((relative_path, subject), "")
        if not target_key:

            target_key = resolve_review_target_key(project_model.project_name, review_kind, relative_path, subject)

        if target_key not in tracked_target_keys and not target_key.startswith("project::"):

            target_key = build_project_target_key(project_model.project_name)

        review_items.append(
            ReviewItem(
                review_key=build_review_key(review_kind, relative_path, subject, message),
                target_key=target_key,
                review_kind=review_kind,
                severity=severity,
                relative_path=relative_path,
                subject=subject,
                message=message,
                source_diagnostic=diagnostic_entry,
                extra_artifact_decision=resolve_extra_artifact_decision(project_model, relative_path),
            )
        )

    return review_items


# Merge Review Items
def merge_review_items(
    current_review_items: list[ReviewItem],
    previous_review_items: list[ReviewItem],
) -> list[ReviewItem]:

    """ Merge Review Items """

    previous_review_map = {previous_review_item.review_key: previous_review_item for previous_review_item in previous_review_items}
    merged_review_items: list[ReviewItem] = []

    for current_review_item in current_review_items:

        previous_review_item = previous_review_map.get(current_review_item.review_key)
        if previous_review_item is None:

            merged_review_items.append(current_review_item)
            continue

        merged_review_items.append(
            ReviewItem(
                review_key=current_review_item.review_key,
                target_key=current_review_item.target_key,
                review_kind=current_review_item.review_kind,
                severity=current_review_item.severity,
                status=previous_review_item.status,
                relative_path=current_review_item.relative_path,
                subject=current_review_item.subject,
                message=current_review_item.message,
                resolution_notes=previous_review_item.resolution_notes,
                source_diagnostic=current_review_item.source_diagnostic,
                extra_artifact_decision=resolve_merged_extra_artifact_decision(current_review_item, previous_review_item),
            )
        )

    return merged_review_items


# Merge Manual Overrides
def merge_manual_overrides(
    current_manual_overrides: list[ManualOverrideRecord],
    previous_manual_overrides: list[ManualOverrideRecord],
    tracked_targets: list[WorkspaceTarget],
) -> list[ManualOverrideRecord]:

    """ Merge Manual Overrides """

    tracked_target_map = {tracked_target.target_key: tracked_target for tracked_target in tracked_targets}
    candidate_targets_by_identity = build_candidate_targets_by_identity(tracked_targets)
    merged_override_records: list[ManualOverrideRecord] = []

    # Keep Current Overrides First
    for current_manual_override in current_manual_overrides:

        merged_override_records.append(
            resolve_merged_override_record(
                current_manual_override,
                tracked_target_map.get(current_manual_override.target_key),
                candidate_targets_by_identity,
            )
        )

    # Carry Forward Previous Overrides
    current_override_keys = {manual_override.override_key for manual_override in current_manual_overrides}
    for previous_manual_override in previous_manual_overrides:

        if previous_manual_override.override_key in current_override_keys:

            continue

        merged_override_records.append(
            resolve_merged_override_record(
                previous_manual_override,
                tracked_target_map.get(previous_manual_override.target_key),
                candidate_targets_by_identity,
            )
        )

    return merged_override_records


# Build Candidate Targets By Identity
def build_candidate_targets_by_identity(
    tracked_targets: list[WorkspaceTarget],
) -> dict[tuple[str, str, str], list[WorkspaceTarget]]:

    """ Build Candidate Targets By Identity """

    candidate_targets_by_identity: dict[tuple[str, str, str], list[WorkspaceTarget]] = {}

    for tracked_target in tracked_targets:

        candidate_identity = (
            tracked_target.target_kind,
            tracked_target.display_name,
            tracked_target.parent_display_name,
        )
        candidate_targets_by_identity.setdefault(candidate_identity, []).append(tracked_target)

    return candidate_targets_by_identity


# Update Review Item
def update_review_item(
    workspace_state: WorkspaceState,
    review_key: str,
    status: str,
    resolution_notes: str | None = None,
    clear_resolution_notes: bool = False,
    extra_artifact_decision: str | None = None,
) -> WorkspaceState:

    """ Update Review Item """

    assert status in SUPPORTED_REVIEW_STATUSES, f"Unsupported review status: {status}"
    assert extra_artifact_decision is None or extra_artifact_decision in SUPPORTED_EXTRA_ARTIFACT_DECISIONS, (
        f"Unsupported extra artifact decision: {extra_artifact_decision}"
    )
    assert not (clear_resolution_notes and resolution_notes is not None), (
        "Cannot provide resolution notes and clear them in the same update."
    )

    updated_review_items: list[ReviewItem] = []
    review_item_found = False

    for review_item in workspace_state.review_items:

        if review_item.review_key != review_key:

            updated_review_items.append(review_item)
            continue

        review_item_found = True
        next_resolution_notes = review_item.resolution_notes
        if clear_resolution_notes:

            next_resolution_notes = ""

        elif resolution_notes is not None:

            next_resolution_notes = resolution_notes

        next_extra_artifact_decision = review_item.extra_artifact_decision
        if extra_artifact_decision is not None:

            assert review_item.review_kind == "extra-artifact-documentation-decision", (
                "Explicit extra artifact decisions can only be set on extra-artifact review items."
            )
            next_extra_artifact_decision = extra_artifact_decision

        updated_review_items.append(
            ReviewItem(
                review_key=review_item.review_key,
                target_key=review_item.target_key,
                review_kind=review_item.review_kind,
                severity=review_item.severity,
                status=status,
                relative_path=review_item.relative_path,
                subject=review_item.subject,
                message=review_item.message,
                resolution_notes=next_resolution_notes,
                source_diagnostic=review_item.source_diagnostic,
                extra_artifact_decision=next_extra_artifact_decision,
            )
        )

    assert review_item_found, f"Review item not found: {review_key}"

    return WorkspaceState(
        manifest=workspace_state.manifest,
        tracked_targets=workspace_state.tracked_targets,
        review_items=updated_review_items,
        manual_overrides=workspace_state.manual_overrides,
    )


# Apply Workspace Review State To Project Model
def apply_workspace_review_state_to_project_model(
    project_model: TwinCATProjectModel,
    previous_workspace_state: WorkspaceState | None,
) -> TwinCATProjectModel:

    """ Apply Workspace Review State To Project Model """

    if previous_workspace_state is None:

        return project_model

    decision_by_relative_path: dict[str, str] = {}
    override_text_by_target_key: dict[str, str] = {}

    for review_item in previous_workspace_state.review_items:

        if review_item.review_kind != "extra-artifact-documentation-decision":

            continue

        if not review_item.relative_path:

            continue

        decision_by_relative_path[review_item.relative_path] = review_item.extra_artifact_decision

    for manual_override in previous_workspace_state.manual_overrides:

        if manual_override.merge_status != "preserved":

            continue

        override_text = compose_manual_override_text(manual_override)
        if not override_text.strip():

            continue

        override_text_by_target_key[manual_override.target_key] = override_text.strip()

    updated_project_model = project_model
    if decision_by_relative_path:

        updated_project_model = apply_extra_artifact_decisions(updated_project_model, decision_by_relative_path)

    if not override_text_by_target_key:

        return updated_project_model

    updated_file_records = [
        replace(
            file_record,
            manual_override_text=override_text_by_target_key.get(build_file_target_key(file_record.relative_path), ""),
        )
        for file_record in updated_project_model.file_records
    ]

    updated_normalized_symbols: list[NormalizedTopLevelSymbol] = []
    for normalized_symbol in updated_project_model.normalized_symbols:

        updated_child_symbols = [
            replace(
                child_symbol,
                manual_override_text=override_text_by_target_key.get(
                    build_child_symbol_target_key(normalized_symbol, child_symbol),
                    "",
                ),
            )
            for child_symbol in normalized_symbol.child_symbols
        ]
        updated_normalized_symbols.append(
            replace(
                normalized_symbol,
                child_symbols=updated_child_symbols,
                manual_override_text=override_text_by_target_key.get(build_symbol_target_key(normalized_symbol), ""),
            )
        )

    return replace(
        updated_project_model,
        manual_override_text=override_text_by_target_key.get(build_project_target_key(updated_project_model.project_name), ""),
        file_records=updated_file_records,
        normalized_symbols=updated_normalized_symbols,
    )


# Find Review Item
def find_review_item(workspace_state: WorkspaceState, review_key: str) -> ReviewItem:

    """ Find Review Item """

    for review_item in workspace_state.review_items:

        if review_item.review_key == review_key:

            return review_item

    raise AssertionError(f"Review item not found: {review_key}")


# Summarize Review Items
def summarize_review_items(workspace_state: WorkspaceState) -> dict[str, int]:

    """ Summarize Review Items """

    open_review_items = [review_item for review_item in workspace_state.review_items if review_item.status == "open"]
    resolved_review_items = [review_item for review_item in workspace_state.review_items if review_item.status == "resolved"]

    return {
        "total": len(workspace_state.review_items),
        "open": len(open_review_items),
        "resolved": len(resolved_review_items),
        "open_warnings": sum(1 for review_item in open_review_items if review_item.severity == "warning"),
        "open_errors": sum(1 for review_item in open_review_items if review_item.severity == "error"),
    }


# Summarize Extra Artifact Decisions
def summarize_extra_artifact_decisions(workspace_state: WorkspaceState) -> dict[str, int]:

    """ Summarize Extra Artifact Decisions """

    decision_counts = {decision_key: 0 for decision_key in SUPPORTED_EXTRA_ARTIFACT_DECISIONS}
    for review_item in workspace_state.review_items:

        if review_item.review_kind != "extra-artifact-documentation-decision":

            continue

        decision_counts[review_item.extra_artifact_decision] = (
            decision_counts.get(review_item.extra_artifact_decision, 0) + 1
        )

    return decision_counts


# Summarize Manual Override Merge Statuses
def summarize_manual_override_merge_statuses(workspace_state: WorkspaceState) -> dict[str, int]:

    """ Summarize Manual Override Merge Statuses """

    merge_status_counts = {merge_status: 0 for merge_status in SUPPORTED_MANUAL_OVERRIDE_MERGE_STATUSES}
    for manual_override in workspace_state.manual_overrides:

        merge_status_counts[manual_override.merge_status] = (
            merge_status_counts.get(manual_override.merge_status, 0) + 1
        )

    return merge_status_counts


# Find Workspace Target
def find_workspace_target(workspace_state: WorkspaceState, target_key: str) -> WorkspaceTarget:

    """ Find Workspace Target """

    for tracked_target in workspace_state.tracked_targets:

        if tracked_target.target_key == target_key:

            return tracked_target

    raise AssertionError(f"Workspace target not found: {target_key}")


# Update Manual Override
def update_manual_override(
    workspace_state: WorkspaceState,
    target_key: str,
    override_text: str | None = None,
    section_name: str = "",
    clear_override: bool = False,
) -> WorkspaceState:

    """ Update Manual Override """

    assert not (clear_override and override_text is not None), (
        "Cannot provide override text and clear the override in the same update."
    )

    tracked_target = find_workspace_target(workspace_state, target_key)
    existing_override_map = {
        manual_override.target_key: manual_override
        for manual_override in workspace_state.manual_overrides
    }

    if clear_override:

        assert target_key in existing_override_map, f"Manual override not found: {target_key}"

    updated_manual_overrides: list[ManualOverrideRecord] = []
    override_was_updated = False
    for manual_override in workspace_state.manual_overrides:

        if manual_override.target_key != target_key:

            updated_manual_overrides.append(manual_override)
            continue

        override_was_updated = True
        if clear_override:

            if section_name.strip() and manual_override.curated_sections:

                remaining_curated_sections = [
                    curated_section
                    for curated_section in manual_override.curated_sections
                    if curated_section.section_name != section_name.strip()
                ]
                if remaining_curated_sections:

                    updated_manual_overrides.append(
                        replace(
                            manual_override,
                            override_text=compose_curated_override_text(remaining_curated_sections),
                            curated_sections=remaining_curated_sections,
                            updated_at_utc=resolve_current_utc_timestamp(),
                            expected_structure_fingerprint=tracked_target.structure_fingerprint,
                            merge_status="preserved",
                            status_detail="",
                        )
                    )

            continue

        next_curated_sections = resolve_updated_curated_sections(
            existing_curated_sections=manual_override.curated_sections,
            section_name=section_name,
            override_text=override_text or "",
        )
        updated_manual_overrides.append(
            ManualOverrideRecord(
                override_key=manual_override.override_key,
                target_key=manual_override.target_key,
                target_kind=manual_override.target_kind,
                override_text=resolve_persisted_override_text(next_curated_sections, override_text or "", section_name),
                updated_at_utc=resolve_current_utc_timestamp(),
                curated_sections=next_curated_sections,
                expected_structure_fingerprint=tracked_target.structure_fingerprint,
                merge_status="preserved",
                status_detail="",
            )
        )

    if not clear_override and not override_was_updated:

        initial_curated_sections = resolve_updated_curated_sections(
            existing_curated_sections=[],
            section_name=section_name,
            override_text=override_text or "",
        )
        updated_manual_overrides.append(
            ManualOverrideRecord(
                override_key=build_manual_override_key(target_key),
                target_key=target_key,
                target_kind=tracked_target.target_kind,
                override_text=resolve_persisted_override_text(initial_curated_sections, override_text or "", section_name),
                updated_at_utc=resolve_current_utc_timestamp(),
                curated_sections=initial_curated_sections,
                expected_structure_fingerprint=tracked_target.structure_fingerprint,
                merge_status="preserved",
            )
        )

    return WorkspaceState(
        manifest=workspace_state.manifest,
        tracked_targets=workspace_state.tracked_targets,
        review_items=workspace_state.review_items,
        manual_overrides=updated_manual_overrides,
    )


# Resolve Extra Artifact Decision
def resolve_extra_artifact_decision(project_model: TwinCATProjectModel, relative_path: str) -> str:

    """ Resolve Extra Artifact Decision """

    for extra_artifact_record in project_model.extra_artifact_records:

        if extra_artifact_record.relative_path == relative_path:

            return extra_artifact_record.documentation_decision_status

    return "pending"


# Resolve Merged Extra Artifact Decision
def resolve_merged_extra_artifact_decision(
    current_review_item: ReviewItem,
    previous_review_item: ReviewItem,
) -> str:

    """ Resolve Merged Extra Artifact Decision """

    if current_review_item.review_kind != "extra-artifact-documentation-decision":

        return current_review_item.extra_artifact_decision

    if previous_review_item.extra_artifact_decision in SUPPORTED_EXTRA_ARTIFACT_DECISIONS:

        return previous_review_item.extra_artifact_decision

    return current_review_item.extra_artifact_decision


# Build Manual Override Review Items
def build_manual_override_review_items(
    project_name: str,
    manual_overrides: list[ManualOverrideRecord],
) -> list[ReviewItem]:

    """ Build Manual Override Review Items """

    review_items: list[ReviewItem] = []
    project_target_key = build_project_target_key(project_name)

    for manual_override in manual_overrides:

        if manual_override.merge_status == "preserved":

            continue

        detail_message = manual_override.status_detail or "Manual override requires review before it can be reapplied."
        review_items.append(
            ReviewItem(
                review_key=build_manual_override_review_key(manual_override.override_key),
                target_key=project_target_key,
                review_kind="manual-override-compatibility",
                severity="warning",
                relative_path="",
                subject=manual_override.target_key,
                message=f"status={manual_override.merge_status} | {detail_message}",
                source_diagnostic=f"status={manual_override.merge_status} | {detail_message}",
            )
        )

    return review_items


# Resolve Merged Override Record
def resolve_merged_override_record(
    manual_override: ManualOverrideRecord,
    tracked_target: WorkspaceTarget | None,
    candidate_targets_by_identity: dict[tuple[str, str, str], list[WorkspaceTarget]],
) -> ManualOverrideRecord:

    """ Resolve Merged Override Record """

    if tracked_target is not None:

        if tracked_target.target_kind != manual_override.target_kind:

            return replace(
                manual_override,
                merge_status="incompatible",
                status_detail=(
                    f"Target kind changed from {manual_override.target_kind} to {tracked_target.target_kind} "
                    "and the override was not reapplied."
                ),
            )

        if (
            tracked_target.structure_fingerprint
            and manual_override.target_key
            and tracked_target.structure_fingerprint != resolve_expected_structure_fingerprint(
                manual_override,
                tracked_target,
            )
        ):

            return replace(
                manual_override,
                merge_status="review-needed",
                status_detail=(
                    "Target still exists but its structural fingerprint changed. "
                    "The override was kept for review and was not reapplied automatically."
                ),
            )

        return replace(
            manual_override,
            merge_status="preserved",
            status_detail="",
            target_key=tracked_target.target_key,
            target_kind=tracked_target.target_kind,
        )

    relocation_candidate = resolve_relocation_candidate(manual_override, candidate_targets_by_identity)
    if relocation_candidate is None:

        return replace(
            manual_override,
            merge_status="blocked",
            status_detail="Target no longer exists in the current generation output.",
        )

    if relocation_candidate.target_kind != manual_override.target_kind:

        return replace(
            manual_override,
            merge_status="incompatible",
            status_detail=(
                f"Target kind changed from {manual_override.target_kind} to {relocation_candidate.target_kind} "
                "and the override was not reapplied."
            ),
        )

    if relocation_candidate.structure_fingerprint and relocation_candidate.structure_fingerprint == resolve_expected_structure_fingerprint(
        manual_override,
        relocation_candidate,
    ):

        return replace(
            manual_override,
            target_key=relocation_candidate.target_key,
            target_kind=relocation_candidate.target_kind,
            merge_status="preserved",
            status_detail=(
                "Target was relocated but matched uniquely with the same structural fingerprint. "
                "The override was preserved automatically."
            ),
        )

    return replace(
        manual_override,
        target_key=relocation_candidate.target_key,
        target_kind=relocation_candidate.target_kind,
        merge_status="review-needed",
        status_detail=(
            "A unique relocation candidate was found, but its structure changed. "
            "The override was kept for review and was not reapplied automatically."
        ),
    )


# Resolve Relocation Candidate
def resolve_relocation_candidate(
    manual_override: ManualOverrideRecord,
    candidate_targets_by_identity: dict[tuple[str, str, str], list[WorkspaceTarget]],
) -> WorkspaceTarget | None:

    """ Resolve Relocation Candidate """

    candidate_identity = resolve_override_candidate_identity(manual_override)
    candidate_targets = candidate_targets_by_identity.get(candidate_identity, [])
    if len(candidate_targets) != 1:

        return None

    return candidate_targets[0]


# Resolve Override Candidate Identity
def resolve_override_candidate_identity(manual_override: ManualOverrideRecord) -> tuple[str, str, str]:

    """ Resolve Override Candidate Identity """

    target_display_name = resolve_target_display_name_from_override(manual_override)
    parent_display_name = resolve_parent_display_name_from_override(manual_override)
    return (
        manual_override.target_kind,
        target_display_name,
        parent_display_name,
    )


# Resolve Expected Structure Fingerprint
def resolve_expected_structure_fingerprint(
    manual_override: ManualOverrideRecord,
    fallback_target: WorkspaceTarget | None = None,
) -> str:

    """ Resolve Expected Structure Fingerprint """

    if manual_override.expected_structure_fingerprint:

        return manual_override.expected_structure_fingerprint

    if fallback_target is not None:

        return fallback_target.structure_fingerprint

    return ""


# Resolve Target Display Name From Override
def resolve_target_display_name_from_override(manual_override: ManualOverrideRecord) -> str:

    """ Resolve Target Display Name From Override """

    target_key_parts = manual_override.target_key.split("::")
    if manual_override.target_kind == "project":

        return target_key_parts[-1] if target_key_parts else ""

    if manual_override.target_kind == "file":

        relative_path = target_key_parts[-1] if target_key_parts else ""
        return Path(relative_path).stem if relative_path else ""

    if manual_override.target_kind == "symbol":

        return target_key_parts[-1] if target_key_parts else ""

    if manual_override.target_kind == "child-symbol":

        if len(target_key_parts) >= 5:

            return f"{target_key_parts[2]}.{target_key_parts[4]}"

    return ""


# Resolve Parent Display Name From Override
def resolve_parent_display_name_from_override(manual_override: ManualOverrideRecord) -> str:

    """ Resolve Parent Display Name From Override """

    target_key_parts = manual_override.target_key.split("::")
    if manual_override.target_kind == "file":

        return ""

    if manual_override.target_kind == "symbol":

        relative_path = target_key_parts[1] if len(target_key_parts) >= 3 else ""
        return Path(relative_path).stem if relative_path else ""

    if manual_override.target_kind == "child-symbol":

        return target_key_parts[2] if len(target_key_parts) >= 5 else ""

    return ""


# Normalize Manual Override Dictionary
def normalize_manual_override_dictionary(manual_override_dictionary: dict) -> dict:

    """ Normalize Manual Override Dictionary """

    normalized_dictionary = dict(manual_override_dictionary)
    merge_status = normalized_dictionary.get("merge_status", "preserved")

    legacy_merge_status_map = {
        "active": "preserved",
        "orphaned": "blocked",
    }
    merge_status = legacy_merge_status_map.get(merge_status, merge_status)
    assert merge_status in SUPPORTED_MANUAL_OVERRIDE_MERGE_STATUSES, (
        f"Unsupported manual override merge status: {merge_status}"
    )

    normalized_dictionary["merge_status"] = merge_status
    normalized_dictionary["curated_sections"] = [
        CuratedSectionRecord(**curated_section_dictionary)
        for curated_section_dictionary in normalized_dictionary.get("curated_sections", [])
    ]
    if normalized_dictionary["curated_sections"]:

        normalized_dictionary["override_text"] = compose_curated_override_text(normalized_dictionary["curated_sections"])

    normalized_dictionary.setdefault("expected_structure_fingerprint", "")
    normalized_dictionary.setdefault("status_detail", "")
    return normalized_dictionary


# Compose Manual Override Text
def compose_manual_override_text(manual_override: ManualOverrideRecord) -> str:

    """ Compose Manual Override Text """

    if manual_override.curated_sections:

        return compose_curated_override_text(manual_override.curated_sections)

    return manual_override.override_text


# Compose Curated Override Text
def compose_curated_override_text(curated_sections: list[CuratedSectionRecord]) -> str:

    """ Compose Curated Override Text """

    composed_sections: list[str] = []

    for curated_section in curated_sections:

        section_name = curated_section.section_name.strip()
        section_text = curated_section.section_text.strip()
        if not section_name or not section_text:

            continue

        composed_sections.append(f"[{section_name}]\n{section_text}")

    return "\n\n".join(composed_sections).strip()


# Resolve Updated Curated Sections
def resolve_updated_curated_sections(
    existing_curated_sections: list[CuratedSectionRecord],
    section_name: str,
    override_text: str,
) -> list[CuratedSectionRecord]:

    """ Resolve Updated Curated Sections """

    normalized_section_name = section_name.strip()
    normalized_override_text = override_text.strip()
    if not normalized_section_name:

        return []

    updated_curated_sections: list[CuratedSectionRecord] = []
    section_was_updated = False

    for curated_section in existing_curated_sections:

        if curated_section.section_name != normalized_section_name:

            updated_curated_sections.append(curated_section)
            continue

        section_was_updated = True
        if normalized_override_text:

            updated_curated_sections.append(
                CuratedSectionRecord(
                    section_name=normalized_section_name,
                    section_text=normalized_override_text,
                )
            )

    if not section_was_updated and normalized_override_text:

        updated_curated_sections.append(
            CuratedSectionRecord(
                section_name=normalized_section_name,
                section_text=normalized_override_text,
            )
        )

    return updated_curated_sections


# Resolve Persisted Override Text
def resolve_persisted_override_text(
    curated_sections: list[CuratedSectionRecord],
    override_text: str,
    section_name: str,
) -> str:

    """ Resolve Persisted Override Text """

    if section_name.strip():

        return compose_curated_override_text(curated_sections)

    return override_text.strip()


# Build Project Target Key
def build_project_target_key(project_name: str) -> str:

    """ Build Project Target Key """

    return f"project::{project_name}"


# Build Manual Override Key
def build_manual_override_key(target_key: str) -> str:

    """ Build Manual Override Key """

    override_hash = sha1(target_key.encode("utf-8")).hexdigest()[:16]
    return f"override::{override_hash}"


# Build Manual Override Review Key
def build_manual_override_review_key(override_key: str) -> str:

    """ Build Manual Override Review Key """

    review_hash = sha1(override_key.encode("utf-8")).hexdigest()[:16]
    return f"review::{review_hash}"


# Build File Target Key
def build_file_target_key(relative_path: str) -> str:

    """ Build File Target Key """

    return f"file::{relative_path}"


# Build Symbol Target Key
def build_symbol_target_key(normalized_symbol: NormalizedTopLevelSymbol) -> str:

    """ Build Symbol Target Key """

    return f"symbol::{normalized_symbol.source_relative_path}::{normalized_symbol.symbol_name}"


# Build Child Symbol Target Key
def build_child_symbol_target_key(
    parent_symbol: NormalizedTopLevelSymbol,
    child_symbol: NormalizedChildSymbol,
) -> str:

    """ Build Child Symbol Target Key """

    return (
        f"child-symbol::{parent_symbol.source_relative_path}::"
        f"{parent_symbol.symbol_name}::{child_symbol.child_kind}::{child_symbol.child_name}"
    )


# Resolve Review Target Key
def resolve_review_target_key(
    project_name: str,
    review_kind: str,
    relative_path: str,
    subject: str,
) -> str:

    """ Resolve Review Target Key """

    if not relative_path:

        return build_project_target_key(project_name)

    if review_kind.endswith("clarification") and subject:

        return f"symbol::{relative_path}::{subject}"

    return build_file_target_key(relative_path)


# Build Review Key
def build_review_key(review_kind: str, relative_path: str, subject: str, message: str) -> str:

    """ Build Review Key """

    review_identity = " | ".join([review_kind, relative_path, subject, message])
    review_hash = sha1(review_identity.encode("utf-8")).hexdigest()[:16]
    return f"review::{review_hash}"


# Resolve Current UTC Timestamp
def resolve_current_utc_timestamp() -> str:

    """ Resolve Current UTC Timestamp """

    return datetime.now(timezone.utc).isoformat()
