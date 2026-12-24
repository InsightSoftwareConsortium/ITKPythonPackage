import platform
import subprocess
from pathlib import Path

import pytest
import release_wheels as rw
from release_wheels import Host
from target_platform import OS, Arch

LINUX_X64 = Host(OS.LINUX, Arch.X86_64)
LINUX_ARM64 = Host(OS.LINUX, Arch.AARCH64)
MAC_ARM64 = Host(OS.DARWIN, Arch.AARCH64)
WINDOWS_X64 = Host(OS.WINDOWS, Arch.X86_64)

ItkRepository = tuple[Path, str, str]


@pytest.mark.parametrize(
    ("host", "expected"),
    [
        (WINDOWS_X64, ["windows-x64"]),
        (MAC_ARM64, ["macos-arm64", "manylinux-aarch64"]),
        (LINUX_X64, ["manylinux-x64"]),
        (LINUX_ARM64, ["manylinux-aarch64"]),
    ],
)
def test_each_host_builds_the_targets_it_can(host: Host, expected: list[str]) -> None:
    assert rw.select_targets(None, host) == expected


def test_an_unsupported_host_has_no_default() -> None:
    with pytest.raises(SystemExit, match="built on darwin x64"):
        rw.select_targets(None, Host(OS.DARWIN, Arch.X86_64))


@pytest.mark.parametrize(
    ("system", "machine", "label"),
    [
        ("Linux", "x86_64", "linux x64"),
        ("Windows", "AMD64", "windows x64"),
        ("Darwin", "arm64", "darwin arm64"),
        ("Linux", "aarch64", "linux arm64"),
        ("Linux", "riscv64", "linux riscv64"),
        ("FreeBSD", "amd64", "freebsd x64"),
    ],
)
def test_host_detection_maps_spellings_and_keeps_the_label(
    monkeypatch: pytest.MonkeyPatch, system: str, machine: str, label: str
) -> None:
    monkeypatch.setattr(platform, "system", lambda: system)
    monkeypatch.setattr(platform, "machine", lambda: machine)
    host = Host.detect()
    assert host.label == label
    if label == "linux x64":
        assert host == LINUX_X64
    if label == "linux riscv64":
        assert host.arch is None
        with pytest.raises(SystemExit, match="built on linux riscv64"):
            rw.select_targets(None, host)


@pytest.mark.parametrize(
    ("target", "host"),
    [
        ("macos-arm64", LINUX_ARM64),
        ("macos-arm64", LINUX_X64),
        ("windows-x64", MAC_ARM64),
        ("manylinux-x64", WINDOWS_X64),
        ("linux-riscv", LINUX_X64),
    ],
)
def test_targets_the_host_cannot_build_are_refused(target: str, host: Host) -> None:
    with pytest.raises(SystemExit):
        rw.select_targets([target], host)


def test_an_emulated_linux_architecture_can_be_requested() -> None:
    assert rw.select_targets(["manylinux-aarch64"], LINUX_X64) == ["manylinux-aarch64"]


@pytest.mark.parametrize(
    ("ref", "is_tag", "version", "expected"),
    [
        ("v6.0b03", True, None, "6.0b03"),
        ("v5.4.0", True, None, "5.4.0"),
        ("2385a1b5d9", False, "6.0b3", "6.0b3"),
        ("2385a1b5d9", False, "v6.0b03", "6.0b03"),
        ("main", False, None, "gitauto"),
        ("v6.0b03", True, "6.0b3.post1", "6.0b3.post1"),
    ],
)
def test_package_version(
    ref: str, is_tag: bool, version: str | None, expected: str
) -> None:
    assert rw.package_version(ref, is_tag, version) == expected


@pytest.mark.parametrize(
    ("ref", "is_tag", "version"),
    [
        ("2385a1b5d9", False, "6.0b3+g2385a1b"),
        ("release-candidate", True, None),
        ("main", False, "latest"),
    ],
)
def test_versions_pypi_rejects_are_refused(
    ref: str, is_tag: bool, version: str | None
) -> None:
    with pytest.raises(SystemExit):
        rw.package_version(ref, is_tag, version)


def test_native_build_passes_the_commit_and_version(tmp_path: Path) -> None:
    (step,) = rw.plan(["macos-arm64"], tmp_path / "ITK", "abc123", "6.0b3")
    cmd = step.command
    assert cmd[:4] == ["pixi", "run", "-e", "macosx-py311"]
    assert cmd[cmd.index("--platform-env") + 1] == "macosx-py311"
    assert cmd[cmd.index("--itk-source-dir") + 1] == str(tmp_path / "ITK")
    assert cmd[cmd.index("--itk-git-tag") + 1] == "abc123"
    assert cmd[cmd.index("--itk-package-version") + 1] == "6.0b3"
    assert "--use-compiler-cache" in cmd
    assert step.env == {}


@pytest.mark.parametrize("target", ["macos-arm64", "windows-x64"])
def test_the_cache_is_built_only_where_module_builds_unpack_it(
    target: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    paths = rw.RELEASE_TARGETS[target].module_paths
    assert paths is not None
    checkout, root = paths

    def builds_cache(ipp_dir: Path, build_root: Path) -> bool:
        monkeypatch.setattr(rw, "IPP_DIR", ipp_dir)
        (step,) = rw.plan(
            [target], build_root / "ITK", "abc", "6.0rc1", "pixi", None, build_root
        )
        return "--build-itk-tarball-cache" in step.command

    assert builds_cache(checkout, root)
    assert builds_cache(checkout, root.parent / "x" / ".." / root.name)
    assert not builds_cache(checkout, tmp_path / "B312")
    assert not builds_cache(tmp_path / "ITKPythonPackage", root)


def test_container_build_runs_without_sudo_unless_asked(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("NO_SUDO", raising=False)
    monkeypatch.delenv("MANYLINUX_VERSION", raising=False)
    (step,) = rw.plan(["manylinux-aarch64"], tmp_path / "ITK", "abc123", "gitauto")
    assert step.command[-2].endswith("dockcross-manylinux-build-wheels.sh")
    assert step.env == {
        "ITK_SOURCE_DIR": str(tmp_path / "ITK"),
        "ITK_GIT_TAG": "abc123",
        "ITK_PACKAGE_VERSION": "gitauto",
        "TARGET_ARCH": "aarch64",
        "NO_SUDO": "1",
        "USE_CCACHE": "1",
        "BUILD_WHEELS_EXTRA_FLAGS": "--build-itk-tarball-cache",
    }
    assert step.dist_dir.parent.name == "ITKPythonPackage-manylinux_2_28-aarch64-build"
    monkeypatch.setenv("NO_SUDO", "")
    (step,) = rw.plan(["manylinux-x64"], tmp_path / "ITK", "abc123", "6.0b3")
    assert step.env["NO_SUDO"] == ""
    assert step.env["TARGET_ARCH"] == "x64"
    assert step.dist_dir.parent.name == "ITKPythonPackage-manylinux_2_28-x64-build"


@pytest.fixture
def itk_repository(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> ItkRepository:
    """A repository with a tag, a branch and a commit only reachable by hash."""
    for key, value in {
        "GIT_AUTHOR_NAME": "t",
        "GIT_AUTHOR_EMAIL": "t@example.com",
        "GIT_COMMITTER_NAME": "t",
        "GIT_COMMITTER_EMAIL": "t@example.com",
        "GIT_CONFIG_GLOBAL": str(tmp_path / "gitconfig"),
    }.items():
        monkeypatch.setenv(key, value)
    repo = tmp_path / "upstream"

    def git(*args: str) -> str:
        return subprocess.run(
            ["git", *args], cwd=repo, check=True, capture_output=True, text=True
        ).stdout.strip()

    repo.mkdir()
    git("init", "-q", "-b", "main")
    (repo / "f").write_text("1")
    git("add", "f")
    git("commit", "-q", "-m", "one")
    git("tag", "v1.0b01")
    tagged = git("rev-parse", "HEAD")
    (repo / "f").write_text("2")
    git("commit", "-q", "-am", "two")
    main = git("rev-parse", "HEAD")
    return repo, tagged, main


def test_refs_resolve_to_commits(tmp_path: Path, itk_repository: ItkRepository) -> None:
    repo, tagged, main = itk_repository
    src = tmp_path / "build" / "ITK"
    assert rw.prepare_itk_source(src, str(repo), "v1.0b01") == (tagged, True)
    assert rw.prepare_itk_source(src, str(repo), "main") == (main, False)
    assert rw.prepare_itk_source(src, str(repo), main[:10]) == (main, False)
    with pytest.raises(SystemExit):
        rw.prepare_itk_source(src, str(repo), "no-such-ref")


def test_a_branch_resolves_to_the_fetched_tip(
    tmp_path: Path, itk_repository: ItkRepository
) -> None:
    repo, _, _ = itk_repository
    src = tmp_path / "build" / "ITK"
    rw.prepare_itk_source(src, str(repo), "main")
    (repo / "f").write_text("3")
    subprocess.run(["git", "commit", "-q", "-am", "three"], cwd=repo, check=True)
    newer = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=repo,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
    assert rw.prepare_itk_source(src, str(repo), "main") == (newer, False)


def test_a_source_tree_with_local_changes_is_not_used(
    tmp_path: Path, itk_repository: ItkRepository
) -> None:
    repo, _, _ = itk_repository
    src = tmp_path / "build" / "ITK"
    rw.prepare_itk_source(src, str(repo), "main")
    (src / "f").write_text("edited")
    with pytest.raises(SystemExit, match="uncommitted"):
        rw.prepare_itk_source(src, str(repo), "main")


def test_a_directory_that_is_not_a_repository_is_not_used(
    tmp_path: Path, itk_repository: ItkRepository
) -> None:
    repo, _, _ = itk_repository
    src = tmp_path / "build" / "ITK"
    src.mkdir(parents=True)
    with pytest.raises(SystemExit, match="not a git repository"):
        rw.prepare_itk_source(src, str(repo), "main")


def test_every_build_is_stamped_with_the_itk_commit_time(
    tmp_path: Path, itk_repository: ItkRepository
) -> None:
    repo, tagged, _ = itk_repository
    src = tmp_path / "ITK"
    commit, _ = rw.prepare_itk_source(src, str(repo), "v1.0b01")
    expected = rw._git("log", "-1", "--format=%ct", tagged, cwd=repo).stdout.strip()
    epoch = rw.wheel_epoch(src, commit)
    assert epoch == expected
    steps = rw.plan(
        ["macos-arm64", "manylinux-aarch64"], src, commit, "1.0b1", epoch=epoch
    )
    assert [s.env["SOURCE_DATE_EPOCH"] for s in steps] == [expected, expected]


def test_a_caller_set_epoch_wins(
    tmp_path: Path, itk_repository: ItkRepository, monkeypatch: pytest.MonkeyPatch
) -> None:
    repo, _, _ = itk_repository
    src = tmp_path / "ITK"
    commit, _ = rw.prepare_itk_source(src, str(repo), "main")
    monkeypatch.setenv("SOURCE_DATE_EPOCH", "1234567890")
    assert rw.wheel_epoch(src, commit) == "1234567890"


def test_the_summary_lists_this_runs_wheels_only(tmp_path: Path) -> None:
    dist = tmp_path / "dist"
    earlier = dist / "earlier-wheels" / "20261119_020000"
    earlier.mkdir(parents=True)
    (earlier / "itk_core-6.0b2-cp311-abi3-macosx_11_0_arm64.whl").write_bytes(b"")
    current = dist / "itk_core-6.0b3-cp311-abi3-macosx_11_0_arm64.whl"
    current.write_bytes(b"")
    step = rw.Step("macos-arm64", [], dist_dir=dist)
    assert rw.built_wheels(step) == [current]


@pytest.mark.parametrize(
    ("returncode", "wheels", "reason"),
    [
        (0, [Path("itk_core.whl")], None),
        (2, [Path("itk_core.whl")], "exit 2"),
        (0, [], "no wheels"),
    ],
)
def test_a_target_fails_on_error_or_without_wheels(
    returncode: int, wheels: list[Path], reason: str | None
) -> None:
    assert rw.failure_reason(returncode, wheels) == reason


def test_every_target_is_either_native_or_in_a_container() -> None:
    for name, target in rw.RELEASE_TARGETS.items():
        assert target.name == name
        assert (target.pixi_env is not None) == (target.native_host is not None)
        assert target.in_container == (target.pixi_env is None)


def test_container_targets_spell_the_architecture_for_the_scripts() -> None:
    assert rw.RELEASE_TARGETS["manylinux-x64"].container_arch is Arch.X86_64
    assert rw.RELEASE_TARGETS["manylinux-aarch64"].container_arch is Arch.AARCH64
    assert rw.TARGETS == (
        "windows-x64",
        "macos-arm64",
        "manylinux-x64",
        "manylinux-aarch64",
    )


@pytest.mark.parametrize(
    ("target", "host", "reason"),
    [
        ("macos-arm64", LINUX_X64, "macOS wheels need an Apple Silicon Mac"),
        ("windows-x64", MAC_ARM64, "Windows wheels need a Windows x64 host"),
        ("manylinux-x64", WINDOWS_X64, "manylinux wheels are built with docker"),
        ("manylinux-x64", MAC_ARM64, None),
        ("macos-arm64", MAC_ARM64, None),
    ],
)
def test_unbuildable_reason_reads_the_native_host(
    target: str, host: Host, reason: str | None
) -> None:
    found = rw.unbuildable_reason(target, host)
    if reason is None:
        assert found is None
    else:
        assert found is not None
        assert found.startswith(reason)


def test_build_root_moves_the_native_build_and_its_itk_checkout(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    root = tmp_path / "B312"
    (step,) = rw.plan(["windows-x64"], root / "ITK", "abc123", "6.0b3", build_root=root)
    cmd = step.command
    assert cmd[cmd.index("--build-dir-root") + 1] == str(root)
    assert cmd[cmd.index("--itk-source-dir") + 1] == str(root / "ITK")
    assert step.dist_dir == root / "dist"


def test_without_build_root_the_default_is_kept() -> None:
    assert rw.native_build_root(None) == rw.native_build_root()
    assert rw.native_build_root(Path("C:/B2")) == Path("C:/B2")


def test_dry_run_with_build_root_prints_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(rw.Host, "detect", staticmethod(lambda: WINDOWS_X64))
    root = tmp_path / "B312"
    assert rw.main(["--dry-run", "--build-root", str(root), "abc123"]) == 0
    out = capsys.readouterr().out
    assert f"--build-dir-root {root} " in out
    assert f"--itk-source-dir {root / 'ITK'} " in out
    assert "NOTE: building windows-x64 without its build cache" in out
    assert "--build-itk-tarball-cache" not in out


def test_a_tag_stops_without_a_usable_cache_unless_told_to_build_none(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(rw.Host, "detect", staticmethod(lambda: MAC_ARM64))
    args = ["--dry-run", "--build-root", str(tmp_path / "B312"), "v6.0rc01"]
    with pytest.raises(SystemExit, match="--no-tarball-cache"):
        rw.main(args)
    assert rw.main(["--no-tarball-cache", *args]) == 0
    out = capsys.readouterr().out
    assert "=== manylinux-aarch64" in out
    assert "--build-itk-tarball-cache" not in out
