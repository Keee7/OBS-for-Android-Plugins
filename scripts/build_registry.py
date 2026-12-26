#!/usr/bin/env python3
"""Build public/registry.json + web/src/data/registry.generated.json and copy plugin media."""
from __future__ import annotations

import datetime as dt
import json
import shutil
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
HOSTS_PATH = REPO_ROOT / "hosts/hosts.json"
WISHLIST_PATH = REPO_ROOT / "wishlist.json"
PLUGINS_DIR = REPO_ROOT / "plugins"
WEB_PUBLIC_DIR = REPO_ROOT / "web/public"
WEB_MEDIA_DIR = WEB_PUBLIC_DIR / "plugin-media"
GENERATED_SRC_PATH = REPO_ROOT / "web/src/data/registry.generated.json"


def copy_media(module: str, src_dir: Path) -> None:
    if not src_dir.is_dir():
        return
    dst_dir = WEB_MEDIA_DIR / module
    dst_dir.mkdir(parents=True, exist_ok=True)
    for item in sorted(src_dir.iterdir()):
        if item.is_file():
            shutil.copy2(item, dst_dir / item.name)


def media_url(module: str, src: str) -> str:
    if src.startswith("https://") or src.startswith("/"):
        return src
    return f"plugin-media/{module}/{src}"


def main() -> int:
    hosts_cfg = json.loads(HOSTS_PATH.read_text(encoding="utf-8"))
    wishlist = json.loads(WISHLIST_PATH.read_text(encoding="utf-8"))

    if WEB_MEDIA_DIR.exists():
        shutil.rmtree(WEB_MEDIA_DIR)
    WEB_MEDIA_DIR.mkdir(parents=True, exist_ok=True)

    plugins_out: list[dict] = []
    for plugin_dir in sorted(PLUGINS_DIR.iterdir()):
        if not plugin_dir.is_dir() or plugin_dir.name.startswith("."):
            continue
        pfile = plugin_dir / "plugin.json"
        lfile = plugin_dir / "lock.json"
        if not pfile.is_file() or not lfile.is_file():
            continue
        plugin = json.loads(pfile.read_text(encoding="utf-8"))
        lock = json.loads(lfile.read_text(encoding="utf-8"))
        lock_releases = lock.get("releases", {})
        module = plugin["module"]

        copy_media(module, plugin_dir / "media")

        merged_releases = []
        for rel in plugin.get("releases", []):
            ver = str(rel["version"])
            locked = lock_releases.get(ver, {})
            merged_releases.append({
                "version": ver,
                "released_at": rel["released_at"],
                "changelog": rel.get("changelog"),
                "download_urls": rel["download_urls"],
                "suspended": bool(locked.get("suspended", False)),
                "suspend_reason": locked.get("suspend_reason", ""),
                "tier": locked.get("tier", "pure-c"),
                "abi_version": locked.get("abi_version", 1),
                "ndk_major": locked.get("ndk_major", 30),
                "min_sdk": locked.get("min_sdk", 29),
                "qt_version": locked.get("qt_version", ""),
                "arch": locked.get("arch", "arm64-v8a"),
                "file_size": locked.get("file_size", 0),
                "package_sha256": locked.get("package_sha256", ""),
                "binary_sha256": locked.get("binary_sha256", ""),
                "compatible_hosts": locked.get("compatible_hosts", []),
                "incompatibilities": locked.get("incompatibilities", {}),
                "verified_at": locked.get("verified_at", ""),
                "last_integrity_check_at": locked.get("last_integrity_check_at", ""),
            })

        # Sort releases newest first by released_at
        merged_releases.sort(key=lambda r: r["released_at"], reverse=True)
        latest_date = merged_releases[0]["released_at"] if merged_releases else ""

        icon_rel = media_url(module, plugin["icon"]) if plugin.get("icon") else ""
        media_list = [
            {
                "type": m["type"],
                "src": media_url(module, m["src"]),
                "caption": m["caption"],
            }
            for m in plugin.get("media", [])
        ]

        plugins_out.append({
            "module": module,
            "id": plugin["id"],
            "example": bool(plugin.get("example", False)),
            "featured": bool(plugin.get("featured", False)),
            "name": plugin["name"],
            "aliases": plugin.get("aliases", []),
            "summary": plugin["summary"],
            "description": plugin.get("description", plugin["summary"]),
            "category": plugin["category"],
            "tags": plugin.get("tags", []),
            "provenance": plugin["provenance"],
            "license": plugin["license"],
            "author": plugin["author"],
            "urls": plugin["urls"],
            "icon": icon_rel,
            "media": media_list,
            "desktop_differences": plugin.get("desktop_differences"),
            "usage_guide": plugin.get("usage_guide"),
            "permissions_note": plugin.get("permissions_note"),
            "verification": plugin.get("verification", {"status": "unverified"}),
            "latest_released_at": latest_date,
            "releases": merged_releases,
        })

    registry = {
        "schema_version": 1,
        "generated_at": dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "default_host": hosts_cfg["default_host"],
        "builtin_modules": hosts_cfg.get("builtin_modules", []),
        "hosts": [
            {
                "version": h["version"],
                "label": h["label"],
                "obs_upstream": h.get("obs_upstream", ""),
                "release_date": h.get("release_date", ""),
                "release_url": h.get("release_url", ""),
                "arch": h["arch"],
                "abi_version": h["abi_version"],
                "ndk_major": h["ndk_major"],
                "min_sdk": h["min_sdk"],
                "qt_version": h["qt_version"],
                "qt_series": h["qt_series"],
                "supported": bool(h.get("supported", True)),
            }
            for h in hosts_cfg.get("hosts", [])
        ],
        "plugins": plugins_out,
        "wishlist": wishlist,
    }

    payload = json.dumps(registry, indent=2, ensure_ascii=False) + "\n"
    WEB_PUBLIC_DIR.mkdir(parents=True, exist_ok=True)
    (WEB_PUBLIC_DIR / "registry.json").write_text(payload, encoding="utf-8")
    GENERATED_SRC_PATH.parent.mkdir(parents=True, exist_ok=True)
    GENERATED_SRC_PATH.write_text(payload, encoding="utf-8")

    print(
        f"BUILT: {len(plugins_out)} plugin(s), {len(wishlist.get('items', []))} wishlist item(s) "
        f"-> {WEB_PUBLIC_DIR / 'registry.json'}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
