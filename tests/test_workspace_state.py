""" Workspace State Tests """

from dataclasses import replace
from pathlib import Path
import sys
import tempfile


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SOURCE_ROOT = PROJECT_ROOT / "src"

if str(SOURCE_ROOT) not in sys.path:

    sys.path.insert(0, str(SOURCE_ROOT))

from twincat_docs_generator.twincat_project import build_project_model, detect_project_root
from twincat_docs_generator.workspace_state import (
    apply_workspace_review_state_to_project_model,
    build_workspace_state,
    build_project_target_key,
    build_workspace_state_from_dictionary,
    ManualOverrideRecord,
    WorkspaceManifest,
    WorkspaceState,
    update_review_item,
    update_manual_override,
)


# Test Extra Artifact Decisions Merge Forward Into Project Model
def test_extra_artifact_decisions_merge_forward_into_project_model() -> None:

    """ Test Extra Artifact Decisions Merge Forward Into Project Model """

    project_path = PROJECT_ROOT / "example" / "FB_Motor"
    detected_project_root = detect_project_root(project_path)

    with tempfile.TemporaryDirectory() as temporary_directory:

        output_root = Path(temporary_directory) / "fb_motor_docs"
        project_model = build_project_model(detected_project_root, output_root, "local")
        workspace_state = build_workspace_state(
            project_model=project_model,
            generation_mode="incremental",
            resume_enabled=True,
        )

        review_item = next(
            review_item
            for review_item in workspace_state.review_items
            if review_item.review_kind == "extra-artifact-documentation-decision"
        )
        updated_workspace_state = update_review_item(
            workspace_state=workspace_state,
            review_key=review_item.review_key,
            status="resolved",
            extra_artifact_decision="general-summary-only",
        )
        updated_project_model = apply_workspace_review_state_to_project_model(project_model, updated_workspace_state)

        updated_extra_artifact_record = next(
            extra_artifact_record
            for extra_artifact_record in updated_project_model.extra_artifact_records
            if extra_artifact_record.relative_path == review_item.relative_path
        )

        assert updated_extra_artifact_record.documentation_decision_status == "general-summary-only", (
            "Expected persisted extra artifact decision to flow back into the project model."
        )


# Test Manual Override Text Flows Back Into Project Model
def test_manual_override_text_flows_back_into_project_model() -> None:

    """ Test Manual Override Text Flows Back Into Project Model """

    project_path = PROJECT_ROOT / "example" / "FB_Motor"
    detected_project_root = detect_project_root(project_path)

    with tempfile.TemporaryDirectory() as temporary_directory:

        output_root = Path(temporary_directory) / "fb_motor_docs"
        project_model = build_project_model(detected_project_root, output_root, "local")
        workspace_state = build_workspace_state(
            project_model=project_model,
            generation_mode="incremental",
            resume_enabled=True,
        )

        project_target_key = build_project_target_key(project_model.project_name)
        updated_workspace_state = update_manual_override(
            workspace_state=workspace_state,
            target_key=project_target_key,
            override_text="Curated project note for reruns.",
        )
        updated_project_model = apply_workspace_review_state_to_project_model(project_model, updated_workspace_state)

        assert updated_project_model.manual_override_text == "Curated project note for reruns.", (
            "Expected persisted project override text to flow back into the project model."
        )


# Test Structured Override Sections Flow Back Into Project Model
def test_structured_override_sections_flow_back_into_project_model() -> None:

    """ Test Structured Override Sections Flow Back Into Project Model """

    project_path = PROJECT_ROOT / "example" / "FB_Motor"
    detected_project_root = detect_project_root(project_path)

    with tempfile.TemporaryDirectory() as temporary_directory:

        output_root = Path(temporary_directory) / "fb_motor_docs"
        project_model = build_project_model(detected_project_root, output_root, "local")
        workspace_state = build_workspace_state(
            project_model=project_model,
            generation_mode="incremental",
            resume_enabled=True,
        )

        project_target_key = build_project_target_key(project_model.project_name)
        workspace_state = update_manual_override(
            workspace_state=workspace_state,
            target_key=project_target_key,
            section_name="Summary",
            override_text="Curated project summary.",
        )
        workspace_state = update_manual_override(
            workspace_state=workspace_state,
            target_key=project_target_key,
            section_name="Open Questions",
            override_text="Clarify commissioning assumptions.",
        )
        updated_project_model = apply_workspace_review_state_to_project_model(project_model, workspace_state)

        assert "[Summary]" in updated_project_model.manual_override_text, (
            "Expected structured override text to keep explicit section markers."
        )
        assert "[Open Questions]" in updated_project_model.manual_override_text, (
            "Expected multiple curated sections to be composed back into the project model."
        )


# Test Structured Override Section Can Be Cleared Independently
def test_structured_override_section_can_be_cleared_independently() -> None:

    """ Test Structured Override Section Can Be Cleared Independently """

    project_path = PROJECT_ROOT / "example" / "FB_Motor"
    detected_project_root = detect_project_root(project_path)

    with tempfile.TemporaryDirectory() as temporary_directory:

        output_root = Path(temporary_directory) / "fb_motor_docs"
        project_model = build_project_model(detected_project_root, output_root, "local")
        workspace_state = build_workspace_state(
            project_model=project_model,
            generation_mode="incremental",
            resume_enabled=True,
        )

        project_target_key = build_project_target_key(project_model.project_name)
        workspace_state = update_manual_override(
            workspace_state=workspace_state,
            target_key=project_target_key,
            section_name="Summary",
            override_text="Curated project summary.",
        )
        workspace_state = update_manual_override(
            workspace_state=workspace_state,
            target_key=project_target_key,
            section_name="Open Questions",
            override_text="Clarify commissioning assumptions.",
        )
        workspace_state = update_manual_override(
            workspace_state=workspace_state,
            target_key=project_target_key,
            section_name="Summary",
            clear_override=True,
        )

        persisted_override = next(iter(workspace_state.manual_overrides))
        assert len(persisted_override.curated_sections) == 1, (
            "Expected one curated section to remain after clearing a single section."
        )
        assert persisted_override.curated_sections[0].section_name == "Open Questions", (
            "Expected the non-cleared curated section to remain preserved."
        )


# Test Blocked Manual Override Is Surfaced During Incremental Merge
def test_blocked_manual_override_is_surfaced_during_incremental_merge() -> None:

    """ Test Orphaned Manual Override Is Surfaced During Incremental Merge """

    project_path = PROJECT_ROOT / "example" / "FB_Motor"
    detected_project_root = detect_project_root(project_path)

    with tempfile.TemporaryDirectory() as temporary_directory:

        output_root = Path(temporary_directory) / "fb_motor_docs"
        project_model = build_project_model(detected_project_root, output_root, "local")
        previous_workspace_state = WorkspaceState(
            manifest=WorkspaceManifest(
                format_version=1,
                project_name=project_model.project_name,
                source_project_root=project_model.project_root,
                resolved_input_path=project_model.resolved_input_path,
                publish_target=project_model.publish_target,
                site_mode=project_model.site_mode,
                release_hidden_section_keys=project_model.release_hidden_section_keys,
                generated_source_dir=project_model.generated_source_dir,
                generated_build_dir=project_model.generated_build_dir,
                generated_publish_dir=project_model.generated_publish_dir,
                generated_at_utc="2026-03-23T00:00:00+00:00",
                generation_mode="incremental",
                resume_enabled=True,
            ),
            manual_overrides=[
                ManualOverrideRecord(
                    override_key="override::missing",
                    target_key="file::Missing/Removed.TcPOU",
                    target_kind="file",
                    override_text="This should become orphaned.",
                    updated_at_utc="2026-03-23T00:00:00+00:00",
                )
            ],
        )

        merged_workspace_state = build_workspace_state(
            project_model=project_model,
            generation_mode="incremental",
            resume_enabled=True,
            previous_workspace_state=previous_workspace_state,
        )

        orphaned_override = next(iter(merged_workspace_state.manual_overrides))
        compatibility_review = next(
            review_item
            for review_item in merged_workspace_state.review_items
            if review_item.review_kind == "manual-override-compatibility"
        )

        assert orphaned_override.merge_status == "blocked", "Expected missing target override to be marked blocked."
        assert "no longer exists" in orphaned_override.status_detail, "Expected blocked override status detail."
        assert compatibility_review.subject == "file::Missing/Removed.TcPOU", (
            "Expected compatibility review item to identify the blocked target."
        )
        assert "status=blocked" in compatibility_review.message, (
            "Expected compatibility review item to expose the blocked merge state."
        )


# Test Legacy Manual Override Merge Statuses Normalize On Load
def test_legacy_manual_override_merge_statuses_normalize_on_load() -> None:

    """ Test Legacy Manual Override Merge Statuses Normalize On Load """

    workspace_state = build_workspace_state_from_dictionary(
        {
            "manifest": {
                "format_version": 1,
                "project_name": "FB_Motor",
                "source_project_root": "example/FB_Motor",
                "resolved_input_path": "example/FB_Motor",
                "publish_target": "local",
                "site_mode": "debug",
                "release_hidden_section_keys": ["diagnostics", "extra_artifacts"],
                "generated_source_dir": "output/fb_motor_docs/source",
                "generated_build_dir": "output/fb_motor_docs/_build/html",
                "generated_publish_dir": "output/fb_motor_docs/publish/local",
                "generated_at_utc": "2026-03-24T00:00:00+00:00",
                "generation_mode": "incremental",
                "resume_enabled": True,
            },
            "manual_overrides": [
                {
                    "override_key": "override::one",
                    "target_key": "project::FB_Motor",
                    "target_kind": "project",
                    "override_text": "Legacy active override",
                    "updated_at_utc": "2026-03-24T00:00:00+00:00",
                    "merge_status": "active",
                },
                {
                    "override_key": "override::two",
                    "target_key": "file::Missing/Removed.TcPOU",
                    "target_kind": "file",
                    "override_text": "Legacy orphaned override",
                    "updated_at_utc": "2026-03-24T00:00:00+00:00",
                    "merge_status": "orphaned",
                },
            ],
        }
    )

    assert workspace_state.manual_overrides[0].merge_status == "preserved", (
        "Expected legacy active merge status to normalize to preserved."
    )
    assert workspace_state.manual_overrides[1].merge_status == "blocked", (
        "Expected legacy orphaned merge status to normalize to blocked."
    )


# Test Relocated Manual Override Is Preserved When Unique Match Exists
def test_relocated_manual_override_is_preserved_when_unique_match_exists() -> None:

    """ Test Relocated Manual Override Is Preserved When Unique Match Exists """

    project_path = PROJECT_ROOT / "example" / "FB_Motor"
    detected_project_root = detect_project_root(project_path)

    with tempfile.TemporaryDirectory() as temporary_directory:

        output_root = Path(temporary_directory) / "fb_motor_docs"
        project_model = build_project_model(detected_project_root, output_root, "local")
        current_workspace_state = build_workspace_state(
            project_model=project_model,
            generation_mode="incremental",
            resume_enabled=True,
        )

        current_file_target = next(
            tracked_target
            for tracked_target in current_workspace_state.tracked_targets
            if tracked_target.target_kind == "file" and tracked_target.display_name == "FB_Motor"
        )

        previous_workspace_state = WorkspaceState(
            manifest=current_workspace_state.manifest,
            manual_overrides=[
                ManualOverrideRecord(
                    override_key="override::relocated",
                    target_key="file::Legacy/Folder/FB_Motor.TcPOU",
                    target_kind="file",
                    override_text="Relocated override.",
                    updated_at_utc="2026-03-24T00:00:00+00:00",
                    expected_structure_fingerprint=current_file_target.structure_fingerprint,
                )
            ],
        )

        merged_workspace_state = build_workspace_state(
            project_model=project_model,
            generation_mode="incremental",
            resume_enabled=True,
            previous_workspace_state=previous_workspace_state,
        )

        preserved_override = next(iter(merged_workspace_state.manual_overrides))
        assert preserved_override.merge_status == "preserved", (
            "Expected a uniquely relocated target with matching fingerprint to preserve the override."
        )
        assert preserved_override.target_key == current_file_target.target_key, (
            "Expected preserved override to rebind to the current target key."
        )


# Test Override Becomes Review Needed When Structure Changes
def test_override_becomes_review_needed_when_structure_changes() -> None:

    """ Test Override Becomes Review Needed When Structure Changes """

    project_path = PROJECT_ROOT / "example" / "FB_Motor"
    detected_project_root = detect_project_root(project_path)

    with tempfile.TemporaryDirectory() as temporary_directory:

        output_root = Path(temporary_directory) / "fb_motor_docs"
        project_model = build_project_model(detected_project_root, output_root, "local")
        current_workspace_state = build_workspace_state(
            project_model=project_model,
            generation_mode="incremental",
            resume_enabled=True,
        )

        project_target = next(
            tracked_target
            for tracked_target in current_workspace_state.tracked_targets
            if tracked_target.target_kind == "project"
        )

        previous_workspace_state = WorkspaceState(
            manifest=current_workspace_state.manifest,
            manual_overrides=[
                ManualOverrideRecord(
                    override_key="override::review",
                    target_key=project_target.target_key,
                    target_kind="project",
                    override_text="Needs review.",
                    updated_at_utc="2026-03-24T00:00:00+00:00",
                    expected_structure_fingerprint="outdatedfingerprint",
                )
            ],
        )

        merged_workspace_state = build_workspace_state(
            project_model=project_model,
            generation_mode="incremental",
            resume_enabled=True,
            previous_workspace_state=previous_workspace_state,
        )

        review_needed_override = next(iter(merged_workspace_state.manual_overrides))
        compatibility_review = next(
            review_item
            for review_item in merged_workspace_state.review_items
            if review_item.review_kind == "manual-override-compatibility"
        )

        assert review_needed_override.merge_status == "review-needed", (
            "Expected structure mismatch to keep the override in a review-needed state."
        )
        assert "structural fingerprint changed" in review_needed_override.status_detail, (
            "Expected review-needed override to explain the structural mismatch."
        )
        assert "status=review-needed" in compatibility_review.message, (
            "Expected compatibility review item to expose the review-needed state."
        )
