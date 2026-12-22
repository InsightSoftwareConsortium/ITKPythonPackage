==============================
Build ITK Python Packages
==============================

This section describes how to build ITK's core Python wheels
(``itk-core``, ``itk-numerics``, ``itk-io``, ``itk-filtering``,
``itk-filtering-extra``, ``itk-registration``, ``itk-segmentation``, and ``itk-meta``). In most cases, the pre-built ITK binary wheels can be used.

You may only need to build ITK from source if you need a custom patch, a specific unreleased
commit, or are developing ITK core itself.

.. include:: Prerequisites.rst

Automated platform scripts
==========================

Steps required to build wheels on Linux, macOS and Windows have been
automated. The following sections outline how to use the associated scripts.


Overview
========

The build is driven by ``scripts/build_wheels.py``, which orchestrates up to
seven sequential steps:

1. Build SuperBuild support components (oneTBB and other ITK dependencies)
2. Build ITK C++ with Python wrapping
3. Build Python wheels for each ITK subpackage
4. Fix up wheels if platform requires (``auditwheel`` / ``delocate`` / ``delvewheel``)
5. Import test
6. *(optional)* Build a remote module against the ITK build
7. *(optional)* Create a reusable ITK build tarball cache

Step state is persisted to ``<build-dir-root>/dist/build_log_<platform-env>.json``, or
``build_log_<platform-env>_<module>.json`` for a remote module, so that a
build interrupted part-way through can be resumed by re-running the same command.
The log also records the build's inputs: the ITK commit and its uncommitted
changes, the package version, a fingerprint of the build scripts, CMake
settings, and ``pixi.lock``, and for a
remote module its git commit and uncommitted changes. When any of them differs
from the recorded run, every step runs again. ``CFLAGS`` and ``CXXFLAGS``
(and ``LDFLAGS`` on Linux and macOS) reach CMake as ``CMAKE_*_FLAGS``
definitions, so they are among those settings, and changing them reconfigures
the existing build tree.

Wheels already in ``dist/`` when the wheel step starts are moved to
``dist/earlier-wheels/<YYYYmmdd_HHMMSS>/``, so ``dist/`` holds only this run's
wheels.


Setup
=====

Clone the repository::

   git clone https://github.com/InsightSoftwareConsortium/ITKPythonPackage.git
   cd ITKPythonPackage


Platform Environments
=====================

Each Pixi environment targets a specific OS and Python version. Pass the
environment name to ``--platform-env``:

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - ``--platform-env``
     - Notes
   * - ``linux-py311``
     - Native Linux (GCC, glibc of host)
   * - ``manylinux228-py311``
     - Portable Linux ≥ glibc 2.28 (x86_64 or aarch64). Only valid inside
       the manylinux container; start the build with
       ``scripts/dockcross-manylinux-build-wheels.sh``
   * - ``macosx-py311``
     - macOS (arm64)
   * - ``windows-py311``
     - Windows x86_64 (MSVC 2022)

If ``--platform-env`` is omitted, the platform is auto-detected from the
host OS and defaults to Python 3.11.


Building Wheels
===============

manylinux
---------

On any linux distribution with docker and bash installed, running the script dockcross-manylinux-build-wheels.sh will create 64-bit wheels for Python 3.11+ in the dist directory.

.. code-block:: bash

   ./scripts/dockcross-manylinux-build-wheels.sh  # py311 optionally specify python version

Or you can build using a specific platform environment using:

Linux
-----

.. code-block:: bash

   pixi run python3 scripts/build_wheels.py \
     --platform-env linux-py311 \
     --itk-git-tag v6.0rc01 \
     --no-build-itk-tarball-cache

macOS
-----

.. code-block:: bash

   pixi run python3 scripts/build_wheels.py \
     --platform-env macosx-py311 \
     --itk-git-tag v6.0rc01 \
     --no-build-itk-tarball-cache

Windows
-------

Similarly, on windows

.. code-block:: powershell

   pixi run python3 scripts/build_wheels.py `
     --platform-env windows-py311 `
     --itk-git-tag v6.0rc01 `
     --no-build-itk-tarball-cache


Finished wheels are placed in ``<build-dir-root>/dist/``.

.. note::
   Building ITK from source takes 1–2 hours on typical hardware. Pass
   ``--build-itk-tarball-cache`` to save the result as a reusable tarball
   and avoid rebuilding on subsequent runs.


Key Options
===========

.. list-table::
   :header-rows: 1
   :widths: 35 15 50

   * - Option
     - Default
     - Description
   * - ``--platform-env``
     - auto-detected
     - Target platform and Python version (see table above)
   * - ``--itk-git-tag``
     - ``main``
     - ITK version, branch, or commit to build
   * - ``--itk-package-version``
     - auto (git describe)
     - PEP 440 version string embedded in the wheels
   * - ``--build-dir-root``
     - ``../ITKPythonPackage-build``
     - Root directory for all build artifacts
   * - ``--manylinux-version``
     - ``$MANYLINUX_VERSION``, else empty
     - Manylinux compatibility standard; only ``_2_28`` is built. Empty
       builds native Linux, and a ``manylinux228-*`` platform env implies
       ``_2_28``
   * - ``--itk-source-dir``
     - cloned automatically
     - Path to a local ITK checkout (skips git clone)
   * - ``--module-source-dir``
     - *(none)*
     - Path to an ITK external module to build against the ITK build
   * - ``--itk-module-deps``
     - *(none)*
     - Colon-delimited prerequisite modules (``org/repo@tag:org/repo@tag``)
   * - ``--build-itk-tarball-cache``
     - off
     - Package the ITK build as a reusable ``.tar.zst`` / ``.zip``
   * - ``--no-build-itk-tarball-cache``
     - *(default)*
     - Skip tarball generation
   * - ``--skip-itk-build`` / ``--no-skip-itk-build``
     - off
     - Skip step 2 (ITK C++ build) when a build already exists
   * - ``--skip-itk-wheel-build`` / ``--no-skip-itk-wheel-build``
     - off
     - Skip step 3 (wheel build) when wheels already exist
   * - ``--cleanup``
     - off
     - Remove intermediate build files after completion
   * - ``--use-compiler-cache`` / ``--no-use-compiler-cache``
     - off
     - Compile through sccache on Windows or ccache elsewhere; ``--use-ccache``
       is an alias
   * - ``--dead-strip`` / ``--no-dead-strip``
     - on
     - Linux and macOS: discard unreferenced code and export only
       ``PyInit_*`` from the Python modules
   * - ``--macosx-deployment-target``
     - ``14.0``
     - Minimum macOS version for compiled binaries and the wheel tag

Any remaining positional arguments are forwarded to CMake as ``-D`` definitions,
for example::

   pixi run python3 scripts/build_wheels.py \
     --platform-env macosx-py311 \
     --itk-git-tag v6.0rc01 \
     -DBUILD_SHARED_LIBS:BOOL=OFF


Environment Variable Equivalents
---------------------------------

All ``--`` options can alternatively be set as environment variables, which is
useful in CI pipelines:

.. list-table::
   :header-rows: 1
   :widths: 35 65

   * - Environment Variable
     - Equivalent Option
   * - ``ITK_GIT_TAG``
     - ``--itk-git-tag``
   * - ``ITK_PACKAGE_VERSION``
     - ``--itk-package-version``
   * - ``ITK_SOURCE_DIR``
     - ``--itk-source-dir``
   * - ``MANYLINUX_VERSION``
     - ``--manylinux-version``
   * - ``TARGET_ARCH``
     - target architecture (``x64`` or ``aarch64``)
   * - ``IMAGE_TAG``
     - Docker image tag for manylinux builds
   * - ``CONTAINER_DNS``
     - DNS servers (space- or comma-separated) passed as ``--dns`` to the
       manylinux build container, for hosts whose containers cannot resolve
       names; unset leaves the runtime default. In the module build it
       replaces ``--network=host``, which Docker cannot combine with ``--dns``
   * - ``USE_COMPILER_CACHE`` (or ``USE_CCACHE``)
     - ``--use-compiler-cache``; ``USE_COMPILER_CACHE`` wins when both are set
   * - ``CCACHE_MAXSIZE`` (``SCCACHE_CACHE_SIZE`` on Windows)
     - compiler cache size limit; default ``30G``, or ccache's configured limit if larger
   * - ``ITK_CONTAINER_CCACHE_DIR``
     - host directory mounted as the manylinux container's ccache; default
       ``~/.cache/itk-ccache-manylinux<version>-<arch>``
   * - ``ITK_BUILD_JOBS``
     - total ninja jobs; default bounded by CPU count and physical memory
   * - ``ITK_BUILD_LOAD_LIMIT``
     - ninja ``-l`` load limit; default the hardware thread count
   * - ``ITK_BUILD_LINK_JOBS``
     - concurrent link steps (a Ninja job pool); default the job count
       divided by 4, bounded by 8 GB of RAM per link. On manylinux each
       link's LTO is capped at ``-flto=<jobs / links>``. ``0`` disables both
   * - ``SOURCE_DATE_EPOCH``
     - timestamp written into the wheels' zip entries; default the ITK
       commit's committer time, so rebuilds of a commit are byte-comparable.
       On Windows ``/Brepro`` is also added to ``_LINK_`` so the linker
       writes no timestamps
   * - ``CMAKE_OPTIONS``
     - extra CMake ``-D`` definitions
   * - ``MACOSX_DEPLOYMENT_TARGET``
     - ``--macosx-deployment-target``


Building from a Local ITK Source
=================================

If you have a local ITK checkout with custom patches or an unreleased fix, pass
``--itk-source-dir`` to use it instead of cloning from GitHub:

.. code-block:: bash

   pixi run python3 scripts/build_wheels.py \
     --platform-env macosx-py311 \
     --itk-source-dir /path/to/your/ITK \
     --itk-git-tag my-bugfix-branch \
     --no-build-itk-tarball-cache

For manylinux, use the shell wrapper which handles Docker volume mounting:

.. code-block:: bash

   ITK_SOURCE_DIR=/path/to/your/ITK \
   bash scripts/dockcross-manylinux-build-wheels.sh cp311


Building ITK Tarball Caches
============================

Tarball caches package the entire ITK build output (headers, libraries, wrapper
artifacts) so that external module builds can skip the costly ITK compilation step.
These are the same caches distributed via `ITKPythonBuilds
<https://github.com/InsightSoftwareConsortium/ITKPythonBuilds>`_ releases.

``release-wheels`` builds a cache, by passing ``--build-itk-tarball-cache``
to ``build_wheels.py``, for every manylinux target it builds, and for a macOS
or Windows target built from the checkout and build root listed below:

.. code-block:: bash

   pixi run release-wheels v6.0rc01

POSIX builds write ``dist/ITKPythonBuilds-<platform>-<arch>.tar.zst`` under the
build root (``scripts/wheel_packaging.py``); Windows writes
``ITKPythonBuilds-windows.zip`` in the build root.

Or via ``build_wheels.py`` directly:

.. code-block:: bash

   pixi run python3 scripts/build_wheels.py \
     --platform-env macosx-py311 \
     --itk-git-tag v6.0rc01 \
     --build-itk-tarball-cache

.. important::
   Build caches embed absolute paths, of both the build root and the
   ITKPythonPackage checkout. They must be extracted to the same paths they
   were built from or CMake will fail to locate required files. The standard
   CI/CD paths are:

   - **manylinux (Docker)**: checkout ``/work/ITKPythonPackage``, build root
     ``/work/ITKPythonPackage-build``
   - **macOS**: checkout ``/Users/svc-dashboard/D/P/ITKPythonPackage``, build
     root ``/Users/svc-dashboard/D/P/ITKPythonPackage-build``
   - **Windows**: checkout ``C:\BDR\IPP``, build root ``C:\BDR``

   ``release-wheels`` makes the macOS and Windows caches only from these
   paths, so clone the repository there and leave out ``--build-root``. From
   any other checkout or build root it stops before building a tag
   (``--no-tarball-cache`` builds the tag without caches), and builds a branch
   or commit without a cache. Run
   ``build_wheels.py`` from the checkout above with ``--build-dir-root`` set to
   the build root above.


Output Artifacts
================

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Artifact
     - Location
   * - Built wheels
     - ``<build-dir-root>/dist/*.whl``
   * - Effective command line
     - ``<build-dir-root>/effective_cmdline_<env>.sh``
   * - manylinux tarball caches
     - ``<build-dir-root>/dist/ITKPythonBuilds-manylinux_2_28-*.tar.zst``
   * - Linux tarball caches
     - ``<build-dir-root>/dist/ITKPythonBuilds-linux-*.tar.zst``
   * - macOS tarball caches
     - ``<build-dir-root>/dist/ITKPythonBuilds-macosx-*.tar.zst``
   * - Windows ZIP cache
     - ``<build-dir-root>/ITKPythonBuilds-windows.zip``

Example wheel names::

   itk-6.0.0-cp311-abi3-manylinux_2_28_x86_64.whl
   itk-6.0.0-cp311-abi3-macosx_14_0_arm64.whl
   itk-6.0.0-cp311-abi3-win_amd64.whl


Testing Built Wheels
====================

Install and smoke-test a wheel directly from the ``dist/`` directory:

.. code-block:: bash

   pip install dist/itk-6.0.0-cp311-abi3-macosx_14_0_arm64.whl
   python -c "import itk; print(itk.__version__)"


Publishing
==========

ITKPythonPackage provides a lightweight ``publish`` Pixi environment with
`twine <https://twine.readthedocs.io/>`_ for uploading wheels to PyPI and the
`GitHub CLI <https://cli.github.com/>`_ for uploading tarball caches to GitHub
Releases. Install it with::

   pixi install -e publish


Publishing Wheels to PyPI
-------------------------

The ``publish-wheels`` task validates wheel metadata with ``twine check`` and
then uploads all ``.whl`` files from a ``dist/`` directory.

**Authentication**: set environment variables or configure ``~/.pypirc``
(see ``.pypirc.example`` in the repository root):

.. code-block:: bash

   export TWINE_USERNAME=__token__
   export TWINE_PASSWORD=pypi-<your-token>

Upload to **TestPyPI** first for validation:

.. code-block:: bash

   pixi run -e publish publish-wheels \
     --dist-directory /path/to/dist \
     --test

With the TestPyPI token in a ``[testpypi]`` section of ``~/.pypirc`` (see
``.pypirc.example``), name that section instead:

.. code-block:: bash

   pixi run -e publish publish-wheels \
     --dist-directory /path/to/dist \
     --repository testpypi

Then upload to **production PyPI**:

.. code-block:: bash

   pixi run -e publish publish-wheels \
     --dist-directory /path/to/dist

Additional options:

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Option
     - Description
   * - ``--test``
     - Upload to TestPyPI (``https://test.pypi.org/legacy/``)
   * - ``--repository``
     - Section of ``~/.pypirc`` to upload to, with its credentials
   * - ``--repository-url``
     - Custom package index URL
   * - ``--skip-existing``
     - Skip already-uploaded wheels instead of failing


Publishing Tarball Caches to GitHub Releases
--------------------------------------------

The ``publish-tarball-cache`` task uploads ``.tar.zst`` (POSIX) and ``.zip``
(Windows) build caches to a GitHub Release on the
`ITKPythonBuilds <https://github.com/InsightSoftwareConsortium/ITKPythonBuilds>`_
repository.

**Authentication**: set the ``GH_TOKEN`` environment variable or run
``gh auth login`` beforehand.

.. code-block:: bash

   pixi run -e publish publish-tarball-cache \
     --itk-package-version v6.0rc01 \
     --build-dir-root /path/to/build \
     --create-release

Additional options:

.. list-table::
   :header-rows: 1
   :widths: 30 70

   * - Option
     - Description
   * - ``--itk-package-version``
     - **(required)** Release tag name (e.g. ``v6.0rc01``)
   * - ``--build-dir-root``
     - Root of the build directory; tarballs are found in its ``dist/``
       (POSIX ``.tar.zst``) or inside it (Windows ``.zip``)
   * - ``--repo``
     - Target GitHub repository (default: ``InsightSoftwareConsortium/ITKPythonBuilds``)
   * - ``--create-release``
     - Create the GitHub Release if it does not already exist

.. note::
   The ``--clobber`` flag is used internally so re-uploading a tarball for the
   same platform replaces the existing asset without manual cleanup.


Troubleshooting
===============

Path Length Issues (Windows)
-----------------------------

If you encounter path length errors:

Windows has a 260-character path limit by default. Use a short build directory
(e.g. ``C:\BDR``) and optionally enable long path support:

.. code-block:: powershell

   New-ItemProperty -Path "HKLM:\SYSTEM\CurrentControlSet\Control\FileSystem" `
     -Name "LongPathsEnabled" -Value 1 -PropertyType DWORD -Force

Antivirus Conflicts (Windows)
------------------------------

The build creates and deletes large numbers of files rapidly, which can trigger
Windows Defender and produce "Access Denied" errors. Add the build directory to
Windows Defender exclusions:

1. Open **Windows Security → Virus & threat protection → Manage settings**
2. Scroll to **Exclusions → Add or remove exclusions**
3. Add the build root (e.g. ``C:\BDR``)

Docker Permissions (Linux)
---------------------------

For aarch64 builds, ``dockcross-manylinux-build-wheels.sh`` runs Docker with
``sudo`` unless ``NO_SUDO`` is set. To use Docker without ``sudo``, add your
user to the ``docker`` group::

   sudo usermod -aG docker $USER
   # Then log out and back in
