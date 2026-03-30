""" Sphinx Builder """

from pathlib import Path
import importlib.util
import shutil
import subprocess
import sys

CONF_PY_TEMPLATE = """project = {project_name!r}
copyright = {copyright_text!r}
extensions = []
templates_path = ['_templates']
exclude_patterns = ['_build', 'Thumbs.db', '.DS_Store']

try:
    import sphinx_rtd_theme  # noqa: F401
except ImportError:
    html_theme = 'alabaster'
else:
    html_theme = 'sphinx_rtd_theme'

html_static_path = ['_static']
"""

PUBLISH_DIRNAME = "publish"
LOCAL_PUBLISH_TARGET = "local"
GITHUB_PAGES_PUBLISH_TARGET = "github-pages"
GENERIC_STATIC_PUBLISH_TARGET = "generic-static"
GITLAB_PAGES_PUBLISH_TARGET = "gitlab-pages"
PUBLISH_COPY_EXCLUDED_NAMES = {".doctrees"}


# Write Sphinx Project
def write_sphinx_project(output_root: Path, project_name: str) -> None:

    """ Write Sphinx Project """

    source_dir = output_root / "source"

    # Create Theme Directories
    (source_dir / "_templates").mkdir(parents=True, exist_ok=True)
    (source_dir / "_static").mkdir(parents=True, exist_ok=True)

    # Write Conf
    conf_path = source_dir / "conf.py"
    conf_path.write_text(
        CONF_PY_TEMPLATE.format(project_name=project_name, copyright_text=project_name),
        encoding="utf-8",
    )


# Write Project Self Documentation
def write_project_self_documentation(project_root: Path, output_root: Path) -> None:

    """ Write Project Self Documentation """

    documentation_source_root = project_root / "doc" / "project_sphinx"
    assert documentation_source_root.exists(), (
        f"Project documentation source directory not found | {documentation_source_root}"
    )

    source_dir = output_root / "source"

    # Reset Generated Source Bundle
    if source_dir.exists():

        shutil.rmtree(source_dir)

    source_dir.mkdir(parents=True, exist_ok=True)

    # Copy Repository-Owned Rst Sources
    for source_file_path in documentation_source_root.rglob("*.rst"):

        relative_path = source_file_path.relative_to(documentation_source_root)
        target_path = source_dir / relative_path
        target_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source_file_path, target_path)

    # Write Shared Sphinx Configuration
    write_sphinx_project(output_root, "TwinCAT ST Documentation Generator")


# Prepare Publish Target
def prepare_publish_target(output_root: Path, publish_target: str) -> Path:

    """ Prepare Publish Target """

    publish_root = output_root / PUBLISH_DIRNAME / publish_target
    publish_bundle_root = resolve_publish_bundle_root(publish_root, publish_target)
    build_dir = output_root / "_build" / "html"
    build_index_path = build_dir / "index.html"

    # Reset Publish Root
    if publish_root.exists():

        shutil.rmtree(publish_root)

    publish_root.mkdir(parents=True, exist_ok=True)

    # Handle Missing Build
    if not build_index_path.exists():

        write_publish_instructions(publish_root, publish_target, html_available=False)
        return publish_root

    # Copy Built Html Bundle
    publish_bundle_root.mkdir(parents=True, exist_ok=True)
    copy_directory_contents(build_dir, publish_bundle_root)

    # Apply Target-Specific Preparation
    if publish_target == LOCAL_PUBLISH_TARGET:

        write_local_open_script(publish_root)

    elif publish_target == GITHUB_PAGES_PUBLISH_TARGET:

        (publish_bundle_root / ".nojekyll").write_text("", encoding="utf-8")

    elif publish_target == GITLAB_PAGES_PUBLISH_TARGET:

        pass

    elif publish_target != GENERIC_STATIC_PUBLISH_TARGET:

        raise AssertionError(f"Unsupported publish target: {publish_target}")

    write_publish_instructions(publish_root, publish_target, html_available=True)
    return publish_root


# Build Sphinx Html
def build_sphinx_html(output_root: Path) -> None:

    """ Build Sphinx Html """

    source_dir = output_root / "source"
    build_dir = output_root / "_build" / "html"

    # Validate Sphinx Availability
    if importlib.util.find_spec("sphinx") is None:

        raise RuntimeError(
            "Sphinx is not available in the current environment. Install the packages from requirements.txt before building the site."
        )

    # Run Sphinx Build
    try:

        subprocess.run(
            [sys.executable, "-m", "sphinx", "-b", "html", str(source_dir), str(build_dir)],
            check=True,
        )

    except subprocess.CalledProcessError as build_error:

        raise RuntimeError("Sphinx HTML build failed") from build_error


# Copy Directory Contents
def copy_directory_contents(source_dir: Path, target_dir: Path) -> None:

    """ Copy Directory Contents """

    for source_path in source_dir.iterdir():

        if source_path.name in PUBLISH_COPY_EXCLUDED_NAMES:

            continue

        target_path = target_dir / source_path.name
        if source_path.is_dir():

            shutil.copytree(source_path, target_path)

        else:

            shutil.copy2(source_path, target_path)


# Resolve Publish Bundle Root
def resolve_publish_bundle_root(publish_root: Path, publish_target: str) -> Path:

    """ Resolve Publish Bundle Root """

    if publish_target == GITLAB_PAGES_PUBLISH_TARGET:

        return publish_root / "public"

    return publish_root


# Write Local Open Script
def write_local_open_script(publish_root: Path) -> None:

    """ Write Local Open Script """

    script_path = publish_root / "open_local_site.ps1"
    script_lines = [
        "$site_root = Split-Path -Parent $MyInvocation.MyCommand.Path",
        "$index_path = Join-Path $site_root 'index.html'",
        "if (-not (Test-Path $index_path)) {",
        "    throw \"Local site entry point not found: $index_path\"",
        "}",
        "Start-Process $index_path",
    ]
    script_path.write_text("\n".join(script_lines) + "\n", encoding="utf-8")


# Write Publish Instructions
def write_publish_instructions(publish_root: Path, publish_target: str, html_available: bool) -> None:

    """ Write Publish Instructions """

    instruction_path = publish_root / "publish_target.txt"

    if html_available:

        publish_bundle_root = resolve_publish_bundle_root(publish_root, publish_target)
        instruction_lines = [
            f"Publish Target: {publish_target}",
            "HTML Bundle: available",
            f"Publish Root: {publish_root}",
            f"Bundle Root: {publish_bundle_root}",
        ]

        if publish_target == LOCAL_PUBLISH_TARGET:

            instruction_lines.append("Local Usage: run open_local_site.ps1 or open index.html directly.")

        elif publish_target == GITHUB_PAGES_PUBLISH_TARGET:

            instruction_lines.append("GitHub Pages Note: .nojekyll was added for Pages-compatible static hosting.")

        elif publish_target == GITLAB_PAGES_PUBLISH_TARGET:

            instruction_lines.append("GitLab Pages Usage: publish the nested public/ directory as the GitLab Pages artifact root.")

        elif publish_target == GENERIC_STATIC_PUBLISH_TARGET:

            instruction_lines.append("Generic Static Usage: publish this directory as a static site root.")

    else:

        instruction_lines = [
            f"Publish Target: {publish_target}",
            "HTML Bundle: unavailable",
            "Reason: no Sphinx HTML build output was found under _build/html.",
            "Next Step: rerun generation without --skip-sphinx-build to prepare a publish-ready bundle.",
        ]

    instruction_path.write_text("\n".join(instruction_lines) + "\n", encoding="utf-8")
