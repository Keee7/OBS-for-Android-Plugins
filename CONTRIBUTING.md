# Contributing to OBS for Android Plugins

**English** · [简体中文](CONTRIBUTING_CN.md)

Welcome! This repository is the official third-party plugin directory and automated ABI verification registry for [OBS for Android](https://github.com/Keee7/OBS-for-Android).

> **Developing or porting a plugin with AI?**
> Feed [docs/AGENT_PLUGIN_DEVELOPMENT.md](docs/AGENT_PLUGIN_DEVELOPMENT.md) to your AI coding agent (Claude Code, Codex, Cursor, Antigravity, etc.) for a complete, machine-checkable specification covering SDK setup, ABI rules, CMake templates, GLES 3.2 shaders, `.obsplugin` packaging, and verification.

## Pre-Submission Checklist

1. **Build & package with the official SDK**: Compile an `arm64-v8a` `.so` using the **OBS for Android Plugin SDK** (`OBS-Android-plugin-sdk-arm64-v8a.tar.gz` from [OBS for Android Releases](https://github.com/Keee7/OBS-for-Android/releases)) and package it into `.obsplugin` using `tools/pack-obsplugin.py` bundled in the SDK (or `scripts/pack-obsplugin.py` in the main repository).
2. **Valid, non-conflicting module name**: `module` must match `^[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}$` (no dots), match the folder name `plugins/<module>/` and binary path `bin/arm64-v8a/<module>.so`, and must not conflict with `builtin_modules` in [hosts/hosts.json](hosts/hosts.json).
3. **Public HTTPS release hosting**: Publish the `.obsplugin` archive to a public GitHub Release (or another stable HTTPS download URL). The in-app Plugin Manager enforces HTTPS and verifies the locked SHA-256 digest before installation.
4. **Clear license declaration**: Specify an SPDX license identifier (mind GPL-2.0-or-later compatibility with OBS for Android / `libobs`).
5. **Do not replace published assets in place**: A scheduled integrity audit ([verify-integrity.yml](.github/workflows/verify-integrity.yml)) periodically re-downloads active releases, checks their SHA-256 digests against `lock.json`, and opens a security alert issue if a remote file drifts or becomes unreachable. Always publish a new version tag when releasing fixes.

## How to Submit a Plugin (Pull Request)

1. Create `plugins/<module>/plugin.json` following [schemas/plugin.schema.json](schemas/plugin.schema.json) (see [plugins/move-transition/plugin.json](plugins/move-transition/plugin.json) or [plugins/obs-multi-rtmp/plugin.json](plugins/obs-multi-rtmp/plugin.json) as complete examples).
   - Localized fields (`name`, `summary`, `description`, `desktop_differences`, `usage_guide`, `permissions_note`, `changelog`, etc.) require both `zh` and `en`.
   - `id` and `releases[].version` must match `data/manifest.json` inside the `.obsplugin` archive.
2. **Icon and screenshots are optional**:
   - Place local images/videos under `plugins/<module>/media/` (or provide `https://` URLs).
   - Supported images: `.png`, `.jpg`, `.jpeg`, `.webp`, `.avif`, `.svg` (max **5 MB** each).
   - Supported videos: `.webm`, `.mp4` (max **15 MB** each); max 8 media items total.
3. Run the verifier locally to validate metadata, inspect the `.obsplugin` archive/ELF/ABI/symbols against every host baseline in `hosts/`, and generate `plugins/<module>/lock.json`:
   ```bash
   python scripts/verify_plugin.py --check-downloads --update-lock
   ```
   - To verify a single freshly built `.obsplugin` directly (zero `lock.json` caching, no `plugin.json` required):
     ```bash
     python scripts/verify_plugin.py --package path/to/my-plugin.obsplugin
     ```
   - To test local `.obsplugin` files against your `plugin.json` before uploading to GitHub Releases, pass `--local-dir path/to/dist` (matching local files by URL basename are always verified unconditionally, ignoring `lock.json`).
4. *(Optional)* Verify the static directory site builds cleanly:
   ```bash
   python scripts/build_registry.py
   cd web && npm ci && npm run typecheck && npm run build
   ```
5. Open a Pull Request targeting `main`. CI ([verify-pr.yml](.github/workflows/verify-pr.yml)) runs `verify_plugin.py --check-downloads --force-reverify` to re-verify package structure, ELF alignment, ABI contract, host symbol compatibility, and `lock.json` integrity, then posts a verification report on your PR.

> Not comfortable opening a Pull Request? You can also submit your plugin via the [Submit Ported Plugin issue form](https://github.com/Keee7/OBS-for-Android-Plugins/issues/new?template=plugin-submission.yml).

## Verification Status Definitions

Set `verification.status` in `plugin.json` accurately:

- `verified_device`: Core functionality has been tested on a real Android device with a specific OBS for Android version (fill in `tested_obs_version`, `tested_android`, `tested_device`, `verified_at`, and `notes`).
- `static_passed`: Passed static archive, ABI, and host symbol checks, but has not yet completed full on-device functional testing.
- `partial`: Works on Android with known limitations (document them clearly in `desktop_differences`).
- `broken` / `unverified`: Broken on current host builds or awaiting verification.
