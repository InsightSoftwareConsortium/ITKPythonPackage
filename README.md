# ITK Python Package

This project configures pyproject.toml files and manages environmental
variables needed to build ITK Python binary wheels on macOS, Linux, and Windows platforms.
Scripts are available for both [ITK infrastructure](https://github.com/insightSoftwareConsortium/ITK) and
ITK external module Python packages.

The Insight Toolkit (ITK) is an open-source, cross-platform system that provides developers
with an extensive suite of software tools for image analysis.
More information is available on the [ITK website](https://itk.org/)
or at the [ITK GitHub homepage](https://github.com/insightSoftwareConsortium/ITK).

## Table of Contents

- [Building Remote Modules with ITKPythonPackage](#building-remote-modules-with-itkpythonpackage)
- [Building ITK Python Wheels](#building-itk-python-wheels)
- [Frequently Asked Questions](#frequently-asked-questions)
- [Additional Information](#additional-information)

## Building Remote Modules with ITKPythonPackage

ITK reusable workflows are available to build and package Python wheels as
part of Continuous Integration (CI) via GitHub Actions runners.
Those workflows can handle the overhead of fetching, configuring, and
running ITKPythonPackage build scripts for most ITK external modules.
See [ITKRemoteModuleBuildTestPackageAction](https://github.com/InsightSoftwareConsortium/ITKRemoteModuleBuildTestPackageAction)
for more information.

> [!NOTE]
> When using`ITKRemoteModuleBuildTestPackageAction` in your remote module, you can specify the `itk-python-package-org` and `itk-python-package-tag` to build with.

For special cases where ITK reusable workflows are not a good fit,
ITKPythonPackage scripts can be directly used to build Python wheels
to target Windows, Linux, and macOS platforms. See
below or the [ITKPythonPackage ReadTheDocs](https://itkpythonpackage.readthedocs.io/en/latest/Build_ITK_Module_Python_packages.html)
documentation for more information on building wheels by hand.

## Building ITK Python Wheels

### Do You Actually Need to Build ITK?

Most users do not need to build ITK from source.

Pre-built ITK binaries are available as downloadable tarballs and the provided download-and-build shell scripts will fetch them automatically.

You may only need to build ITK yourself if you:

- Have a local ITK with custom patches or bug fixes not yet in a release
- Need to build against a specific unreleased commit
- Are developing ITK core itself

If none of the above apply to you, you may download an existing build of ITK from ITK's repository for [ITK Python Builds](https://github.com/InsightSoftwareConsortium/ITKPythonBuilds/releases). **Or**, use the download-and-build script seen in the [Building Remote Module Wheels](#building-remote-module-wheels) section below.

For more control over your builds, skip to [The Build Process](#the-build-process)

---

### Prerequisites

- [Pixi](https://pixi.sh) package manager
- Git
- Docker (only for manylinux container builds)

Pixi supplies the Python interpreter, CMake, Ninja, and Doxygen used by the
build, so no system Python 3.11 is required. Wheels target Python 3.11+.

**Install Pixi:**

```bash
# Linux or Mac
curl -fsSL https://pixi.sh/install.sh | bash

# Windows
powershell -ExecutionPolicy Bypass -c "irm -useb https://pixi.sh/install.ps1 | iex"
```

**Clone the repo:**

```bash
git clone https://github.com/InsightSoftwareConsortium/ITKPythonPackage.git
cd ITKPythonPackage
```

---

### Building ITK release wheels

One command builds every release wheel the machine can build:

```bash
pixi run release-wheels v6.0rc01
```

For a branch or commit, also give the package version:

```bash
pixi run release-wheels 2385a1b5d9 6.0rc1
```

| Machine       | Wheels it builds                         |
| ------------- | ---------------------------------------- |
| Windows x64   | Windows x64                              |
| macOS arm64   | macOS arm64, then Linux aarch64 (Docker) |
| Linux x64     | Linux x86_64 (Docker)                    |
| Linux aarch64 | Linux aarch64 (Docker)                   |

Running the same command on a Windows PC, a Linux x64 machine and an Apple
Silicon Mac produces every supported wheel. macOS wheels need a Mac; a Linux
machine cannot build them, not even in Docker. `--targets` builds a subset,
for example `--targets manylinux-aarch64` on a Linux x64 machine (slow,
emulated). `--itk-repository` fetches the ref from a fork, and `--dry-run`
prints the builds without running them.

The script keeps its own ITK clone in `../ITKPythonPackage-build/ITK`
(`C:\BDR\ITK` on Windows) and refuses one with uncommitted changes.
`--build-root <dir>` moves the native build and that clone, for example to
run a second checkout on the same Windows machine (keep the path short). Wheels
and the POSIX ITKPythonBuilds tarball caches land in that build directory's
`dist` (the Windows `.zip` sits in the build directory itself), or in
`../ITKPythonPackage-manylinux_2_28-<arch>-build/dist` for Linux wheels. A
branch or commit without a package version gets a `git describe` version,
which is for testing only.

---

### Building Remote Module Wheels

> [!IMPORTANT]
> **Always pass `-e <platform-env>` to `pixi run`.** A bare `pixi run` uses the
> `default` environment, which does not carry the pinned `cmake`, `ninja`,
> `doxygen`, or `git`; the build would pick up whatever is on your system
> `PATH`. The build aborts immediately and names the environment you want, so
> this is loud rather than silent.
>
> ```bash
> pixi run -e macosx-py311 python3 scripts/build_wheels.py ...   # correct
> pixi run python3 scripts/build_wheels.py ...                   # aborts
> ```
>
> To build deliberately with your own host tools instead of pixi's, set
> `PIXI_ENVIRONMENT_NAME=hostsystem`. Nothing is pinned in that mode, so
> reproducibility becomes yours to manage.

#### The Build Process

The build process calls `build_wheels.py`, which runs up to 8 steps:

1. Build SuperBuild support components
2. Build ITK C++ with Python wrapping
3. Build wheels for ITK C++
4. Fix up wheels if needed
5. Import test
6. _(optional)_ Build a remote module against the ITK build
7. _(optional)_ Build an ITK tarball cache
8. _(optional)_ Post-build cleanup of temporary files

Each completed step is recorded, so a re-run skips what already finished.

> [!NOTE]
> When using the download-and-build scripts, steps 2–3 are skipped because the pre-built cache covers them.

The ITK modules ingested from remote modules (Montage, RLEImage,
TextureFeatures, ...) are excluded from ITK's default build but enabled in the
wheels. The list is `ITK_INGESTED_REMOTE_MODULES` in
`scripts/wheel_profile.py`; pass `-DModule_<name>:BOOL=OFF` to
leave one out.

You can invoke the `build_wheels.py` script directly for more control shown below

Available pixi platform build environments:

| Platform       | Architectures   | Python Versions |
| -------------- | --------------- | --------------- |
| `linux`        | x86_64, aarch64 | py311           |
| `manylinux228` | x86_64, aarch64 | py311           |
| `macosx`       | arm64           | py311           |
| `windows`      | x86_64          | py311           |

```bash
# Building ITK Python Wheels on macOS for ITK v6.0rc01
pixi run -e macosx-py311 python3 scripts/build_wheels.py \
  --platform-env macosx-py311 \
  --itk-git-tag v6.0rc01 \
  --no-build-itk-tarball-cache
```

Key options:

| Option                           | Description                                            | Example                       |
| -------------------------------- | ------------------------------------------------------ | ----------------------------- |
| `--platform-env`                 | Target platform and Python version                     | `macosx-py311`                |
| `--build-dir-root`               | Location for build artifacts                           | `/tmp/ITKPythonPackage-build` |
| `--itk-git-tag`                  | ITK version/branch/commit to use                       | `0ffcaed`, `main`, `v6.0rc01` |
| `--itk-package-version`          | PEP440 version string for wheels                       | `v6.0rc01`                    |
| `--manylinux-version`            | Manylinux standard version                             | `_2_28`                       |
| `--module-source-dir`            | Path to remote module to build                         | `/path/to/module`             |
| `--itk-module-deps`              | Remote module dependencies                             | `Mod1@tag:Mod2@tag`           |
| `--module-dependencies-root-dir` | Root directory for module dependencies                 | `./dependencies`              |
| `--itk-source-dir`               | Path to ITK source (use local development)             | `/path/to/ITK`                |
| `--cleanup`                      | Remove temporary build files when done (default: keep) | (flag)                        |
| `--macosx-deployment-target`     | macOS floor and wheel tag; default `14.0`              | `14.0`                        |
| `--use-compiler-cache`           | sccache on Windows, ccache elsewhere (`--use-ccache`)  | (flag)                        |
| `--no-dead-strip`                | Linux, macOS: keep unreferenced code (default: strip)  | (flag)                        |
| `--lib-paths`                    | Windows only: `;`-delimited dirs for delvewheel        | `C:\deps\bin`                 |
| `--exclude-libs`                 | Windows, Linux: `;`-delimited libraries not to bundle  | `nvcuda.dll`, `libcuda.so.1`  |
| `--no-build-itk-tarball-cache`   | Skip tarball generation (default)                      | (flag)                        |
| `--no-skip-itk-build`            | Don't skip ITK build step (default                     | (flag)                        |
| `--no-skip-itk-wheel-build`      | Don't skip the ITK wheel build step (default)          | (flag)                        |

Run `pixi run -e macosx-py311 python3 scripts/build_wheels.py --help` for the
full option list (substitute your own platform environment).

> [!NOTE]
> Building ITK from source can take 1-2 hours on typical hardware. Once complete, use `--build-itk-tarball-cache` to save the result and avoid rebuilding.

The recommended path is `build_wheels.py`, shown above. The shell entry points
below predate it and are retained only so existing consumers keep working:

<details>
<summary><strong>Legacy shell entry points (backward compatibility)</strong></summary>

> [!WARNING]
> **These scripts are kept for backward compatibility and are not the
> recommended path.** New work should call `build_wheels.py` directly, as shown
> above, or use
> [ITKRemoteModuleBuildTestPackageAction](https://github.com/InsightSoftwareConsortium/ITKRemoteModuleBuildTestPackageAction)
> in CI.
>
> They remain because remote modules fetch them by URL at a pinned tag, so
> removing them would break those consumers until each one is updated. They
> wrap the same `build_wheels.py` driver and add nothing you cannot do with it
> directly. Retirement is tracked in
> [issue #310](https://github.com/InsightSoftwareConsortium/ITKPythonPackage/issues/310).

```bash
cd ITKRemoteModule
```

#### Linux (manylinux)

Use `dockcross-manylinux-download-cache-and-build-module-wheels.sh`. This script:

1. Downloads the pre-built ITK binary tarball for your platform
2. Extracts it to a local build directory
3. Calls `dockcross-manylinux-build-module-wheels.sh` to build the module wheels inside a manylinux Docker container

Run from your ITK external module root:

```bash
bash dockcross-manylinux-download-cache-and-build-module-wheels.sh cp311
```

> [!NOTE]
> Omit the Python version argument (e.g. `cp311`) to build for the default version (cp311).

#### macOS

Use `macpython-download-cache-and-build-module-wheels.sh`. This script:

1. Installs required tools (aria2, zstd, gnu-tar) via Pixi if not present
2. Downloads and extracts the macOS ITK binary tarball
3. Builds your module wheels for each requested Python version

Run from your module root:

```bash
bash macpython-download-cache-and-build-module-wheels.sh 3.11
```

#### Windows

Use `windows-download-cache-and-build-module-wheels.ps1`. This script:

1. Installs required tools (git, aria2) via Pixi if not present
2. Downloads and extracts the Windows ITK binary zip file
3. Builds your module wheels for each requested Python version

Run from your module root:

```powershell
.\windows-download-cache-and-build-module-wheels.ps1 3.11
```

#### Output

Finished wheels are placed in `<your-module>/dist/`.

#### Verify what you built

A build that exits 0 is not proof of a usable wheel. Check the tag and, on
macOS, that the binary agrees with it:

```bash
ls dist/*.whl          # expect one wheel per platform, cp311-abi3
```

| Platform       | Expected wheel tag                  |
| -------------- | ----------------------------------- |
| Linux x86_64   | `cp311-abi3-manylinux_2_28_x86_64`  |
| Linux aarch64  | `cp311-abi3-manylinux_2_28_aarch64` |
| macOS arm64    | `cp311-abi3-macosx_14_0_arm64`      |
| Windows x86_64 | `cp311-abi3-win_amd64`              |

On macOS the binary's minimum version must match the tag. A wheel tagged
below its real minimum installs on older macOS and then fails in dyld at
import, which is far harder to diagnose than a refused install:

```bash
unzip -qq -o dist/<wheel>.whl -d /tmp/whlcheck
otool -l /tmp/whlcheck/itk/*.so | awk '/minos/{print $2; exit}'   # 14.0
```

Then import it in a clean virtual environment, not in the build tree.

</details>

To see how to build wheels for your version of ITK see this section:

<details>
<summary><strong>Building ITK from Source</strong></summary>

If you have a local ITK with custom patches, a bug fix not yet released, or you're developing ITK core itself. Build as follows

Pass `--itk-source-dir` pointing to your local ITK clone. `build_wheels.py` will build ITK from that source instead of re-cloning.

#### manylinux: building ITK from source

manylinux wheels are built inside the manylinux container, which
`dockcross-manylinux-build-wheels.sh` starts before it runs
`build_wheels.py` there:

```bash
ITK_SOURCE_DIR=/path/to/your/ITK \
ITK_GIT_TAG=v6.0rc01 \
ITK_PACKAGE_VERSION=v6.0rc01 \
bash scripts/dockcross-manylinux-build-wheels.sh py311
```

The wheels land in `../ITKPythonPackage-manylinux_2_28-<arch>-build/dist`,
where `<arch>` is `TARGET_ARCH` (`x64` or `aarch64`).

> [!IMPORTANT]
> Do not run `build_wheels.py --platform-env manylinux228-py311` on the host.
> Outside the container it stops with an error, because the result would be
> `linux_x86_64` wheels built against the host glibc, which PyPI rejects. Use
> `--platform-env linux-py311` for wheels meant only for the build machine.

Key environment variables:

| Variable                   | Default                                                           | Description                                                                      |
| -------------------------- | ----------------------------------------------------------------- | -------------------------------------------------------------------------------- |
| `ITK_GIT_TAG`              | `main`                                                            | ITK branch/tag/commit to build                                                   |
| `ITK_SOURCE_DIR`           | `<build-root>/ITKPythonPackage-build/ITK`                         | Path to local ITK source (skips git clone)                                       |
| `ITK_PACKAGE_VERSION`      | derived from git                                                  | PEP 440 version of the wheels                                                    |
| `TARGET_ARCH`              | host architecture                                                 | `x64` or `aarch64`                                                               |
| `MANYLINUX_VERSION`        | `_2_28`                                                           | Manylinux standard to target; only `_2_28` is built                              |
| `IMAGE_TAG`                | `20260203-3dfb3ff` (dockcross) or `2025.08.12-1` (quay manylinux) | Container image tag; the default depends on `CONTAINER_SOURCE`                   |
| `CONTAINER_DNS`            | unset (container runtime default)                                 | DNS servers for the build container, space- or comma-separated; this script only |
| `USE_COMPILER_CACHE`       | `0` (`USE_CCACHE` also accepted)                                  | Compile through ccache in the container                                          |
| `CCACHE_MAXSIZE`           | `30G`                                                             | ccache size limit                                                                |
| `ITK_CONTAINER_CCACHE_DIR` | `~/.cache/itk-ccache-manylinux<version>-<arch>`                   | Host directory mounted as the container's ccache                                 |
| `SOURCE_DATE_EPOCH`        | ITK commit time                                                   | Timestamp of the wheels' zip entries                                             |

#### Linux/macOS/Windows: building ITK from source

Use `build_wheels.py` directly with `--itk-source-dir`:

```bash
# Building on macOS with a specific git tag
pixi run -e macosx-py311 python3 scripts/build_wheels.py \
  --platform-env macosx-py311 \
  --itk-source-dir /path/to/your/ITK \
  --itk-git-tag my-bugfix-branch \
  --no-build-itk-tarball-cache \
  --build-dir-root /tmp/itk-build
```

Add `--build-itk-tarball-cache` if you want to save the result as a reusable tarball.

</details>

To see how to build ITK Python Build Caches, see this section:

<details>
<summary><strong>Building ITK Python Caches</strong></summary>

#### GitHub Compatible Caches

`release-wheels` builds the caches compatible with GitHub Actions CI and the
ITKPythonBuilds repository alongside the wheels: it passes
`--build-itk-tarball-cache` to `build_wheels.py` for every manylinux target,
and for a macOS or Windows target built from the checkout and build root
below.

```bash
pixi run release-wheels v6.0rc01
```

POSIX builds write `dist/ITKPythonBuilds-<platform>-<arch>.tar.zst` under the
build root (`scripts/wheel_packaging.py`); Windows writes
`ITKPythonBuilds-windows.zip` in the build root.

> [!IMPORTANT]
> Build caches embed absolute paths, of both the build root and the
> ITKPythonPackage checkout. If you extract a tarball to different paths than
> it was built with, CMake will fail. The paths CI extracts to are:
>
> | Platform           | ITKPythonPackage checkout                   | Build root                                        |
> | ------------------ | ------------------------------------------- | ------------------------------------------------- |
> | manylinux (Docker) | `/work/ITKPythonPackage`                    | `/work/ITKPythonPackage-build`                    |
> | macOS              | `/Users/svc-dashboard/D/P/ITKPythonPackage` | `/Users/svc-dashboard/D/P/ITKPythonPackage-build` |
> | Windows            | `C:\BDR\IPP`                                | `C:\BDR`                                          |
>
> `release-wheels` makes the macOS and Windows caches only from these paths:
> clone the repository at `/Users/svc-dashboard/D/P/ITKPythonPackage` on macOS
> and at `C:\BDR\IPP` on Windows, and leave out `--build-root`. From any other
> checkout or build root it stops before building a tag (`--no-tarball-cache`
> builds the tag without caches), and builds a branch or commit without a cache,
> printing a `NOTE`. `build_wheels.py` called directly does not check: run it
> from the checkout in the table with `--build-dir-root` set to the build root
> in the table (its default is `C:\BDR` on Windows and
> `<repo>/../ITKPythonPackage-build` elsewhere), or the cache will not be
> usable by the reusable workflow. Check a finished cache with:
>
> ```bash
> tar -xOf <cache>.tar ITKPythonPackage-build/build/ITK-support-bld/CMakeCache.txt \
>   | grep CMAKE_CACHEFILE_DIR
> ```

#### Local Caches

To build caches for local use, you can run the `build_wheels.py` script with the `--build-itk-tarball-cache`

#### Publish Tarball Caches

To publish the tarball caches to a GitHub Release, you can run:

> [!NOTE]
> This requires the `GH_TOKEN` environment variable to be set or `gh auth login` to have been run beforehand.
> Tarballs are expected in `<build-dir-root>/dist/` (POSIX `.tar.zst`) or in
> `<build-dir-root>` itself (Windows `.zip`).

```bash
pixi run -e publish publish-tarball-cache --itk-package-version v6.0rc01 --build-dir-root /path/to/build/root
```

Users can also specify the GitHub repository to publish to using `--repo` (defaults to ITKPythonBuilds) and
`--create-release` to create the release if it does not already exist.

</details>

To see how to publish wheels see this section:

<details>
<summary><strong>Publishing Wheels</strong></summary>
This repository contains a script for publishing wheels to PyPI and TestPyPI.

The script can be run with the pixi environment as such:

> [!NOTE]
> This script assumes you have the `TWINE_USERNAME` and `TWINE_PASSWORD` environment variables set or the
> `.pypirc` file configured on your machine. An example `.pypirc` can be seen in the root of this repository

```bash
pixi run -e publish publish-wheels --dist-directory /path/to/dist/
```

You can also optionally pass in `--test` to publish to TestPyPI for validation before uploading to production,
`--repository <name>` to use a `.pypirc` section and its credentials (e.g. `--repository testpypi`),
`--repository-url` to specify a custom package index, or `--skip-existing` to skip already-uploaded wheels.
These three destinations are mutually exclusive.

</details>

---

## Frequently Asked Questions

### What target platforms and architectures are supported?

ITKPythonPackage currently supports building wheels for the following platforms and architectures:

- Windows 10/11 x86_64 platforms
- macOS arm64 (Apple Silicon)
- Linux glibc 2.28+ (e.g. Ubuntu 20.04+) x86_64
- Linux glibc 2.28+ (e.g. Ubuntu 20.04+) aarch64 (ARMv8)

Python 3.11+ is required; wheels use the Stable ABI (cp311-abi3).

[ITKRemoteModuleBuildTestPackageAction](https://github.com/InsightSoftwareConsortium/ITKRemoteModuleBuildTestPackageAction)
CI workflows support Python 3.11+ on GitHub-hosted runners for:

- Ubuntu x86_64
- Ubuntu aarch64 (ARM)
- macOS arm64 (Apple Silicon)
- Windows x86_64

### What should I do if my target platform/architecture does not appear on the list above?

Please open an issue in the [ITKPythonPackage issue tracker](https://github.com/InsightSoftwareConsortium/ITKPythonPackage/issues)
for discussion, and consider contributing either time or funding to support
development. The ITK open source ecosystem is driven through contributions from its community members.

### What is an ITK external module?

The Insight Toolkit consists of several baseline module groups for image analysis
including filtering, I/O, registration, segmentation, and more. Community members
can extend ITK by developing an ITK "external" module which stands alone in a separate
repository and its independently built and tested. An ITK external module which
meets community standards for documentation and maintenance may be included in the
ITK build process as an ITK "remote" module to make it easier to retrieve and build.

Visit [ITKModuleTemplate](https://github.com/insightSoftwareConsortium/ITKmoduletemplate)
to get started creating a new ITK external module.

### How can I make my ITK C++ filters available in Python?

ITK uses SWIG to wrap C++ filters for use in Python.
See [Chapter 9 in the ITK Software Guide](https://itk.org/ITKSoftwareGuide/html/Book1/ITKSoftwareGuide-Book1ch9.html)
or visit [ITKModuleTemplate](https://github.com/insightSoftwareConsortium/ITKmoduletemplate)
to get started on writing `.wrap` files.

After you've added wrappings for your external module C++ filters
you may build and distribute Python packages automatically with
[ITKRemoteModuleBuildTestPackageAction](https://github.com/InsightSoftwareConsortium/ITKRemoteModuleBuildTestPackageAction)
or manually with ITKPythonPackage scripts.

### What makes building ITK external module wheels different from building ITK wheels?

In order to build an ITK external module you must have first built ITK for the same target platform.
However, building ITK modules and wrapping them for Python can take a very long time!
To avoid having to rebuild ITK before building every individual external module,
artifacts from the ITK build process (headers, source files, wrapper outputs, and more) are
packaged and cached as [ITKPythonBuilds](https://github.com/insightSoftwareConsortium/ITKpythonbuilds)
releases.

In order to build Python wheels for an ITK external module, ITKPythonPackage scripts
first fetch the appropriate ITK Python build artifacts along with other necessary
tools. Then, the module can be built, packaged, and distributed on [PyPI](https://pypi.org/).

### My external module has a complicated build process. Is it supported by ITKPythonPackage?

Start by consulting the [ITKPythonPackage ReadTheDocs](https://itkpythonpackage.readthedocs.io/en/master/Build_ITK_Module_Python_packages.html)
documentation and the [ITKPythonPackage issue tracker](https://github.com/InsightSoftwareConsortium/ITKPythonPackage/issues)
for discussion related to your specific issue.

If you aren't able to find an answer for your specific case, please start a discussion the
[ITK Discourse forum](https://discourse.itk.org/) for help.

## For Contributors and Coding Agents

[AGENTS.md](AGENTS.md) documents the full `build_wheels.py` argument list, the
wheel platform policy, and worked examples including building against an
unmerged ITK pull request with custom compiler flags.

## Additional Information

- Free software: Apache Software license
- Documentation: <http://itkpythonpackage.readthedocs.org>
- Source code: <https://github.com/InsightSoftwareConsortium/ITKPythonPackage>
