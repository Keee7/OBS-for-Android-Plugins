# 提交已移植的 OBS for Android 插件

[English](CONTRIBUTING.md) · **简体中文**

欢迎向本目录提交已移植或新开发的 `.obsplugin` 插件！本仓库是 [OBS for Android](https://github.com/Keee7/OBS-for-Android) 的官方第三方插件目录站与自动 ABI 验包索引仓库。

> **想用 AI 自行开发或移植插件？**
> 可直接将 [docs/AGENT_PLUGIN_DEVELOPMENT_CN.md](docs/AGENT_PLUGIN_DEVELOPMENT_CN.md)（或英文版 [docs/AGENT_PLUGIN_DEVELOPMENT.md](docs/AGENT_PLUGIN_DEVELOPMENT.md)）提供给你的 AI 编程助手（Claude Code、Codex、Cursor、Antigravity 等），其中包含完整的 SDK 配置、ABI 契约、CMake 模板、GLES 3.2 着色器规范、`.obsplugin` 打包与自检流程。

## 提交前检查清单

1. **使用官方 SDK 编译与打包**：使用 **OBS for Android Plugin SDK**（可从 [OBS for Android Releases](https://github.com/Keee7/OBS-for-Android/releases) 下载 `OBS-Android-plugin-sdk-arm64-v8a.tar.gz`）编译 `arm64-v8a` `.so`，并通过 SDK 内置的 `tools/pack-obsplugin.py`（或主仓 `scripts/pack-obsplugin.py`）打包为 `.obsplugin`。
2. **合规且不冲突的模块名**：`module` 名称仅允许匹配 `^[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}$`（不能包含 `.`），必须与目录名 `plugins/<module>/` 及包内路径 `bin/arm64-v8a/<module>.so` 一致，且不可与 [hosts/hosts.json](hosts/hosts.json) 中的 `builtin_modules` 冲突。
3. **公开 HTTPS 发布链接**：将 `.obsplugin` 发布到你的公开 GitHub Releases（或其他稳定的 HTTPS 链接）。App 内置插件商店强制使用 HTTPS 并在安装前校验锁定后的 SHA-256。
4. **明确标注开源协议**：填写标准 SPDX 协议标识（注意与 OBS for Android / `libobs` 的 GPL-2.0-or-later 兼容性）。
5. **不要原地覆盖已发布的包体**：仓库的定时完整性巡检（[verify-integrity.yml](.github/workflows/verify-integrity.yml)）会定期重新下载有效版本的包体并核对 `lock.json` 中的 SHA-256，一旦发现远端文件变动或下载失效会自动创建安全告警 Issue。修复问题请发布新版本号。

## 提交步骤（Pull Request）

1. 在 `plugins/<module>/` 下新建 `plugin.json`（字段规范见 [schemas/plugin.schema.json](schemas/plugin.schema.json)，可参考 [plugins/move-transition/plugin.json](plugins/move-transition/plugin.json) 或 [plugins/obs-multi-rtmp/plugin.json](plugins/obs-multi-rtmp/plugin.json)）。
   - 多语言字段（`name`、`summary`、`description`、`desktop_differences`、`usage_guide`、`permissions_note`、`changelog` 等）均需同时填写 `zh` 和 `en`。
   - `id` 与 `releases[].version` 必须与 `.obsplugin` 内 `data/manifest.json` 完全一致。
2. **图标与截图均为可选项**：
   - 如提供本地媒体文件，请放在 `plugins/<module>/media/` 下（也可直接填写 `https://` 外链）。
   - 图片支持 PNG / JPG / WebP / AVIF / SVG，单张不超过 **5 MB**；视频支持 WebM / MP4，单个不超过 **15 MB**；`media` 列表最多 8 项。
3. 在本地运行验包并生成 `plugins/<module>/lock.json`：
   ```bash
   python scripts/verify_plugin.py --check-downloads --update-lock
   ```
   - 如需直接对刚编译出的单个本地 `.obsplugin` 进行独立验包（不读取 `lock.json` 缓存，也不要求先写 `plugin.json`）：
     ```bash
     python scripts/verify_plugin.py --package path/to/my-plugin.obsplugin
     ```
   - 如需在上传 GitHub Release 前结合 `plugin.json` 预检本地包，可传 `--local-dir path/to/dist`（按 URL 文件名命中本地包后会无条件重新校验，不会跳过已有 `lock.json` 记录）。
4. *（可选）* 检查目录站静态构建：
   ```bash
   python scripts/build_registry.py
   cd web && npm ci && npm run typecheck && npm run build
   ```
5. 发起指向 `main` 分支的 Pull Request。CI（[verify-pr.yml](.github/workflows/verify-pr.yml)）会执行 `verify_plugin.py --check-downloads --force-reverify`，强制复核包体结构、16 KB 页对齐、ABI 契约、宿主符号兼容性及 `lock.json` 一致性，并在 PR 下生成审查报告。

> 如果你不熟悉提 PR，也可以先通过 [提交已移植插件表单](https://github.com/Keee7/OBS-for-Android-Plugins/issues/new?template=plugin-submission.yml) 提交插件信息。

## 验证状态说明

请根据实际测试情况填写 `plugin.json` 中的 `verification.status`：

- `verified_device`：已在指定 OBS for Android 版本与真机上实测核心功能（需在 `verification` 中注明 `tested_obs_version`、`tested_android`、`tested_device`、`verified_at` 与 `notes`）。
- `static_passed`：仅通过静态包结构与 ABI/符号校验，尚未完成完整真机功能实测。
- `partial`：存在已知限制（请在 `desktop_differences` 中清晰说明）。
- `broken` / `unverified`：已失效或待验证。
