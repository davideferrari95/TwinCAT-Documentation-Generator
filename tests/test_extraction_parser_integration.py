""" Extraction Parser Integration Tests """

from pathlib import Path
import shutil
import sys
import tempfile


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SOURCE_ROOT = PROJECT_ROOT / "src"

if str(SOURCE_ROOT) not in sys.path:

    sys.path.insert(0, str(SOURCE_ROOT))

from twincat_docs_generator.twincat_project import build_project_model, detect_project_root
from twincat_docs_generator.model import resolve_absolute_path


# Test Build Project Model Integration On Fb Motor
def test_build_project_model_integration_on_fb_motor() -> None:

    """ Test Build Project Model Integration On Fb Motor """

    project_path = PROJECT_ROOT / "example" / "FB_Motor"
    detected_project_root = detect_project_root(project_path)

    with tempfile.TemporaryDirectory() as temporary_directory:

        output_root = Path(temporary_directory) / "fb_motor_docs"
        project_model = build_project_model(detected_project_root, output_root, "local")

        assert project_model.project_name == "FB_Motor", "Expected FB_Motor project name."
        assert project_model.project_root == resolve_absolute_path(detected_project_root), (
            "Expected normalized absolute project root in the project model."
        )
        assert project_model.resolved_input_path == resolve_absolute_path(detected_project_root), (
            "Expected normalized absolute resolved input path in the project model."
        )
        assert project_model.root_detection_confidence == "weak", "Expected current FB_Motor root-detection confidence."
        assert project_model.extraction_mode == "native-twincat", "Expected native-only extraction mode for FB_Motor."
        assert not project_model.plcopen_candidate_records, "Did not expect PlcOpen candidates in FB_Motor."
        assert len(project_model.file_records) == 49, "Expected stable extracted file count for FB_Motor."
        assert len(project_model.normalized_symbols) == 49, "Expected stable normalized symbol count for FB_Motor."

        parsed_file_records = [file_record for file_record in project_model.file_records if file_record.parsed_declaration is not None]
        assert len(parsed_file_records) == 49, "Expected parsed declarations for all extracted FB_Motor files."
        assert any(file_record.parsed_declaration.symbol_kind == "FUNCTION_BLOCK" for file_record in parsed_file_records), (
            "Expected at least one parsed function block."
        )
        assert any(file_record.parsed_declaration.symbol_kind == "STRUCT" for file_record in parsed_file_records), (
            "Expected at least one parsed struct declaration."
        )
        assert any(normalized_symbol.symbol_kind == "FUNCTION_BLOCK" for normalized_symbol in project_model.normalized_symbols), (
            "Expected at least one normalized function block symbol."
        )
        assert any("Project root confidence is weak" in diagnostic for diagnostic in project_model.diagnostics), (
            "Expected weak-root diagnostic in integration model."
        )
        assert any("native TwinCAT extraction only" in diagnostic for diagnostic in project_model.diagnostics), (
            "Expected native-only extraction diagnostic."
        )
        assert "\\" not in project_model.generated_publish_dir, "Expected normalized generated publish dir separators."

        described_contract_symbol = next(
            normalized_symbol
            for normalized_symbol in project_model.normalized_symbols
            if normalized_symbol.semantic_description is not None
            and normalized_symbol.semantic_description.input_contract_items
        )
        assert described_contract_symbol.semantic_description is not None, (
            "Expected at least one normalized symbol with a semantic contract."
        )
        assert described_contract_symbol.semantic_description.side_effect_items, (
            "Expected semantic contracts to expose side effects when implementation evidence is available."
        )
        assert project_model.project_semantic_summary is not None, "Expected a project semantic summary for FB_Motor."
        assert project_model.project_semantic_summary.collaboration_summary, (
            "Expected project semantic summaries to explain how the main files collaborate."
        )
        assert any(
            file_record.file_semantic_summary is not None and file_record.file_semantic_summary.subsystem_role_summary
            for file_record in project_model.file_records
        ), "Expected file semantic summaries to expose subsystem-role inference."


# Test Build Project Model Detects Plcopen Candidate
def test_build_project_model_detects_plcopen_candidate() -> None:

    """ Test Build Project Model Detects Plcopen Candidate """

    project_path = PROJECT_ROOT / "example" / "FB_Motor"

    with tempfile.TemporaryDirectory() as temporary_directory:

        temporary_project_root = Path(temporary_directory) / "FB_Motor_Copy"
        shutil.copytree(project_path, temporary_project_root)
        (temporary_project_root / "PlcOpen").mkdir(parents=True, exist_ok=True)
        (temporary_project_root / "PlcOpen" / "PlcOpen.xml").write_text(
            "<project />",
            encoding="utf-8",
        )

        detected_project_root = detect_project_root(temporary_project_root)
        output_root = Path(temporary_directory) / "fb_motor_docs"
        project_model = build_project_model(detected_project_root, output_root, "local")

        assert project_model.extraction_mode == "plcopen-assisted", "Expected PlcOpen-assisted extraction mode."
        assert len(project_model.plcopen_candidate_records) == 1, "Expected one PlcOpen candidate record."
        assert project_model.plcopen_candidate_records[0].relative_path == "PlcOpen/PlcOpen.xml", (
            "Expected stored relative path for the PlcOpen candidate."
        )
        assert any("PlcOpen XML candidate detected" in diagnostic for diagnostic in project_model.diagnostics), (
            "Expected PlcOpen detection diagnostic."
        )


# Test Build Project Model Parses Twincat Project Artifact Details
def test_build_project_model_parses_twincat_project_artifact_details() -> None:

    """ Test Build Project Model Parses Twincat Project Artifact Details """

    project_path = PROJECT_ROOT / "example" / "CamLab"
    detected_project_root = detect_project_root(project_path)

    with tempfile.TemporaryDirectory() as temporary_directory:

        output_root = Path(temporary_directory) / "camlab_docs"
        project_model = build_project_model(detected_project_root, output_root, "local")

        artifact_detail_records = project_model.project_artifact_detail_records
        artifact_categories = {detail_record.artifact_category for detail_record in artifact_detail_records}
        artifact_paths = {detail_record.relative_path for detail_record in artifact_detail_records}

        assert artifact_detail_records, "Expected structured TwinCAT artifact detail records for CamLab."
        assert "twincat-solution" in artifact_categories, "Expected parsed solution artifact details."
        assert "twincat-project" in artifact_categories, "Expected parsed TwinCAT project artifact details."
        assert "plc-project" in artifact_categories, "Expected parsed PLC project artifact details."
        assert "plc-module-class" in artifact_categories, "Expected parsed TMC artifact details."
        assert "plc-task-object" in artifact_categories, "Expected parsed task object artifact details."
        assert "CamLab_Project.sln" in artifact_paths, "Expected root solution artifact detail record."
        assert "MotorController/CamLab.tsproj" in artifact_paths, "Expected TwinCAT project artifact detail record."
        assert any(
            detail_record.related_paths and "MotorController/CamLab.tsproj" in detail_record.related_paths
            for detail_record in artifact_detail_records
            if detail_record.artifact_category == "twincat-solution"
        ), "Expected solution artifact to reference the nested TwinCAT project."
        assert any(
            detail_record.metadata_items and any("compile-item-count=" in metadata_item for metadata_item in detail_record.metadata_items)
            for detail_record in artifact_detail_records
            if detail_record.artifact_category == "plc-project"
        ), "Expected PLC project artifact metadata to include compile counts."
        assert any(
            detail_record.metadata_items and any("pou-call=MAIN" in metadata_item for metadata_item in detail_record.metadata_items)
            for detail_record in artifact_detail_records
            if detail_record.relative_path.endswith("PlcTask.TcTTO")
        ), "Expected PlcTask task-object metadata to include the linked POU call."


# Test Build Project Model Parses Safety Artifact Details
def test_build_project_model_parses_safety_artifact_details() -> None:

    """ Test Build Project Model Parses Safety Artifact Details """

    project_path = PROJECT_ROOT / "example" / "CamLab"
    detected_project_root = detect_project_root(project_path)

    with tempfile.TemporaryDirectory() as temporary_directory:

        output_root = Path(temporary_directory) / "camlab_docs"
        project_model = build_project_model(detected_project_root, output_root, "local")

        safety_artifact_detail_records = project_model.safety_artifact_detail_records
        artifact_categories = {detail_record.artifact_category for detail_record in safety_artifact_detail_records}
        artifact_paths = {detail_record.relative_path for detail_record in safety_artifact_detail_records}

        assert safety_artifact_detail_records, "Expected structured Safety artifact detail records for CamLab."
        assert "safety-project" in artifact_categories, "Expected parsed Safety project records."
        assert "safety-logic" in artifact_categories, "Expected parsed Safety logic records."
        assert "safety-diagram" in artifact_categories, "Expected parsed Safety diagram records."
        assert "safety-alias-device" in artifact_categories, "Expected parsed Safety alias-device records."
        assert "safety-configuration" in artifact_categories, "Expected parsed Safety configuration records."
        assert "MotorController/ProgSafety/ProgSafety.splcproj" in artifact_paths, (
            "Expected Safety project detail record for CamLab."
        )
        assert any(
            detail_record.related_paths and "TwinSafeGroup1/TwinSafeGroup1.sal" in detail_record.related_paths
            for detail_record in safety_artifact_detail_records
            if detail_record.artifact_category == "safety-project"
        ), "Expected Safety project record to reference the main Safety logic file."
        assert any(
            detail_record.metadata_items and any("network-count=" in metadata_item for metadata_item in detail_record.metadata_items)
            for detail_record in safety_artifact_detail_records
            if detail_record.artifact_category == "safety-logic"
        ), "Expected Safety logic metadata to include network counts."
        primary_logic_record = next(
            detail_record
            for detail_record in safety_artifact_detail_records
            if detail_record.artifact_category == "safety-logic"
        )
        primary_diagram_record = next(
            detail_record
            for detail_record in safety_artifact_detail_records
            if detail_record.artifact_category == "safety-diagram"
        )
        alias_device_record = next(
            detail_record
            for detail_record in safety_artifact_detail_records
            if detail_record.artifact_category == "safety-alias-device"
        )
        assert primary_logic_record.network_records, "Expected parsed Safety logic networks."
        assert primary_logic_record.group_alias_ports, "Expected parsed Safety group alias ports."
        assert primary_logic_record.variable_records, "Expected parsed Safety variable records."
        assert any(network_record.absolute_bounds for network_record in primary_logic_record.network_records), (
            "Expected diagram bounds to enrich parsed Safety networks."
        )
        assert primary_diagram_record.diagram_bounds_by_moniker, "Expected parsed Safety diagram bounds by moniker."
        assert primary_diagram_record.related_paths == ["MotorController/ProgSafety/TwinSafeGroup1/TwinSafeGroup1.sal"], (
            "Expected Safety diagram record to point back to the related `.sal` file."
        )
        assert alias_device_record.alias_device_id, "Expected parsed Safety alias-device SDS ID."
        assert alias_device_record.alias_device_io_records, "Expected parsed Safety alias-device IO records."
        assert any(
            detail_record.metadata_items and any("target-system-type=HSafetyPLC" in metadata_item for metadata_item in detail_record.metadata_items)
            for detail_record in safety_artifact_detail_records
            if detail_record.relative_path.endswith("TargetSystemConfig.xml")
        ), "Expected Safety configuration metadata to include target-system type."


# Test Build Project Model Parses Drive Manager Artifact Details
def test_build_project_model_parses_drive_manager_artifact_details() -> None:

    """ Test Build Project Model Parses Drive Manager Artifact Details """

    project_path = PROJECT_ROOT / "example" / "CamLab"
    detected_project_root = detect_project_root(project_path)

    with tempfile.TemporaryDirectory() as temporary_directory:

        output_root = Path(temporary_directory) / "camlab_docs"
        project_model = build_project_model(detected_project_root, output_root, "local")

        drive_manager_artifact_detail_records = project_model.drive_manager_artifact_detail_records
        artifact_categories = {detail_record.artifact_category for detail_record in drive_manager_artifact_detail_records}
        artifact_paths = {detail_record.relative_path for detail_record in drive_manager_artifact_detail_records}

        assert drive_manager_artifact_detail_records, "Expected structured Drive Manager artifact detail records for CamLab."
        assert "drive-manager-project" in artifact_categories, "Expected parsed Drive Manager project records."
        assert "drive-manager-drive" in artifact_categories, "Expected parsed Drive Manager drive records."
        assert "Drive Manager 2/Drive Manager 2.tcdmproj" in artifact_paths, (
            "Expected Drive Manager project detail record for CamLab."
        )
        assert any(
            detail_record.related_paths and "Drive 13 %28AX5206-0000-0215%29.tcdmdrv" in detail_record.related_paths
            for detail_record in drive_manager_artifact_detail_records
            if detail_record.artifact_category == "drive-manager-project"
        ), "Expected Drive Manager project record to reference the nested drive file."
        assert any(
            detail_record.metadata_items and any("drive-entry-count=" in metadata_item for metadata_item in detail_record.metadata_items)
            for detail_record in drive_manager_artifact_detail_records
            if detail_record.artifact_category == "drive-manager-project"
        ), "Expected Drive Manager project metadata to include drive-entry counts."
        assert any(
            detail_record.metadata_items and any("order-code=" in metadata_item for metadata_item in detail_record.metadata_items)
            for detail_record in drive_manager_artifact_detail_records
            if detail_record.artifact_category == "drive-manager-drive"
        ), "Expected Drive Manager drive metadata to include the drive order code."
        drive_record = next(
            detail_record
            for detail_record in drive_manager_artifact_detail_records
            if detail_record.artifact_category == "drive-manager-drive"
        )
        assert drive_record.linked_tc_project_path == "../MotorController/CamLab.tsproj", (
            "Expected Drive Manager drive records to keep the linked TwinCAT project path."
        )
        assert drive_record.io_item_path == "TIID^Device 2 (EtherCAT)^Drive 13 (AX5206-0000-0215)", (
            "Expected Drive Manager drive records to keep the linked TwinCAT IO item path."
        )
        assert drive_record.drive_section_records, "Expected structured Drive Manager drive sections."
        flattened_section_names: list[str] = []
        pending_section_records = list(drive_record.drive_section_records)
        while pending_section_records:

            section_record = pending_section_records.pop()
            flattened_section_names.append(section_record.section_name)
            pending_section_records.extend(section_record.child_sections)

        assert "Motor" in flattened_section_names, (
            "Expected structured Drive Manager sections to include motor data."
        )
        assert "Inverter" in flattened_section_names, (
            "Expected structured Drive Manager sections to include inverter configuration."
        )


# Test Build Project Model Parses Scope Artifact Details
def test_build_project_model_parses_scope_artifact_details() -> None:

    """ Test Build Project Model Parses Scope Artifact Details """

    project_path = PROJECT_ROOT / "example" / "CamLab"
    detected_project_root = detect_project_root(project_path)

    with tempfile.TemporaryDirectory() as temporary_directory:

        output_root = Path(temporary_directory) / "camlab_docs"
        project_model = build_project_model(detected_project_root, output_root, "local")

        scope_artifact_detail_records = project_model.scope_artifact_detail_records
        artifact_categories = {detail_record.artifact_category for detail_record in scope_artifact_detail_records}
        artifact_paths = {detail_record.relative_path for detail_record in scope_artifact_detail_records}

        assert scope_artifact_detail_records, "Expected structured Scope artifact detail records for CamLab."
        assert "scope-project" in artifact_categories, "Expected parsed Scope project records."
        assert "scope-configuration" in artifact_categories, "Expected parsed Scope configuration records."
        assert "YT Scope Project1/YT Scope Project1.tcmproj" in artifact_paths, (
            "Expected Scope project detail record for CamLab."
        )
        assert any(
            detail_record.related_paths and "YT Scope Project.tcscopex" in detail_record.related_paths
            for detail_record in scope_artifact_detail_records
            if detail_record.artifact_category == "scope-project"
        ), "Expected Scope project record to reference the nested scope configuration."
        assert any(
            detail_record.metadata_items and any("scope-entry-count=" in metadata_item for metadata_item in detail_record.metadata_items)
            for detail_record in scope_artifact_detail_records
            if detail_record.artifact_category == "scope-project"
        ), "Expected Scope project metadata to include scope-entry counts."
        assert any(
            detail_record.metadata_items and any("symbol-count=" in metadata_item for metadata_item in detail_record.metadata_items)
            for detail_record in scope_artifact_detail_records
            if detail_record.artifact_category == "scope-configuration"
        ), "Expected Scope configuration metadata to include symbol counts."
        scope_configuration_record = next(
            detail_record
            for detail_record in scope_artifact_detail_records
            if detail_record.artifact_category == "scope-configuration"
        )
        assert scope_configuration_record.scope_signal_names, "Expected parsed scope configurations to expose signal names."
        assert scope_configuration_record.scope_description, "Expected parsed scope configurations to expose a generated description."
        assert "DriveFeedback_Velocity" in scope_configuration_record.scope_signal_names, (
            "Expected scope signal extraction to keep representative signal names."
        )
