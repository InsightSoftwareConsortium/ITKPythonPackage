"""Tarball creation and post-build cleanup for POSIX wheel builds.

These are build-tree operations rather than builder behavior, so they
live outside the builder hierarchy. The two pure helpers at the top
express the path and cleanup rules without invoking ``tar`` or ``zstd``.
"""

import contextlib
import subprocess
from collections.abc import Callable
from pathlib import Path

from wheel_builder_utils import remove_tree


def tarball_paths(
    build_dir_root: Path, platform_name: str, arch_postfix: str
) -> tuple[Path, Path]:
    """Return the (uncompressed, zstd) cache paths.

    The cache lives in ``dist/`` because containers mount the build
    tree there; the directory above it is not always mounted.
    """
    tar_name = f"ITKPythonBuilds-{platform_name}-{arch_postfix}.tar"
    output_dir = build_dir_root / "dist"
    output_dir.mkdir(parents=True, exist_ok=True)
    return output_dir / tar_name, output_dir / f"{tar_name}.zst"


def remove_uncompressed_tar(tar_path: Path) -> None:
    """Drop the multi-gigabyte .tar once zstd has succeeded."""
    tar_path.unlink(missing_ok=True)


#: Subdirectory of ``dist/`` that holds wheels of earlier runs.
EARLIER_WHEELS_DIR = "earlier-wheels"


def move_earlier_wheels(dist_dir: Path, stamp: str) -> Path | None:
    """Move the wheels in *dist_dir* to ``earlier-wheels/<stamp>/`` under it.

    The repair step, the import test, and the release summary read only the
    top level of ``dist/``, so the moved wheels are no longer this run's.
    Returns the directory the wheels moved to, or None when there were none.
    """
    wheels = sorted(Path(dist_dir).glob("*.whl"))
    if not wheels:
        return None
    destination = Path(dist_dir) / EARLIER_WHEELS_DIR / stamp
    destination.mkdir(parents=True, exist_ok=True)
    for wheel in wheels:
        wheel.replace(destination / wheel.name)
    return destination


def post_build_cleanup(
    build_dir_root: Path, arch: str, ipp_source_dir: Path, module_preq: str
) -> None:
    """Remove intermediate build artifacts, leaving ``dist/`` intact.

    Actions:
    - remove oneTBB-prefix (symlink or dir)
    - remove ITKPythonPackage/, tools/, _skbuild/, build/
    - remove top-level *.egg-info
    - remove ITK-* build tree and tarballs
    - if *module_preq* (ITK_MODULE_PREQ) is set, remove cloned module dirs
    """
    base = Path(ipp_source_dir)

    def rm(tree_path: Path) -> None:
        with contextlib.suppress(OSError):
            remove_tree(tree_path)

    # 1) unlink oneTBB-prefix if it's a symlink or file
    tbb_prefix_dir = base / "oneTBB-prefix"
    try:
        if tbb_prefix_dir.is_symlink() or tbb_prefix_dir.is_file():
            tbb_prefix_dir.unlink(missing_ok=True)
        elif tbb_prefix_dir.exists():
            rm(tbb_prefix_dir)
    except OSError:
        pass

    # 2) standard build directories
    for rel in ("ITKPythonPackage", "tools", "_skbuild", "build"):
        # A build root inside the checkout, such as <ipp>/build, holds dist/.
        if not build_dir_root.resolve().is_relative_to((base / rel).resolve()):
            rm(base / rel)

    # 3) egg-info folders at top-level
    for p in base.glob("*.egg-info"):
        rm(p)

    # 4) ITK build trees (build/ITK-*_<arch>) and tarball caches, under the build root.
    for p in (build_dir_root / "build").glob(f"ITK-*_{arch}"):
        rm(p)

    # Tarballs
    for p in (build_dir_root / "dist").glob("ITKPythonBuilds-*.tar*"):
        rm(p)

    # 5) Optional module prerequisites cleanup (ITK_MODULE_PREQ)
    # Format: "InsightSoftwareConsortium/ITKModuleA@v1.0:Kitware/ITKModuleB@sha"
    if module_preq:
        for raw_entry in module_preq.split(":"):
            entry = raw_entry.strip()
            if not entry:
                continue
            try:
                module_name = entry.split("@", 1)[0].split("/", 1)[1]
            except IndexError:
                continue
            rm(base / module_name)


def create_posix_tarball(
    build_dir_root: Path,
    arch: str,
    ipp_source_dir: Path,
    platform_name: str,
    run: Callable[..., int],
) -> None:
    """Create a zstd-compressed tarball of the ITK Python build tree.

    *run* executes each command (``tar``, ``zstd``), as the builder's
    ``echo_check_call`` does. Warns if directory structure doesn't match
    expected layout for GitHub Actions.
    """
    itk_packaging_reference_dir = build_dir_root.parent

    tar_path, zst_path = tarball_paths(build_dir_root, platform_name, arch)

    itk_resources_build_dir: Path = build_dir_root

    issues = []

    try:
        rel_build = itk_resources_build_dir.relative_to(itk_packaging_reference_dir)
        rel_ipp = ipp_source_dir.relative_to(itk_packaging_reference_dir)
    except ValueError:
        rel_build = itk_resources_build_dir
        rel_ipp = ipp_source_dir
        itk_packaging_reference_dir = Path("/")

    if itk_resources_build_dir.parent != ipp_source_dir.parent:
        issues.append("Build and source dirs are not siblings")

    if ipp_source_dir.name != "ITKPythonPackage":
        issues.append(
            f"Source dir is '{ipp_source_dir.name}', expected 'ITKPythonPackage'"
        )

    if issues:
        print("\n" + "=" * 70)
        print("WARNING: Tarball will NOT be compatible with GitHub Actions")
        print("=" * 70)
        for issue in issues:
            print(f"  * {issue}")
        print(
            "\nExpected structure: <parent>/{ITKPythonPackage, ITKPythonPackage-build}"
        )
        print(f"Current: Build={itk_resources_build_dir}")
        print(f"         Source={ipp_source_dir}")
        print("\nTarball will be created for local reuse but may not work in CI/CD.")
        print("=" * 70 + "\n")

    if tar_path.exists():
        print(f"Removing existing tarball {tar_path}")
        tar_path.unlink()
    if zst_path.exists():
        print(f"Removing existing zstd tarball {zst_path}")
        zst_path.unlink()

    # A build writes only under its build root, so module builds need just the
    # checkout's tracked files; build trees and caches left in it would bloat
    # every download.
    try:
        tracked = subprocess.run(
            ["git", "-C", str(ipp_source_dir), "ls-files", "-z"],
            capture_output=True,
            text=True,
            check=True,
        ).stdout
    except (OSError, subprocess.CalledProcessError):
        tracked = None
    file_list = tar_path.with_name(f"{tar_path.name}.files")
    if tracked is not None:
        # A tracked file deleted from the working tree would fail tar.
        names = [n for n in tracked.split("\0") if n]
        names = [n for n in names if (ipp_source_dir / n).exists()]
        file_list.write_text("".join(f"{rel_ipp / n}\0" for n in names))
        ipp_options, ipp_paths = ["--null", "-T", str(file_list)], []
    else:
        print(f"WARNING: {ipp_source_dir} is not a git checkout; archiving all of it.")
        ipp_options, ipp_paths = [], [str(rel_ipp)]

    run(
        [
            "tar",
            "-C",
            str(itk_packaging_reference_dir),
            "-cf",
            str(tar_path),
            "--exclude=*.o",
            "--exclude=*.whl",
            "--exclude=*/dist/*",
            "--exclude=*/wheelbuilds/*",
            "--exclude=*/__pycache__/*",
            "--exclude=install_manifest_*.txt",
            "--exclude=._*",
            # The whole directory: an empty .git still makes git error out.
            "--exclude=*/.git",
            "--exclude=*/.idea/*",
            "--exclude=*/.pixi/*",
            "--exclude=*/castxml_inputs/*",
            "--exclude=*/Wrapping/Modules/*",
            *ipp_options,
            str(rel_build),
            *ipp_paths,
        ],
        check=True,
        # Else macOS tar adds a ._ entry for each file with extended attributes.
        env={"COPYFILE_DISABLE": "1"},
    )
    file_list.unlink(missing_ok=True)
    if not tar_path.exists() or tar_path.stat().st_size == 0:
        msg = f"tar produced no usable archive at {tar_path}"
        raise RuntimeError(msg)

    run(
        [
            "zstd",
            "-f",
            "-10",
            "-T6",
            "--long=31",
            str(tar_path),
            "-o",
            str(zst_path),
        ],
        check=True,
    )
    if not zst_path.exists() or zst_path.stat().st_size == 0:
        msg = f"zstd produced no usable archive at {zst_path}"
        raise RuntimeError(msg)

    remove_uncompressed_tar(tar_path)

    print(f"Tarball created: {zst_path}")
    if issues:
        print("Compatibility warnings above - review before using in CI/CD")
