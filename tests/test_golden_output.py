""" Golden Output Tests """

from pathlib import Path
import sys
import tempfile


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SOURCE_ROOT = PROJECT_ROOT / "src"
GOLDEN_ROOT = PROJECT_ROOT / "tests" / "golden"

if str(SOURCE_ROOT) not in sys.path:

    sys.path.insert(0, str(SOURCE_ROOT))

from twincat_docs_generator.rst_renderer import render_project
from twincat_docs_generator.model import resolve_absolute_path
from twincat_docs_generator.twincat_project import build_project_model, detect_project_root


# Test Fb Motor Project Overview Golden Output
def test_fb_motor_project_overview_golden_output() -> None:

    """ Test Fb Motor Project Overview Golden Output """

    project_path = PROJECT_ROOT / "example" / "FB_Motor"
    detected_project_root = detect_project_root(project_path)

    with tempfile.TemporaryDirectory() as temporary_directory:

        output_root = Path(temporary_directory) / "fb_motor_docs"
        project_model = build_project_model(detected_project_root, output_root, "local")
        render_project(project_model, output_root)

        generated_text = (output_root / "source" / "project_overview.rst").read_text(encoding="utf-8")
        normalized_text = normalize_generated_overview(
            generated_text=generated_text,
            project_root=detected_project_root,
            publish_root=output_root / "publish" / "local",
        )
        expected_text = (GOLDEN_ROOT / "fb_motor_project_overview.rst").read_text(encoding="utf-8")

        assert normalized_text.rstrip() == expected_text.rstrip(), (
            "Generated project overview no longer matches the golden reference."
        )


# Normalize Generated Overview
def normalize_generated_overview(generated_text: str, project_root: Path, publish_root: Path) -> str:

    """ Normalize Generated Overview """

    normalized_text = generated_text.replace(resolve_absolute_path(project_root), "<PROJECT_ROOT>")
    normalized_text = normalized_text.replace(resolve_absolute_path(publish_root), "<PUBLISH_DIR>")
    return normalized_text
