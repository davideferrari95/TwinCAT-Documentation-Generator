""" Project Model Validation Tests """

from pathlib import Path
import sys


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SOURCE_ROOT = PROJECT_ROOT / "src"

if str(SOURCE_ROOT) not in sys.path:

    sys.path.insert(0, str(SOURCE_ROOT))

from twincat_docs_generator.model import (
    NormalizedTopLevelSymbol,
    SemanticGenerationContract,
    TwinCATFileRecord,
    TwinCATProjectModel,
    resolve_absolute_path,
    resolve_relative_path,
    validate_project_model,
)


# Test Validate Project Model Accepts Coherent Minimal Model
def test_validate_project_model_accepts_coherent_minimal_model() -> None:

    """ Test Validate Project Model Accepts Coherent Minimal Model """

    file_record = TwinCATFileRecord(
        relative_path="POUs/FB_Test.TcPOU",
        folder_path="POUs",
        suffix=".TcPOU",
        extraction_status="extracted",
        container_tag="POU",
        object_name="FB_Test",
        top_level_group="POUs",
        implementation_present=False,
        implementation_text="",
        declaration_preview="FUNCTION_BLOCK FB_Test",
    )
    normalized_symbol = NormalizedTopLevelSymbol(
        symbol_name="FB_Test",
        symbol_kind="FUNCTION_BLOCK",
        source_relative_path="POUs/FB_Test.TcPOU",
        folder_path="POUs",
        source_object_type="POU",
    )
    project_model = TwinCATProjectModel(
        project_name="ExampleProject",
        resolved_input_path="C:/example/ExampleProject",
        project_root="C:/example/ExampleProject",
        root_detection_confidence="strong",
        extraction_mode="native-twincat",
        semantic_generation_contract=SemanticGenerationContract(
            runtime_mode="tool-native",
            analyzer_kind="rule-based-local",
            evidence_policy="deterministic-local-evidence",
            codex_runtime_required=False,
            release_ready=True,
        ),
        publish_target="local",
        site_mode="debug",
        release_hidden_section_keys=["diagnostics", "extra_artifacts"],
        generated_source_dir="C:/example/output/source",
        generated_build_dir="C:/example/output/_build/html",
        generated_publish_dir="C:/example/output/publish/local",
        file_records=[file_record],
        normalized_symbols=[normalized_symbol],
    )

    validated_model = validate_project_model(project_model)
    assert validated_model is project_model, "Expected validation to return the original coherent model."


# Test Validate Project Model Rejects Unknown Symbol Source File
def test_validate_project_model_rejects_unknown_symbol_source_file() -> None:

    """ Test Validate Project Model Rejects Unknown Symbol Source File """

    project_model = TwinCATProjectModel(
        project_name="ExampleProject",
        resolved_input_path="C:/example/ExampleProject",
        project_root="C:/example/ExampleProject",
        root_detection_confidence="strong",
        extraction_mode="native-twincat",
        semantic_generation_contract=SemanticGenerationContract(
            runtime_mode="tool-native",
            analyzer_kind="rule-based-local",
            evidence_policy="deterministic-local-evidence",
            codex_runtime_required=False,
            release_ready=True,
        ),
        publish_target="local",
        site_mode="debug",
        release_hidden_section_keys=["diagnostics", "extra_artifacts"],
        generated_source_dir="C:/example/output/source",
        generated_build_dir="C:/example/output/_build/html",
        generated_publish_dir="C:/example/output/publish/local",
        file_records=[],
        normalized_symbols=[
            NormalizedTopLevelSymbol(
                symbol_name="FB_Test",
                symbol_kind="FUNCTION_BLOCK",
                source_relative_path="POUs/FB_Test.TcPOU",
                folder_path="POUs",
                source_object_type="POU",
            )
        ],
    )

    try:

        validate_project_model(project_model)
        assert False, "Expected validation failure for missing symbol source file."

    except AssertionError as assertion_error:

        assert "source file not found" in str(assertion_error), "Expected missing source file validation error."


# Test Validate Project Model Rejects Invalid Publish Target
def test_validate_project_model_rejects_invalid_publish_target() -> None:

    """ Test Validate Project Model Rejects Invalid Publish Target """

    project_model = TwinCATProjectModel(
        project_name="ExampleProject",
        resolved_input_path="C:/example/ExampleProject",
        project_root="C:/example/ExampleProject",
        root_detection_confidence="strong",
        extraction_mode="native-twincat",
        semantic_generation_contract=SemanticGenerationContract(
            runtime_mode="tool-native",
            analyzer_kind="rule-based-local",
            evidence_policy="deterministic-local-evidence",
            codex_runtime_required=False,
            release_ready=True,
        ),
        publish_target="invalid-target",
        site_mode="debug",
        release_hidden_section_keys=["diagnostics", "extra_artifacts"],
        generated_source_dir="C:/example/output/source",
        generated_build_dir="C:/example/output/_build/html",
        generated_publish_dir="C:/example/output/publish/invalid-target",
    )

    try:

        validate_project_model(project_model)
        assert False, "Expected validation failure for invalid publish target."

    except AssertionError as assertion_error:

        assert "Unsupported project model publish_target" in str(assertion_error), "Expected invalid publish target validation error."


# Test Validate Project Model Rejects Codex Runtime Semantic Dependency
def test_validate_project_model_rejects_codex_runtime_semantic_dependency() -> None:

    """ Test Validate Project Model Rejects Codex Runtime Semantic Dependency """

    project_model = TwinCATProjectModel(
        project_name="ExampleProject",
        resolved_input_path="C:/example/ExampleProject",
        project_root="C:/example/ExampleProject",
        root_detection_confidence="strong",
        extraction_mode="native-twincat",
        semantic_generation_contract=SemanticGenerationContract(
            runtime_mode="tool-native",
            analyzer_kind="rule-based-local",
            evidence_policy="deterministic-local-evidence",
            codex_runtime_required=True,
            release_ready=True,
        ),
        publish_target="local",
        site_mode="debug",
        release_hidden_section_keys=["diagnostics", "extra_artifacts"],
        generated_source_dir="C:/example/output/source",
        generated_build_dir="C:/example/output/_build/html",
        generated_publish_dir="C:/example/output/publish/local",
    )

    try:

        validate_project_model(project_model)
        assert False, "Expected validation failure for Codex runtime semantic dependency."

    except AssertionError as assertion_error:

        assert "must not require Codex runtime" in str(assertion_error), "Expected semantic runtime validation error."


# Test Resolve Absolute Path Normalizes Separators
def test_resolve_absolute_path_normalizes_separators() -> None:

    """ Test Resolve Absolute Path Normalizes Separators """

    normalized_path = resolve_absolute_path(PROJECT_ROOT)

    assert normalized_path == PROJECT_ROOT.resolve().as_posix(), "Expected resolved POSIX-style absolute path."
    assert "\\" not in normalized_path, "Expected normalized absolute path separators."


# Test Resolve Relative Path Normalizes Separators
def test_resolve_relative_path_normalizes_separators() -> None:

    """ Test Resolve Relative Path Normalizes Separators """

    candidate_path = PROJECT_ROOT / "example" / "FB_Motor" / "POUs" / "FB_Motor.TcPOU"
    relative_path = resolve_relative_path(PROJECT_ROOT / "example" / "FB_Motor", candidate_path)

    assert relative_path == "POUs/FB_Motor.TcPOU", "Expected POSIX-style project-relative path."
    assert "\\" not in relative_path, "Expected normalized relative path separators."
