# 提交已移植的 OBS for Android 插件

欢迎向本目录提交已移植的 `.obsplugin` 插件！

## 提交前检查清单

1. 使用 OBS for Android Plugin SDK 编译 `arm64-v8a` `.so`，并通过主仓 `pack-obsplugin.py` 打包为 `.obsplugin`。
2. `module` 名称仅允许 `[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}`，且不可与 `hosts/hosts.json` 中的 `builtin_modules` 冲突。
3. 将 `.obsplugin` 发布到你的公开 GitHub Releases（HTTPS 链接）。
4. 明确标注开源协议（注意 OBS for Android 的 GPL-2.0-or-later 兼容性）。

## 提交步骤

1. 在 `plugins/<module>/` 下新建 `plugin.json`（字段参考 `schemas/plugin.schema.json` 或 `plugins/move-transition/plugin.json`）。
2. 图标与截图均为**可选项**；如提供图片，请放在 `plugins/<module>/media/` 下（支持 PNG / JPG / WebP / AVIF / SVG，单张不超过 5 MB；也可直接填写 HTTPS 外链）。
3. 在本地运行验包并生成 `lock.json`：
   ```bash
   python scripts/verify_plugin.py --check-downloads --update-lock
   ```
4. 发起 Pull Request，CI 会自动复核包结构、ABI 契约、宿主符号兼容性并在 PR 下生成审查报告。

## 验证状态说明

- `verified_device`：已在指定 OBS for Android 版本与真机上实测核心功能（需在 `verification` 字段注明测试宿主版本与设备）。
- `static_passed`：仅通过静态包结构与 ABI/符号校验，尚未完成真机实测。
- `partial`：存在已知限制（请在 `desktop_differences` 中说明）。
- `broken` / `unverified`：已失效或待验证。
