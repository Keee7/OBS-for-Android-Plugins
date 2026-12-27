#!/usr/bin/env python3
"""Validate plugin registry metadata, media constraints, and .obsplugin packages against host baselines."""
from __future__ import annotations

import argparse
import datetime as dt
import json
import re
import sys
import tempfile
import urllib.error
import urllib.request
from pathlib import Path

from elf_inspect import (
    MODULE_RE,
    check_elf_against_host,
    inspect_obsplugin_archive,
    parse_host_symbol_manifest,
)

REPO_ROOT = Path(__file__).resolve().parents[1]
HOSTS_DIR = REPO_ROOT / "hosts"
PLUGINS_DIR = REPO_ROOT / "plugins"
WISHLIST_PATH = REPO_ROOT / "wishlist.json"

ALLOWED_CATEGORIES = {"source", "audio", "filter", "transition", "output", "tool", "dock"}
ALLOWED_PROVENANCE = {"source_port", "ci_source_build", "community_binary"}
ALLOWED_VERIFICATION = {"verified_device", "static_passed", "partial", "broken", "unverified"}
ALLOWED_WISHLIST_STATUS = {"ported", "in_progress", "planned", "seeking_maintainer", "unsupported"}
ALLOWED_IMAGE_EXTS = {".webp", ".avif", ".png", ".jpg", ".jpeg", ".svg"}
ALLOWED_VIDEO_EXTS = {".webm", ".mp4"}
MAX_IMAGE_BYTES = 5 * 1024 * 1024  # 5 MB per image
MAX_VIDEO_BYTES = 15 * 1024 * 1024  # 15 MB per video clip
DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
ID_RE = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9._-]{2,127}$")


def require_localized(obj: object, field: str, errors: list[str], allow_empty: bool = False) -> None:
    if not isinstance(obj, dict):
        errors.append(f"{field}: must be an object with 'zh' and 'en'")
        return
    for lang in ("zh", "en"):
        val = obj.get(lang)
        if not isinstance(val, str) or (not allow_empty and not val.strip()):
            errors.append(f"{field}.{lang}: must be a non-empty string")


def load_hosts() -> tuple[dict, list[dict]]:
    hosts_cfg = json.loads((HOSTS_DIR / "hosts.json").read_text(encoding="utf-8"))
    loaded_hosts = []
    for h in hosts_cfg.get("hosts", []):
        contract_path = HOSTS_DIR / h["abi_contract"]
        if not contract_path.is_file():
            raise FileNotFoundError(f"Missing ABI contract for host {h['version']}: {contract_path}")
        contract = json.loads(contract_path.read_text(encoding="utf-8"))
        sym_path = HOSTS_DIR / h["host_symbols"] if h.get("host_symbols") else None
        symbols = parse_host_symbol_manifest(sym_path) if (sym_path and sym_path.is_file()) else None
        loaded_hosts.append({
            "meta": h,
            "contract": contract,
            "symbols": symbols,
        })
    return hosts_cfg, loaded_hosts


def download_file(url: str, dst: Path, timeout: int = 60) -> None:
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "OBS-for-Android-Plugins-Verifier/1.0"},
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        data = resp.read()
    dst.write_bytes(data)


def validate_wishlist(errors: list[str]) -> None:
    if not WISHLIST_PATH.is_file():
        errors.append("Missing wishlist.json")
        return
    data = json.loads(WISHLIST_PATH.read_text(encoding="utf-8"))
    if data.get("schema_version") != 1:
        errors.append("wishlist.json: schema_version must be 1")
    seen: set[str] = set()
    for idx, item in enumerate(data.get("items", [])):
        slug = item.get("slug", "")
        if not slug or slug in seen:
            errors.append(f"wishlist.json[{idx}]: invalid or duplicate slug '{slug}'")
        seen.add(slug)
        require_localized(item.get("name"), f"wishlist[{slug}].name", errors)
        require_localized(item.get("summary"), f"wishlist[{slug}].summary", errors)
        if item.get("category") not in ALLOWED_CATEGORIES:
            errors.append(f"wishlist[{slug}]: invalid category '{item.get('category')}'")
        if item.get("status") not in ALLOWED_WISHLIST_STATUS:
            errors.append(f"wishlist[{slug}]: invalid status '{item.get('status')}'")


def validate_plugin_metadata(
    plugin_dir: Path,
    plugin: dict,
    builtin_modules: set[str],
    errors: list[str],
) -> None:
    folder = plugin_dir.name
    module = plugin.get("module", "")
    if module != folder:
        errors.append(f"{folder}: module '{module}' must match directory name '{folder}'")
    if not MODULE_RE.fullmatch(module):
        errors.append(f"{folder}: invalid module name '{module}'")
    if module in builtin_modules:
        errors.append(f"{folder}: module '{module}' conflicts with OBS for Android built-in module")

    pid = plugin.get("id", "")
    if not ID_RE.fullmatch(pid):
        errors.append(f"{folder}: invalid reverse-DNS id '{pid}'")

    require_localized(plugin.get("name"), f"{folder}.name", errors)
    require_localized(plugin.get("summary"), f"{folder}.summary", errors)
    if "description" in plugin:
        require_localized(plugin.get("description"), f"{folder}.description", errors)
    if "desktop_differences" in plugin:
        require_localized(plugin.get("desktop_differences"), f"{folder}.desktop_differences", errors)
    if "usage_guide" in plugin:
        require_localized(plugin.get("usage_guide"), f"{folder}.usage_guide", errors)

    if plugin.get("category") not in ALLOWED_CATEGORIES:
        errors.append(f"{folder}: invalid category '{plugin.get('category')}'")
    if plugin.get("provenance") not in ALLOWED_PROVENANCE:
        errors.append(f"{folder}: invalid provenance '{plugin.get('provenance')}'")
    if not isinstance(plugin.get("license"), str) or not plugin["license"].strip():
        errors.append(f"{folder}: license is required")

    verification = plugin.get("verification")
    if verification is not None:
        if verification.get("status") not in ALLOWED_VERIFICATION:
            errors.append(f"{folder}: invalid verification.status '{verification.get('status')}'")

    media_dir = plugin_dir / "media"
    if plugin.get("icon"):
        icon_path = media_dir / plugin["icon"]
        if not icon_path.is_file():
            errors.append(f"{folder}: missing icon file media/{plugin['icon']}")
        elif icon_path.suffix.lower() not in ALLOWED_IMAGE_EXTS:
            errors.append(f"{folder}: unsupported icon extension '{icon_path.suffix}'")
        elif icon_path.stat().st_size > MAX_IMAGE_BYTES:
            errors.append(f"{folder}: icon exceeds {MAX_IMAGE_BYTES // 1024} KB limit")

    for idx, item in enumerate(plugin.get("media", [])):
        mtype = item.get("type")
        src = item.get("src", "")
        require_localized(item.get("caption"), f"{folder}.media[{idx}].caption", errors)
        if src.startswith("https://"):
            continue
        mpath = media_dir / src
        if not mpath.is_file():
            errors.append(f"{folder}: missing media file media/{src}")
            continue
        size = mpath.stat().st_size
        ext = mpath.suffix.lower()
        if mtype == "image":
            if ext not in ALLOWED_IMAGE_EXTS:
                errors.append(f"{folder}: unsupported image extension '{ext}' ({src})")
            elif size > MAX_IMAGE_BYTES:
                errors.append(
                    f"{folder}: image '{src}' is {size / (1024 * 1024):.1f} MB (max {MAX_IMAGE_BYTES // (1024 * 1024)} MB)"
                )
        elif mtype == "video":
            if ext not in ALLOWED_VIDEO_EXTS:
                errors.append(f"{folder}: unsupported video extension '{ext}' ({src})")
            elif size > MAX_VIDEO_BYTES:
                errors.append(f"{folder}: video '{src}' exceeds {MAX_VIDEO_BYTES // (1024 * 1024)} MB limit")

    releases = plugin.get("releases")
    if not isinstance(releases, list) or not releases:
        errors.append(f"{folder}: at least one release is required")
        return
    seen_vers: set[str] = set()
    for rel in releases:
        ver = str(rel.get("version", ""))
        if not ver or ver in seen_vers:
            errors.append(f"{folder}: invalid or duplicate release version '{ver}'")
        seen_vers.add(ver)
        if not DATE_RE.fullmatch(str(rel.get("released_at", ""))):
            errors.append(f"{folder}@{ver}: released_at must be YYYY-MM-DD")
        urls = rel.get("download_urls")
        if not isinstance(urls, list) or not urls or not all(isinstance(u, str) and u.startswith("https://") for u in urls):
            errors.append(f"{folder}@{ver}: download_urls must be a non-empty list of https:// URLs")
        exp_sha = rel.get("expected_sha256")
        if exp_sha and not SHA256_RE.fullmatch(exp_sha):
            errors.append(f"{folder}@{ver}: expected_sha256 must be 64-char lowercase hex")


def verify_release_binary(
    plugin: dict,
    rel: dict,
    loaded_hosts: list[dict],
    local_dir: Path | None = None,
) -> dict:
    url = rel["download_urls"][0]
    filename = url.rsplit("/", 1)[-1]
    local_candidate = (local_dir / filename) if local_dir else None
    if local_candidate and local_candidate.is_file():
        info = inspect_obsplugin_archive(local_candidate, plugin["module"], plugin["id"], rel["version"])
    else:
        with tempfile.TemporaryDirectory(prefix="obs-plugin-verify-") as tmp:
            pkg_path = Path(tmp) / f"{plugin['module']}-{rel['version']}.obsplugin"
            download_file(url, pkg_path)
            info = inspect_obsplugin_archive(pkg_path, plugin["module"], plugin["id"], rel["version"])

    if rel.get("expected_sha256") and info["package_sha256"] != rel["expected_sha256"]:
        raise ValueError(
            f"SHA-256 mismatch: expected={rel['expected_sha256']}, actual={info['package_sha256']}"
        )

    elf = info["elf"]
    compat_hosts: list[str] = []
    incompat: dict[str, str] = {}
    for host in loaded_hosts:
        hver = host["meta"]["version"]
        ok, reason = check_elf_against_host(
            elf,
            host["contract"],
            host["symbols"],
            host_qt_override=host["meta"].get("qt_version", ""),
        )
        if ok:
            compat_hosts.append(hver)
        else:
            incompat[hver] = reason

    now_iso = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    return {
        "example": False,
        "suspended": False,
        "tier": elf["tier"],
        "abi_version": elf["abi_version"],
        "ndk_major": elf["ndk_major"],
        "min_sdk": elf["min_sdk"],
        "qt_version": elf["qt_version"],
        "arch": "arm64-v8a",
        "min_align": elf["min_align"],
        "file_size": info["file_size"],
        "package_sha256": info["package_sha256"],
        "binary_sha256": elf["binary_sha256"],
        "compatible_hosts": compat_hosts,
        "incompatibilities": incompat,
        "verified_at": now_iso,
        "last_integrity_check_at": now_iso,
    }


def verify_standalone_package(
    pkg_path: Path,
    loaded_hosts: list[dict],
    builtin_modules: set[str],
    expected_module: str | None = None,
    target_host: str | None = None,
) -> int:
    if not pkg_path.is_file():
        print(f"FAIL: Package file not found: {pkg_path}", file=sys.stderr)
        return 1

    hosts_to_check = loaded_hosts
    if target_host:
        hosts_to_check = [h for h in loaded_hosts if h["meta"]["version"] == target_host]
        if not hosts_to_check:
            known = ", ".join(h["meta"]["version"] for h in loaded_hosts)
            print(f"FAIL: Unknown host version '{target_host}' (available: {known})", file=sys.stderr)
            return 1

    try:
        info = inspect_obsplugin_archive(pkg_path, expected_module=expected_module)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"FAIL: {pkg_path}: {exc}", file=sys.stderr)
        return 1

    module = info["module"]
    if module in builtin_modules:
        print(
            f"FAIL: {pkg_path}: module '{module}' conflicts with OBS for Android built-in module",
            file=sys.stderr,
        )
        return 1

    elf = info["elf"]
    compat_hosts: list[str] = []
    incompat: dict[str, str] = {}
    for host in hosts_to_check:
        hver = host["meta"]["version"]
        ok, reason = check_elf_against_host(
            elf,
            host["contract"],
            host["symbols"],
            host_qt_override=host["meta"].get("qt_version", ""),
        )
        if ok:
            compat_hosts.append(hver)
        else:
            incompat[hver] = reason

    print(f"Package:        {pkg_path}")
    print(f"Module:         {module} (id={info['id'] or '<missing>'}, version={info['version'] or '<missing>'})")
    print(
        f"ELF / ABI:      arm64-v8a / {elf['tier']} / abi=v{elf['abi_version']} / "
        f"NDK r{elf['ndk_major']} / minSdk={elf['min_sdk']} / p_align={elf['min_align']}"
        + (f" / Qt {elf['qt_version']}" if elf["qt_version"] else "")
    )
    print(f"DT_NEEDED:      {', '.join(elf['dt_needed'])}")
    print(f"Package SHA256: {info['package_sha256']} ({info['file_size']} bytes)")
    print(f"Binary  SHA256: {elf['binary_sha256']}")
    print(f"Compatible:     {', '.join(compat_hosts) or 'none'}")
    for hver, reason in incompat.items():
        print(f"Incompatible[{hver}]: {reason}", file=sys.stderr)

    if not compat_hosts or (target_host and target_host not in compat_hosts):
        print(f"FAIL: {pkg_path} is incompatible with target host baseline(s).", file=sys.stderr)
        return 1

    print(f"PASS: Verified standalone package {pkg_path} against {len(hosts_to_check)} host baseline(s).")
    return 0


def compare_lock_entry(existing: dict, verified: dict) -> list[str]:
    mismatches: list[str] = []
    for key in ("tier", "abi_version", "ndk_major", "min_sdk", "qt_version", "package_sha256", "binary_sha256", "compatible_hosts"):
        if existing.get(key) != verified.get(key):
            mismatches.append(f"{key}: lock={existing.get(key)!r}, verified={verified.get(key)!r}")
    return mismatches


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--package",
        type=Path,
        help="Verify a single standalone local .obsplugin archive directly against host baselines (never uses lock.json cache)",
    )
    parser.add_argument("--module", help="Optional expected module name when using --package")
    parser.add_argument("--host", help="Optional specific host version from hosts/hosts.json when using --package")
    parser.add_argument("--check-downloads", action="store_true", help="Download and statically verify new/unverified .obsplugin binaries")
    parser.add_argument("--local-dir", type=Path, help="Optional directory containing local .obsplugin files matched by URL basename (always verified unconditionally)")
    parser.add_argument("--force-reverify", action="store_true", help="Re-download and re-verify even releases already present in lock.json")
    parser.add_argument("--update-lock", action="store_true", help="Write verified metadata into plugins/<module>/lock.json")
    parser.add_argument("--summary-md", type=Path, help="Optional path to write a Markdown verification summary")
    args = parser.parse_args()

    hosts_cfg, loaded_hosts = load_hosts()
    builtin_modules = set(hosts_cfg.get("builtin_modules", []))

    if args.package is not None:
        return verify_standalone_package(
            args.package,
            loaded_hosts,
            builtin_modules,
            expected_module=args.module,
            target_host=args.host,
        )

    errors: list[str] = []
    summary_rows: list[str] = []
    local_matches = 0

    validate_wishlist(errors)

    seen_ids: dict[str, str] = {}
    for plugin_dir in sorted(PLUGINS_DIR.iterdir()):
        if not plugin_dir.is_dir() or plugin_dir.name.startswith("."):
            continue
        pfile = plugin_dir / "plugin.json"
        if not pfile.is_file():
            errors.append(f"{plugin_dir.name}: missing plugin.json")
            continue
        plugin = json.loads(pfile.read_text(encoding="utf-8"))
        validate_plugin_metadata(plugin_dir, plugin, builtin_modules, errors)

        pid = plugin.get("id", "")
        if pid:
            if pid in seen_ids:
                errors.append(f"{plugin_dir.name}: duplicate plugin id '{pid}' (also in {seen_ids[pid]})")
            seen_ids[pid] = plugin_dir.name

        lock_path = plugin_dir / "lock.json"
        lock_data = (
            json.loads(lock_path.read_text(encoding="utf-8"))
            if lock_path.is_file()
            else {"schema_version": 1, "module": plugin.get("module", plugin_dir.name), "releases": {}}
        )
        lock_releases = lock_data.setdefault("releases", {})
        lock_changed = False

        for rel in plugin.get("releases", []):
            ver = str(rel.get("version", ""))
            existing = lock_releases.get(ver)
            if plugin.get("example"):
                if not existing:
                    errors.append(f"{plugin_dir.name}@{ver}: example plugin must provide lock.json entry")
                else:
                    summary_rows.append(
                        f"| `{plugin['module']}` | `{ver}` | `demo` | `{', '.join(existing.get('compatible_hosts', []))}` | Demo entry |"
                    )
                continue

            urls = rel.get("download_urls") or []
            filename = urls[0].rsplit("/", 1)[-1] if urls else ""
            local_candidate = (args.local_dir / filename) if (args.local_dir and filename) else None
            has_local_override = bool(local_candidate and local_candidate.is_file())
            if has_local_override:
                local_matches += 1

            needs_download = has_local_override or (
                args.check_downloads and (args.force_reverify or existing is None)
            )
            if needs_download:
                try:
                    entry = verify_release_binary(plugin, rel, loaded_hosts, local_dir=args.local_dir)
                    if not entry["compatible_hosts"]:
                        errors.append(
                            f"{plugin_dir.name}@{ver}: incompatible with all configured hosts ({entry['incompatibilities']})"
                        )
                    if existing is not None and not args.update_lock and not has_local_override:
                        lock_diffs = compare_lock_entry(existing, entry)
                        if lock_diffs:
                            errors.append(
                                f"{plugin_dir.name}@{ver}: lock.json out of sync with verified binary "
                                f"({'; '.join(lock_diffs)}; run verify_plugin.py --check-downloads --force-reverify --update-lock)"
                            )
                    lock_releases[ver] = entry
                    lock_changed = True
                    source_tag = " (local)" if has_local_override else ""
                    summary_rows.append(
                        f"| `{plugin['module']}` | `{ver}` | `{entry['tier']}` | "
                        f"`{', '.join(entry['compatible_hosts']) or 'none'}` | "
                        f"`{entry['package_sha256'][:12]}...` ({entry['file_size'] // 1024} KB){source_tag} |"
                    )
                except (OSError, ValueError, json.JSONDecodeError, urllib.error.URLError) as exc:
                    errors.append(f"{plugin_dir.name}@{ver}: binary verification failed: {exc}")
            elif existing is None:
                errors.append(
                    f"{plugin_dir.name}@{ver}: missing lock.json entry (run verify_plugin.py --check-downloads --update-lock)"
                )
            else:
                if rel.get("expected_sha256") and existing.get("package_sha256") != rel["expected_sha256"]:
                    errors.append(
                        f"{plugin_dir.name}@{ver}: expected_sha256 does not match lock.json package_sha256"
                    )
                summary_rows.append(
                    f"| `{plugin['module']}` | `{ver}` | `{existing.get('tier', '?')}` | "
                    f"`{', '.join(existing.get('compatible_hosts', [])) or 'none'}` | "
                    f"`{str(existing.get('package_sha256', ''))[:12]}...` (cached) |"
                )

        if lock_changed and args.update_lock:
            lock_path.write_text(json.dumps(lock_data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    if args.local_dir is not None and local_matches == 0:
        errors.append(
            f"--local-dir '{args.local_dir}' did not match any release filename in plugins/*/plugin.json "
            "(use --package <file.obsplugin> to verify a standalone local archive)"
        )

    if args.summary_md:
        lines = [
            "### OBS for Android Plugin Verification Report",
            "",
            "| Module | Version | Tier | Compatible Hosts | Package |",
            "| --- | --- | --- | --- | --- |",
            *summary_rows,
            "",
        ]
        if errors:
            lines.append("#### Errors")
            lines.extend(f"- {e}" for e in errors)
        else:
            lines.append("All metadata, media, and ABI checks passed.")
        args.summary_md.write_text("\n".join(lines) + "\n", encoding="utf-8")

    if errors:
        print("FAIL: Plugin registry validation failed:", file=sys.stderr)
        for e in errors:
            print(f"  - {e}", file=sys.stderr)
        return 1

    print(f"PASS: Verified {len(seen_ids)} plugin(s) and wishlist against {len(loaded_hosts)} host baseline(s).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
