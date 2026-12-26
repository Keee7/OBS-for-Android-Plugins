#!/usr/bin/env python3
"""Scheduled integrity audit: re-downloads locked .obsplugin URLs and verifies SHA-256 hasn't drifted."""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
PLUGINS_DIR = REPO_ROOT / "plugins"


def fetch_sha256(url: str, timeout: int = 60) -> tuple[str, int]:
    req = urllib.request.Request(
        url,
        headers={"User-Agent": "OBS-for-Android-Plugins-IntegrityAudit/1.0"},
    )
    h = hashlib.sha256()
    total = 0
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        while True:
            chunk = resp.read(65536)
            if not chunk:
                break
            h.update(chunk)
            total += len(chunk)
    return h.hexdigest(), total


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--auto-suspend", action="store_true", help="Mark tampered or broken releases suspended in lock.json")
    parser.add_argument("--report", type=Path, help="Write Markdown audit report to this path")
    args = parser.parse_args()

    now_iso = dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    checked = 0
    findings: list[str] = []

    for plugin_dir in sorted(PLUGINS_DIR.iterdir()):
        if not plugin_dir.is_dir() or plugin_dir.name.startswith("."):
            continue
        pfile = plugin_dir / "plugin.json"
        lfile = plugin_dir / "lock.json"
        if not pfile.is_file() or not lfile.is_file():
            continue
        plugin = json.loads(pfile.read_text(encoding="utf-8"))
        if plugin.get("example"):
            continue
        lock = json.loads(lfile.read_text(encoding="utf-8"))
        lock_dirty = False

        for rel in plugin.get("releases", []):
            ver = str(rel["version"])
            entry = lock.get("releases", {}).get(ver)
            if not entry or entry.get("suspended"):
                continue
            expected_sha = entry.get("package_sha256", "")
            url = rel["download_urls"][0]
            checked += 1
            try:
                actual_sha, actual_size = fetch_sha256(url)
                if actual_sha != expected_sha:
                    msg = (
                        f"**SHA-256 DRIFT** `{plugin['module']}@{ver}`: "
                        f"expected `{expected_sha}`, got `{actual_sha}` ({url})"
                    )
                    findings.append(msg)
                    if args.auto_suspend:
                        entry["suspended"] = True
                        entry["suspend_reason"] = (
                            f"Remote package SHA-256 changed on {now_iso} (expected {expected_sha[:12]}, got {actual_sha[:12]})"
                        )
                        lock_dirty = True
                else:
                    entry["last_integrity_check_at"] = now_iso
                    if actual_size != entry.get("file_size"):
                        entry["file_size"] = actual_size
                    lock_dirty = True
            except (OSError, urllib.error.URLError) as exc:
                msg = f"**DOWNLOAD ERROR** `{plugin['module']}@{ver}`: {exc} ({url})"
                findings.append(msg)
                if args.auto_suspend:
                    entry["suspended"] = True
                    entry["suspend_reason"] = f"Download unreachable during integrity audit on {now_iso}: {exc}"
                    lock_dirty = True

        if lock_dirty and args.auto_suspend:
            lfile.write_text(json.dumps(lock, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    if args.report:
        lines = [
            f"### Scheduled Integrity Audit ({now_iso})",
            "",
            f"- Audited releases: **{checked}**",
            f"- Findings: **{len(findings)}**",
            "",
        ]
        if findings:
            lines.extend(f"- {f}" for f in findings)
        else:
            lines.append("All active plugin packages match their locked SHA-256 digests.")
        args.report.write_text("\n".join(lines) + "\n", encoding="utf-8")

    if findings:
        print(f"ALERT: {len(findings)} integrity issue(s) detected out of {checked} release(s):", file=sys.stderr)
        for f in findings:
            print(f"  - {f}", file=sys.stderr)
        return 2

    print(f"PASS: Integrity audit verified {checked} active release(s) with 0 issues.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
