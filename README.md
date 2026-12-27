# OBS for Android Plugins

**English** · [简体中文](README_CN.md) · [Plugin Directory](https://keee7.github.io/OBS-for-Android-Plugins/?lang=en)

Third-party plugin directory and ABI verification registry for [OBS for Android](https://github.com/Keee7/OBS-for-Android).

## Listed Plugins

Targeting OBS for Android 0.5.0 / arm64-v8a:

| Module | Name | Version | Type | Port Repository | Status |
| --- | --- | --- | --- | --- | --- |
| `obs-multi-rtmp` | Multiple RTMP Outputs | `0.8.0.1` | Qt 6.12 | [obs-multi-rtmp-android](https://github.com/Keee7/obs-multi-rtmp-android) | ABI verified, loaded on device |
| `move-transition` | Move | `3.2.2` | Pure-C | [obs-move-transition-android](https://github.com/Keee7/obs-move-transition-android) | Device verified |
| `source-record` | Source Record | `0.5.0` | Pure-C | [obs-source-record-android](https://github.com/Keee7/obs-source-record-android) | Device verified |
| `obs-shaderfilter` | obs-shaderfilter | `2.6.1` | Pure-C | [obs-shaderfilter-android](https://github.com/Keee7/obs-shaderfilter-android) | Device verified |

## Installation

1. **In-app (Recommended)**: Open **Tools → Plugin Manager → Browse** in OBS for Android (`0.5.0+`) to install or update directly with automatic HTTPS + SHA-256 verification.
2. **Direct open**: Download a `.obsplugin` archive from the plugin's GitHub Releases and open it directly with OBS for Android.
3. **Manual import**: Import the `.obsplugin` file via **Tools → Plugin Manager → Installed → Import Plugin**.

Restart OBS for Android to apply.

## Repository Layout

```text
hosts/          Host ABI, Qt, NDK, and exported symbol baselines per OBS for Android release
plugins/        Plugin metadata and verified lock files
schemas/        JSON Schemas
scripts/        Static package verifier, integrity audit, and registry builder
web/            Static directory site source
wishlist.json   Plugin porting tracker
```

## Local Build

```bash
python scripts/verify_plugin.py
cd web && npm install && npm run dev
npm run build
```

## Contributing & Deployment

- Submit a plugin: see [CONTRIBUTING.md](CONTRIBUTING.md)
- GitHub Pages: deployed automatically from `main` via [deploy.yml](.github/workflows/deploy.yml)
- Cloudflare Pages: build command `python3 scripts/build_registry.py && cd web && npm ci && VITE_BASE=/ npm run build`, output directory `web/dist`
