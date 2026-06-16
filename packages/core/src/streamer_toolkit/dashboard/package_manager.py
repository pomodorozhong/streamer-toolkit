from __future__ import annotations

import importlib.metadata
import re
import shutil
import subprocess
import tomllib
from dataclasses import dataclass
from typing import Literal

from streamer_toolkit.plugins.discovery import DASHBOARD_GROUP, PROCESS_GROUPS
from streamer_toolkit.sdk.config_store import get_config_store
from streamer_toolkit.sdk.project import get_project_root, get_pyproject_path

MODULE_PACKAGE_PREFIX = "streamer-toolkit-"
CORE_PACKAGE = "streamer-toolkit-core"
ENTRY_GROUPS = [*PROCESS_GROUPS.values(), DASHBOARD_GROUP]


@dataclass(frozen=True)
class InstalledPackage:
    name: str
    source: Literal["workspace", "pypi", "git"]
    removable: bool
    module_ids: list[str]
    git_url: str | None = None
    git_ref: str | None = None


class PackageManagerError(RuntimeError):
    pass


def _uv_executable() -> str:
    return shutil.which("uv") or "uv"


def _parse_dependency_name(dep: str) -> str:
    return re.split(r"[<>=!~\[]", dep, maxsplit=1)[0].strip()


def _normalize_name(name: str) -> str:
    return name.lower().replace("-", "_").replace(".", "_")


def _read_pyproject() -> dict:
    path = get_pyproject_path()
    if not path.exists():
        raise PackageManagerError(f"pyproject.toml not found at {path}")
    return tomllib.loads(path.read_text())


def _entry_points(group: str):
    try:
        return importlib.metadata.entry_points(group=group)
    except TypeError:
        return importlib.metadata.entry_points().get(group, [])


def module_ids_for_package(package_name: str) -> list[str]:
    target = _normalize_name(package_name)
    module_ids: set[str] = set()
    for group in ENTRY_GROUPS:
        for entry_point in _entry_points(group):
            dist = entry_point.dist
            if dist is None:
                continue
            if _normalize_name(dist.metadata["Name"]) == target:
                module_ids.add(entry_point.name)
    return sorted(module_ids)


def list_installed_packages() -> list[InstalledPackage]:
    data = _read_pyproject()
    dependencies = data.get("project", {}).get("dependencies", [])
    sources = data.get("tool", {}).get("uv", {}).get("sources", {})

    packages: list[InstalledPackage] = []
    for dep in dependencies:
        name = _parse_dependency_name(dep)
        if not name.startswith(MODULE_PACKAGE_PREFIX) or name == CORE_PACKAGE:
            continue

        source_info = sources.get(name, {})
        git_url = source_info.get("git")
        git_ref = source_info.get("rev") or source_info.get("tag") or source_info.get("branch")

        if source_info.get("workspace"):
            source: Literal["workspace", "pypi", "git"] = "workspace"
            removable = False
        elif git_url:
            source = "git"
            removable = True
        else:
            source = "pypi"
            removable = True
            git_url = None
            git_ref = None

        packages.append(
            InstalledPackage(
                name=name,
                source=source,
                removable=removable,
                module_ids=module_ids_for_package(name),
                git_url=git_url,
                git_ref=git_ref,
            )
        )

    return sorted(packages, key=lambda pkg: pkg.name)


def _run_uv(args: list[str]) -> subprocess.CompletedProcess[str]:
    command = [_uv_executable(), *args]
    result = subprocess.run(
        command,
        cwd=get_project_root(),
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        detail = (result.stderr or result.stdout or "uv command failed").strip()
        raise PackageManagerError(detail)
    return result


def normalize_github_spec(repo: str, ref: str | None = None) -> str:
    repo = repo.strip()
    if repo.startswith("git@"):
        # git@github.com:owner/repo.git → git+ssh://git@github.com/owner/repo.git
        match = re.fullmatch(r"git@github\.com:([\w.-]+)/([\w.-]+?)(?:\.git)?", repo)
        if match:
            spec = f"git+ssh://git@github.com/{match.group(1)}/{match.group(2)}.git"
        else:
            raise PackageManagerError("Unsupported SSH git URL format.")
    elif repo.startswith("git+"):
        spec = repo
    elif repo.startswith("https://github.com/") or repo.startswith("http://github.com/"):
        spec = f"git+{repo.rstrip('/')}"
        if not spec.endswith(".git"):
            spec += ".git"
    elif re.fullmatch(r"[\w.-]+/[\w.-]+", repo):
        spec = f"git+https://github.com/{repo}.git"
    else:
        raise PackageManagerError(
            "Invalid GitHub repo. Use owner/repo, a github.com URL, or git+https://..."
        )

    if ref:
        if "@" in spec.split("://", 1)[-1]:
            raise PackageManagerError("Provide either a ref field or an @ref in the URL, not both.")
        spec = f"{spec}@{ref}"
    return spec


def install_from_github(repo: str, ref: str | None = None) -> InstalledPackage:
    spec = normalize_github_spec(repo, ref)
    before = {pkg.name for pkg in list_installed_packages()}
    _run_uv(["add", spec])
    return _package_added_after_install(before)


def install_from_pypi(package_name: str) -> InstalledPackage:
    name = package_name.strip()
    if not name.startswith(MODULE_PACKAGE_PREFIX):
        name = f"{MODULE_PACKAGE_PREFIX}{name}"
    before = {pkg.name for pkg in list_installed_packages()}
    _run_uv(["add", name])
    return _package_added_after_install(before)


def _package_added_after_install(before: set[str]) -> InstalledPackage:
    from streamer_toolkit.dashboard.runtime import refresh_modules

    refresh_modules()
    after_packages = list_installed_packages()
    added = [pkg for pkg in after_packages if pkg.name not in before]
    if not added:
        raise PackageManagerError("Package install finished but no new module package was detected.")

    package = added[0]
    store = get_config_store()
    for module_id in package.module_ids:
        store.ensure_module(module_id, enabled=False)
    return package


def remove_package(package_name: str) -> list[str]:
    packages = list_installed_packages()
    package = next((pkg for pkg in packages if pkg.name == package_name), None)
    if package is None:
        raise PackageManagerError(f"Package not installed: {package_name}")
    if not package.removable:
        raise PackageManagerError(f"Built-in workspace package cannot be removed: {package_name}")

    module_ids = list(package.module_ids)
    _run_uv(["remove", package_name])

    store = get_config_store()
    for module_id in module_ids:
        store.remove_module(module_id)

    from streamer_toolkit.plugins.discovery import unregister_modules

    unregister_modules(module_ids)
    return module_ids
