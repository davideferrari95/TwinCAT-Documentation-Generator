""" Packaging Metadata Tests """

from pathlib import Path
import sys
import tomllib


PROJECT_ROOT = Path(__file__).resolve().parents[1]
SOURCE_ROOT = PROJECT_ROOT / "src"

if str(SOURCE_ROOT) not in sys.path:

    sys.path.insert(0, str(SOURCE_ROOT))

from twincat_docs_generator import PACKAGE_VERSION


# Test Pyproject Exposes Installable Cli Metadata
def test_pyproject_exposes_installable_cli_metadata() -> None:

    """ Test Pyproject Exposes Installable Cli Metadata """

    pyproject_dictionary = tomllib.loads((PROJECT_ROOT / "pyproject.toml").read_text(encoding="utf-8"))

    assert pyproject_dictionary["build-system"]["build-backend"] == "setuptools.build_meta", (
        "Expected setuptools build backend in pyproject metadata."
    )
    assert pyproject_dictionary["project"]["name"] == "twincat-st-doc-generator", (
        "Expected stable distributable package name."
    )
    assert pyproject_dictionary["project"]["requires-python"] == ">=3.11", (
        "Expected supported Python baseline in package metadata."
    )
    assert pyproject_dictionary["project"]["scripts"]["twincat-docs-generator"] == "twincat_docs_generator.cli:main", (
        "Expected installable CLI console entry point."
    )


# Test Pyproject Version Tracks Package Version
def test_pyproject_version_tracks_package_version() -> None:

    """ Test Pyproject Version Tracks Package Version """

    pyproject_dictionary = tomllib.loads((PROJECT_ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    version_dictionary = pyproject_dictionary["tool"]["setuptools"]["dynamic"]["version"]

    assert version_dictionary["attr"] == "twincat_docs_generator.PACKAGE_VERSION", (
        "Expected package metadata version to resolve from PACKAGE_VERSION."
    )
    assert PACKAGE_VERSION == "0.1.0", "Expected current package version baseline."


# Test Requirements File Installs Editable Dev Package
def test_requirements_file_installs_editable_dev_package() -> None:

    """ Test Requirements File Installs Editable Dev Package """

    requirements_lines = [
        requirement_line.strip()
        for requirement_line in (PROJECT_ROOT / "requirements.txt").read_text(encoding="utf-8").splitlines()
        if requirement_line.strip()
    ]

    assert requirements_lines == ["-e .[dev]"], (
        "Expected requirements.txt to install the editable package with development extras."
    )


# Test First Cli Release Notes Track Package Version
def test_first_cli_release_notes_track_package_version() -> None:

    """ Test First Cli Release Notes Track Package Version """

    release_notes_path = PROJECT_ROOT / "doc" / "releases" / (PACKAGE_VERSION + "_internal_cli_release.md")

    assert release_notes_path.is_file(), "Expected version-aligned first CLI release notes."

    release_notes_text = release_notes_path.read_text(encoding="utf-8")

    assert f"CLI Release {PACKAGE_VERSION}" in release_notes_text, "Expected release notes title to include the package version."
    assert "internal-tooling-first" in release_notes_text, "Expected release notes to preserve the approved release positioning."
    assert "scripts/create_cli_release.ps1" in release_notes_text, "Expected release notes to reference the repository-owned release helper."
