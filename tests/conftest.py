""" Shared Pytest Fixtures """

from collections.abc import Iterator
from pathlib import Path
from uuid import uuid4
import os
import re
import shutil
import tempfile
import time

import pytest


PROJECT_ROOT = Path(__file__).resolve().parents[1]
PYTEST_TEMP_ROOT = PROJECT_ROOT / ".temp" / "pytest"


class RepositoryTemporaryDirectory:

    """ Repository Temporary Directory """

    def __init__(self, root_path: Path, directory_prefix: str) -> None:

        self.root_path = root_path
        self.directory_prefix = directory_prefix
        self.created_path: Path | None = None

    def __enter__(self) -> str:

        """ Enter Temporary Directory """

        self.root_path.mkdir(parents=True, exist_ok=True)
        unique_suffix = uuid4().hex[:12]
        created_path = self.root_path / f"{self.directory_prefix}_{unique_suffix}"
        created_path.mkdir(parents=True, exist_ok=False)
        self.created_path = created_path
        return str(created_path)

    def __exit__(self, exc_type, exc_value, traceback) -> bool:

        """ Exit Temporary Directory """

        if self.created_path is not None:

            remove_tree_with_retries(self.created_path)

        return False

    def cleanup(self) -> None:

        """ Cleanup Temporary Directory """

        if self.created_path is not None:

            remove_tree_with_retries(self.created_path)


def remove_tree_with_retries(target_path: Path) -> None:

    """ Remove Tree With Retries """

    if not target_path.exists():

        return

    last_error: Exception | None = None
    for _attempt_index in range(10):

        try:

            shutil.rmtree(target_path, onexc=handle_windows_removal_error)
            return

        except PermissionError as removal_error:

            last_error = removal_error
            time.sleep(0.1)

    if last_error is not None:

        raise last_error


def handle_windows_removal_error(function, path, excinfo) -> None:

    """ Handle Windows Removal Error """

    error_value = excinfo[1] if isinstance(excinfo, tuple) else excinfo
    if not isinstance(error_value, PermissionError):

        raise error_value

    os.chmod(path, 0o700)
    function(path)


def build_test_temp_directory_prefix(node_id: str) -> str:

    """ Build Test Temp Directory Prefix """

    normalized_node_id = re.sub(r"[^A-Za-z0-9]+", "_", node_id).strip("_").lower()
    if not normalized_node_id:

        return "pytest_temp"

    return normalized_node_id[:80]


@pytest.fixture(scope="session")
def repository_pytest_temp_root() -> Path:

    """ Repository Pytest Temp Root """

    PYTEST_TEMP_ROOT.mkdir(parents=True, exist_ok=True)
    return PYTEST_TEMP_ROOT


@pytest.fixture(autouse=True)
def patch_tempfile_temporary_directory(
    monkeypatch: pytest.MonkeyPatch,
    request: pytest.FixtureRequest,
    repository_pytest_temp_root: Path,
) -> Iterator[None]:

    """ Patch Tempfile Temporary Directory """

    original_temporary_directory = tempfile.TemporaryDirectory
    directory_prefix = build_test_temp_directory_prefix(request.node.nodeid)

    def repository_temporary_directory(*args, **kwargs) -> RepositoryTemporaryDirectory:

        """ Repository Temporary Directory Factory """

        requested_directory = kwargs.get("dir")
        if args:

            # Preserve compatibility with positional `suffix`, `prefix`, `dir`
            positional_directory = args[2] if len(args) >= 3 else None
            requested_directory = positional_directory if positional_directory is not None else requested_directory

        root_path = Path(requested_directory) if requested_directory is not None else repository_pytest_temp_root
        prefix_value = kwargs.get("prefix") or directory_prefix
        normalized_prefix = build_test_temp_directory_prefix(prefix_value)
        return RepositoryTemporaryDirectory(root_path=root_path, directory_prefix=normalized_prefix)

    monkeypatch.setattr(tempfile, "TemporaryDirectory", repository_temporary_directory)

    yield

    monkeypatch.setattr(tempfile, "TemporaryDirectory", original_temporary_directory)
