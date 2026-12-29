# OBS for Android Plugins

[English](README.md) · **简体中文** · [在线目录](https://keee7.github.io/OBS-for-Android-Plugins/?lang=zh)

[OBS for Android](https://github.com/Keee7/OBS-for-Android) 第三方插件目录站与自动验包索引仓库。

## 已收录插件

当前适配 OBS for Android 0.5.1 / arm64-v8a：

| Module | 名称 | 版本 | 类型 | 移植仓库 | 状态 |
| --- | --- | --- | --- | --- | --- |
| `obs-multi-rtmp` | 多路推流 | `0.8.0.1` | Qt 6.12 | [obs-multi-rtmp-android](https://github.com/Keee7/obs-multi-rtmp-android) | 静态校验通过，真机已加载 |
| `move-transition` | Move 转场与动画滤镜 | `3.2.2` | Pure-C | [obs-move-transition-android](https://github.com/Keee7/obs-move-transition-android) | 真机验证 |
| `source-record` | 单源独立录制 | `0.5.0` | Pure-C | [obs-source-record-android](https://github.com/Keee7/obs-source-record-android) | 真机验证 |
| `obs-shaderfilter` | 自定义着色器滤镜 | `2.6.1` | Pure-C | [obs-shaderfilter-android](https://github.com/Keee7/obs-shaderfilter-android) | 真机验证 |

## 安装方式

1. **应用内直接安装（推荐）**：在 OBS for Android（`0.5.0+`）中打开 **工具 → 插件管理器 → 浏览**，直接下载安装或切到 **更新** 页一键升级（强制 HTTPS + SHA-256 校验）。
2. **直接打开**：从对应插件仓库的 Releases 下载 `.obsplugin` 安装包后，直接点击并选择使用 OBS for Android 打开。
3. **手动导入**：在 OBS for Android「工具 → 插件管理器 → 已安装 → 导入插件」中选择该文件。

导入后重启 OBS for Android 生效。

## 目录结构

```text
docs/           面向 AI Agent 的插件开发指南（中 / 英）
hosts/          OBS for Android 各版本 ABI、Qt、NDK 与符号表基线
plugins/        插件目录信息与校验锁定文件
schemas/        JSON Schema
scripts/        包体校验、完整性巡检与目录索引生成脚本
web/            静态目录站源码
wishlist.json   插件移植进度
```

## 本地构建

```bash
python scripts/verify_plugin.py
cd web && npm install && npm run dev
npm run build
```

## 贡献与部署

- 使用 AI 开发 / 移植插件：见 [面向 AI Agent 的插件开发指南](docs/AGENT_PLUGIN_DEVELOPMENT_CN.md)（[English](docs/AGENT_PLUGIN_DEVELOPMENT.md)）
- 提交插件：见 [CONTRIBUTING_CN.md](CONTRIBUTING_CN.md)（[English](CONTRIBUTING.md)）
- GitHub Pages：推送 `main` 后由 [deploy.yml](.github/workflows/deploy.yml) 自动部署
- Cloudflare Pages：构建命令 `python3 scripts/build_registry.py && cd web && npm ci && VITE_BASE=/ npm run build`，输出目录 `web/dist`
