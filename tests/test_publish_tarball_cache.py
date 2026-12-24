import importlib.util
import subprocess
import sys
from pathlib import Path
from types import ModuleType

import pytest

SCRIPT = (
    Path(__file__).parent.parent / "Utilities" / "scripts" / "publish_tarball_cache.py"
)


def _load() -> ModuleType:
    spec = importlib.util.spec_from_file_location("publish_tarball_cache", SCRIPT)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


publish_tarball_cache = _load()


def _publish(
    monkeypatch: pytest.MonkeyPatch, build: Path
) -> tuple[int, list[list[str]]]:
    """Run the script on *build* with gh faked; return its code and gh commands."""
    commands: list[list[str]] = []

    def run(cmd: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
        commands.append(cmd)
        return subprocess.CompletedProcess(cmd, 0, "", "")

    monkeypatch.setattr(publish_tarball_cache.subprocess, "run", run)
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "publish_tarball_cache.py",
            "--build-dir-root",
            str(build),
            "--itk-package-version",
            "v6.0rc01",
        ],
    )
    return publish_tarball_cache.main(), commands


def test_the_default_build_directory_is_beside_the_checkout() -> None:
    # It counted one directory too few and landed inside the checkout, where
    # no build writes, so the documented bare invocation found no cache.
    checkout = SCRIPT.resolve().parents[2]
    default = publish_tarball_cache.DEFAULT_BUILD_DIR_ROOT
    assert default == checkout.parent / "ITKPythonPackage-build"
    assert checkout not in default.parents


@pytest.mark.parametrize("built", [True, False])
def test_a_stale_cache_beside_the_build_directory_is_never_uploaded(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path, built: bool
) -> None:
    # The manylinux build directories sit beside the repository, where
    # caches from other builds can be left behind.
    (tmp_path / "ITKPythonBuilds-linux-manylinux_2_28.tar.zst").write_bytes(b"old")
    build = tmp_path / "ITKPythonPackage-manylinux_2_28-x64-build"
    cache = build / "dist" / "ITKPythonBuilds-manylinux_2_28-x64.tar.zst"
    cache.parent.mkdir(parents=True)
    if built:
        cache.write_bytes(b"new")

    code, commands = _publish(monkeypatch, build)

    uploads = [cmd[4] for cmd in commands if cmd[:3] == ["gh", "release", "upload"]]
    assert uploads == ([str(cache)] if built else [])
    assert code == (0 if built else 1)
