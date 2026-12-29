# OBS for Android 插件开发指南（面向 AI Agent）

[English](AGENT_PLUGIN_DEVELOPMENT.md) · **简体中文**

本文档是一份**自包含、可机读验证的工程规范**，专门面向 AI 编程助手（Claude Code、Codex、Cursor、Antigravity、GitHub Copilot 等），用于帮助用户借助 AI 从零开发新的 **OBS for Android** 原生插件，或将现有桌面版 OBS Studio 插件移植到 Android，并完成 `.obsplugin` 打包、静态 ABI/符号验包与向官方 [OBS for Android Plugins](https://github.com/Keee7/OBS-for-Android-Plugins) 目录提交。

---

## 0. 开箱即用的 AI 提示词模板

用户可以直接复制以下任一提示词发给 AI 编程助手：

**移植已有桌面版 OBS 插件：**
> 请仔细阅读 `https://raw.githubusercontent.com/Keee7/OBS-for-Android-Plugins/main/docs/AGENT_PLUGIN_DEVELOPMENT_CN.md`（或英文版 `AGENT_PLUGIN_DEVELOPMENT.md`）并严格遵守其中的全部规则。
> 请将 `<上游 GitHub 仓库链接>`（版本 `<tag 或 commit>`）移植到 OBS for Android（`arm64-v8a`）。
> 先做可行性评估（Pure-C Tier 1 / Qt UI Tier 2 / 是否依赖无法替代的桌面专属 API），向我说明方案，再编写 Android 构建配置或补丁、使用 OBS for Android Plugin SDK 编译、通过 `pack-obsplugin.py` 打包并完成静态验包，最后汇报所有检查结果和与桌面版的差异。

**从零开发新的 OBS for Android 插件：**
> 请仔细阅读 `https://raw.githubusercontent.com/Keee7/OBS-for-Android-Plugins/main/docs/AGENT_PLUGIN_DEVELOPMENT_CN.md` 并严格遵守其中的全部规则。
> 请为 OBS for Android 开发一个名为 `<module-name>` 的新插件，功能需求如下：`<描述具体功能>`。
> 除非确实需要自定义 Qt 停靠面板/窗口，否则优先采用 Pure-C（Tier 1）。请完成 CMake 配置、ABI 声明宏、中英文 `data/locale/` 本地化文件、兼容 OpenGL ES 3.2 的 `.effect` 着色器（如有），使用 OBS for Android Plugin SDK 编译，并通过 `pack-obsplugin.py` 完成打包与静态校验。

---

## 1. Agent 必须遵守的硬性约束

在编写任何代码之前，先确认以下不可违背的约束：

1. **严禁使用桌面版 `libobs` 头文件编译。**
   OBS for Android 在公开结构体（如 `obs_source_frame`、`encoder_texture`）中扩展了 Android 专属字段。必须使用官方 **OBS for Android Plugin SDK**（`OBS-Android-plugin-sdk-arm64-v8a.tar.gz`）中的头文件与导入库。
2. **目标架构与工具链硬契约：**
   - 架构：`arm64-v8a`（64 位小端 ELF，`ET_DYN`，`EM_AARCH64`）
   - 16 KB ELF 页对齐：`PT_LOAD` 的 `p_align >= 16384`（`-Wl,-z,max-page-size=16384`）
   - Android NDK 主版本：**`r30`**（`ndk_major = 30`，必须与宿主契约一致）
   - Android API 级别：**`ANDROID_PLATFORM=android-29`**（`min_sdk <= 29`）
   - C++ STL：**`ANDROID_STL=c++_shared`**（必须与宿主 `libc++_shared.so` 一致，禁止静态 STL）
   - Plugin ABI 版本：**`1`**（`SDK 2.0.0`）
   - 最新宿主基线请始终以 [`hosts/hosts.json`](../hosts/hosts.json) 和 [`hosts/<version>/android-plugin-abi.json`](../hosts/0.5.1/android-plugin-abi.json) 为准。
3. **每个 `.obsplugin` 包内只能包含唯一一个 `.so`：**
   - 二进制路径必须为 `bin/arm64-v8a/<module>.so`。
   - **严禁**在 `bin/` 或 `data/` 中夹带任何额外的第三方 `.so`。所有第三方依赖库必须**静态链接**（`.a` 或 header-only）并隐藏符号（`-Wl,--exclude-libs,ALL`）。
4. **必须包含 ELF ABI Note 与 4 个导出符号：**
   - `.so` 必须包含 `.note.obs.android.abi` 段（通过 `OBS_DECLARE_ANDROID_PLUGIN_ABI()` 或 `OBS_DECLARE_ANDROID_QT_PLUGIN_ABI()` 生成）。
   - 必须导出 4 个动态符号：`obs_module_load`、`obs_module_set_pointer`、`obs_module_ver`、`obs_android_plugin_abi_version`。
5. **模块命名规范与内置模块防冲突：**
   - `module` 必须匹配 `^[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}$`（禁止包含 `.`）。
   - 禁止与 [`hosts/hosts.json`](../hosts/hosts.json) 中的 22 个内置模块重名：
     `android-audio`、`android-browser`、`android-camera`、`android-capture`、`android-mediacodec`、`android-ndi`、`android-screen`、`frontend-tools`、`image-source`、`libobslua`、`nikon-source`、`obs-encode-sink`、`obs-ffmpeg`、`obs-filters`、`obs-libfdk`、`obs-outputs`、`obs-transitions`、`obs-webrtc`、`obs-websocket`、`obs-x264`、`rtmp-services`、`text-freetype2`。
6. **在 `pack-obsplugin.py` 与 `scripts/verify_plugin.py --package` 均输出 `PASS` 之前，不得宣称静态验包通过。**
   请注意：静态校验覆盖包体、ELF/ABI、依赖库与符号表，但真机 `dlopen` 加载与 OpenGL ES 3.2 GPU 着色器编译仍需在真机实测确认（三层校验的具体差异见第 7.4 节）。

---

## 2. 可行性评估与层级选择（第一步）

在修改构建脚本前，先对插件进行分级判断：

| 层级（Tier） | 标识值 | 适用场景 | 构建依赖 | 兼容性 |
| --- | --- | --- | --- | --- |
| **Tier 1：Pure-C** *（强烈优先）* | `pure-c` (`1`) | 源、滤镜、转场、输出、编码器、服务，或仅依赖 `obs_properties` 与纯 C `obs-frontend-api` 回调的工具插件 | Android NDK r30 + OBS Android Plugin SDK（无需安装 Qt） | 跨宿主 Qt 小版本升级保持兼容（ELF Note 中 `qt_version = 0`） |
| **Tier 2：Qt UI** | `qt-ui` (`2`) | 需要自定义 Qt6 控件、对话框、停靠面板（`obs_frontend_add_dock_by_id`）或工具菜单 `QAction` 的插件 | Android NDK r30 + OBS Android Plugin SDK + Qt `6.12.x`（`android_arm64_v8a` + 宿主机工具） | 在宿主相同 Qt `major.minor` 系列（`6.12.x`）内兼容；仅允许公开 Qt6 API |
| **不支持移植** | — | 核心能力强依赖桌面系统采集/音频/窗口 API（WASAPI、DirectShow、DXGI、WGC、X11、Wayland、PipeWire、CoreAudio、ScreenCaptureKit）或依赖 Qt 私有头文件（`Qt_6_PRIVATE_API`） | 及早停止并向用户说明原因 | 不要为不存在的系统 API 写假实现 |

**Agent 决策建议：**
- 若桌面插件仅包含少量可选的平台专属模块（例如 `move-transition` 中的 Windows DirectShow 滤镜），在 Android 构建中剔除该模块并在 `desktop_differences` 中说明即可。
- 若插件只是为了一个简单配置面板而引入 Qt，优先评估是否可改用 `obs_properties_*` 保持 Tier 1（Pure-C），大幅降低构建门槛并提升长期兼容性。
- 若需求仅为轻量自动化（定时切换、计时器、简单文本/触发器），OBS for Android 已内置 `libobslua`（「工具 → 脚本」），直接编写 `.lua` 脚本往往无需编译原生插件。

---

## 3. 获取 SDK 与编译工具链

1. **下载预构建 Plugin SDK**：
   - 前往 [OBS for Android Releases](https://github.com/Keee7/OBS-for-Android/releases) 下载 `OBS-Android-plugin-sdk-arm64-v8a.tar.gz`（自 `v0.5.0` 起随 Release 发布），执行 `tar -xzf OBS-Android-plugin-sdk-arm64-v8a.tar.gz` 解压后会生成 `android-plugin-sdk/` 目录，将 `$OBS_SDK_DIR` 指向该目录。
   - *（Windows 提示：请将 `$OBS_SDK_DIR` 和 CMake 构建目录放在较短路径下，例如 `C:\work\...`，避免 CMake `TryCompile` 触发 Windows `MAX_PATH` 路径过长报错。）*
   - SDK 目录结构：
     ```text
     $OBS_SDK_DIR/
       abi/
         android-plugin-abi.json          # ABI 契约与符号白名单
         obs-plugin-host-symbols.txt      # 宿主各共享库导出符号清单
       include/
         obs/                             # Android 适配版 libobs 与 obs-frontend-api 头文件
         simde/                           # SIMDe 头文件（用于将 x86 SSE/AVX 迁移到 NEON）
       lib/
         arm64-v8a/
           liblibobs.so
           libobs-frontend-api.so
         cmake/OBSAndroidPlugin/
           OBSAndroidPluginConfig.cmake
       tools/
         pack-obsplugin.py                # 静态 ELF/ABI 校验与 .obsplugin 打包脚本
     ```
2. **Android NDK**：
   - 安装 Android NDK **r30**（`$ANDROID_NDK_ROOT`），CMake 工具链路径为 `$ANDROID_NDK_ROOT/build/cmake/android.toolchain.cmake`。
3. **Qt 6.12 Android 套件（仅 Tier 2 Qt UI 插件需要）**：
   - 安装与宿主 `qt_series` 一致的 Qt（OBS for Android 0.5.1 为 `6.12.x`），需同时具备：
     - Android `arm64-v8a` 目标库（`$QT_ANDROID_PREFIX`，如 `.../6.12.1/android_arm64_v8a`）
     - 宿主机桌面工具（`$QT_HOST_PATH`，如 `.../6.12.1/gcc_64` 或 `msvc2022_64`，供 `moc`/`uic`/`rcc` 使用）
4. **基础工具**：CMake >= 3.24、Ninja、Python >= 3.10。

---

## 4. 必需源码声明与 CMake 模板

### 4.1 Pure-C 插件（Tier 1）

> **官方 Pure-C 示例仓库：** [`Keee7/obs-source-record-android`](https://github.com/Keee7/obs-source-record-android)（真实 Pure-C 滤镜与独立录制移植案例）。

下面是一个**完整、极简、已通过从零编译与静态验包实测的 Pure-C 视频滤镜模板**（`my-grayscale-filter`），包含真实的 `obs_source_info` 注册、`obs_properties` 滑块、中英文多语言文件与 OpenGL ES 3.2 安全着色器：

**`src/grayscale-filter.c`：**

```c
/* SPDX-License-Identifier: GPL-2.0-or-later */
#include <obs-android-plugin-abi.h>
#include <obs-module.h>

OBS_DECLARE_MODULE()
OBS_MODULE_USE_DEFAULT_LOCALE("my-grayscale-filter", "en-US")
OBS_DECLARE_ANDROID_PLUGIN_ABI()

struct grayscale_filter_data {
	obs_source_t *context;
	gs_effect_t *effect;
	gs_eparam_t *param_intensity;
	float intensity;
};

static const char *grayscale_get_name(void *unused)
{
	UNUSED_PARAMETER(unused);
	return obs_module_text("GrayscaleFilter");
}

static void grayscale_update(void *data, obs_data_t *settings)
{
	struct grayscale_filter_data *f = data;
	f->intensity = (float)obs_data_get_double(settings, "intensity");
}

static void *grayscale_create(obs_data_t *settings, obs_source_t *context)
{
	struct grayscale_filter_data *f = bzalloc(sizeof(*f));
	f->context = context;

	char *effect_path = obs_module_file("grayscale.effect");
	obs_enter_graphics();
	f->effect = gs_effect_create_from_file(effect_path, NULL);
	if (f->effect) {
		f->param_intensity = gs_effect_get_param_by_name(f->effect, "intensity");
	}
	obs_leave_graphics();
	bfree(effect_path);

	if (!f->effect) {
		blog(LOG_ERROR, "[my-grayscale-filter] Failed to load grayscale.effect");
		bfree(f);
		return NULL;
	}

	grayscale_update(f, settings);
	return f;
}

static void grayscale_destroy(void *data)
{
	struct grayscale_filter_data *f = data;
	if (!f)
		return;
	if (f->effect) {
		obs_enter_graphics();
		gs_effect_destroy(f->effect);
		obs_leave_graphics();
	}
	bfree(f);
}

static void grayscale_video_render(void *data, gs_effect_t *effect)
{
	UNUSED_PARAMETER(effect);
	struct grayscale_filter_data *f = data;

	if (!obs_source_process_filter_begin(f->context, GS_RGBA, OBS_ALLOW_DIRECT_RENDERING))
		return;

	gs_effect_set_float(f->param_intensity, f->intensity);
	obs_source_process_filter_end(f->context, f->effect, 0, 0);
}

static obs_properties_t *grayscale_properties(void *data)
{
	UNUSED_PARAMETER(data);
	obs_properties_t *props = obs_properties_create();
	obs_properties_add_float_slider(props, "intensity", obs_module_text("Intensity"), 0.0, 1.0, 0.05);
	return props;
}

static void grayscale_defaults(obs_data_t *settings)
{
	obs_data_set_default_double(settings, "intensity", 1.0);
}

static struct obs_source_info g_grayscale_filter = {
	.id = "my_grayscale_filter",
	.type = OBS_SOURCE_TYPE_FILTER,
	.output_flags = OBS_SOURCE_VIDEO,
	.get_name = grayscale_get_name,
	.create = grayscale_create,
	.destroy = grayscale_destroy,
	.update = grayscale_update,
	.get_defaults = grayscale_defaults,
	.get_properties = grayscale_properties,
	.video_render = grayscale_video_render,
};

bool obs_module_load(void)
{
	obs_register_source(&g_grayscale_filter);
	blog(LOG_INFO, "[my-grayscale-filter] Loaded (ABI v%u)", obs_android_plugin_abi_version());
	return true;
}

void obs_module_unload(void)
{
}
```

**`data/grayscale.effect`**（兼容 OpenGL ES 3.2）：

```hlsl
uniform float4x4 ViewProj;
uniform texture2d image;
uniform float intensity;

sampler_state textureSampler {
	Filter    = Linear;
	AddressU  = Clamp;
	AddressV  = Clamp;
};

struct VertData {
	float4 pos : POSITION;
	float2 uv  : TEXCOORD0;
};

VertData VSDefault(VertData v_in)
{
	VertData vert_out;
	vert_out.pos = mul(float4(v_in.pos.xyz, 1.0), ViewProj);
	vert_out.uv  = v_in.uv;
	return vert_out;
}

float4 PSGrayscale(VertData v_in) : TARGET
{
	float4 src = image.Sample(textureSampler, v_in.uv);
	float luma = dot(src.rgb, float3(0.2126, 0.7152, 0.0722));
	float3 out_rgb = lerp(src.rgb, float3(luma, luma, luma), saturate(intensity));
	return float4(out_rgb, src.a);
}

technique Draw
{
	pass
	{
		vertex_shader = VSDefault(v_in);
		pixel_shader  = PSGrayscale(v_in);
	}
}
```

**`data/locale/en-US.ini`** 与 **`data/locale/zh-CN.ini`**：

```ini
# data/locale/en-US.ini
GrayscaleFilter="Grayscale Filter"
Intensity="Intensity"

# data/locale/zh-CN.ini
GrayscaleFilter="灰度滤镜"
Intensity="强度"
```

**`CMakeLists.txt`（Tier 1）：**

```cmake
cmake_minimum_required(VERSION 3.24)
project(my-grayscale-filter VERSION 1.0.0 LANGUAGES C)

find_package(OBSAndroidPlugin REQUIRED)

add_library(my-grayscale-filter MODULE
  src/grayscale-filter.c
)

target_link_libraries(my-grayscale-filter PRIVATE OBS::libobs)
obs_android_configure_plugin(my-grayscale-filter)
```

*（若插件还调用了纯 C `obs-frontend-api` 或数学库函数，在 `target_link_libraries` 中补充 `OBS::frontend-api m` 即可；移植上游插件时也可像 `obs-source-record-android` 一样将 `OBS_DECLARE_ANDROID_PLUGIN_ABI()` 单独放在 `android_plugin_abi.c` 中。）*

> `obs_android_configure_plugin(<target>)` 会自动检查 `ANDROID_ABI=arm64-v8a` 与 `ANDROID_STL=c++_shared`，设置 `PREFIX ""` / `SUFFIX ".so"`，开启 PIC 与隐藏符号可见性（`C_VISIBILITY_PRESET hidden`、`CXX_VISIBILITY_PRESET hidden`、`VISIBILITY_INLINES_HIDDEN ON`），并添加 `-Wl,-z,max-page-size=16384` 与 `-Wl,--exclude-libs,ALL`。

**配置与构建命令（Tier 1）：**

```bash
cmake -S . -B build-arm64 -G Ninja \
  -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_TOOLCHAIN_FILE="$ANDROID_NDK_ROOT/build/cmake/android.toolchain.cmake" \
  -DANDROID_ABI=arm64-v8a \
  -DANDROID_PLATFORM=android-29 \
  -DANDROID_STL=c++_shared \
  -DCMAKE_FIND_ROOT_PATH="$OBS_SDK_DIR" \
  -DCMAKE_PREFIX_PATH="$OBS_SDK_DIR"

cmake --build build-arm64
```

> **为什么必须同时传 `-DCMAKE_FIND_ROOT_PATH="$OBS_SDK_DIR"`：** Android NDK 的 `android.toolchain.cmake` 默认将 `CMAKE_FIND_ROOT_PATH_MODE_PACKAGE` 设为 `ONLY`，仅传 `CMAKE_PREFIX_PATH` 会导致 `find_package(OBSAndroidPlugin REQUIRED)` 找不到 SDK。

### 4.2 Qt UI 插件（Tier 2）

> **官方 Qt UI 示例仓库：** [`Keee7/obs-multi-rtmp-android`](https://github.com/Keee7/obs-multi-rtmp-android)（真实 Qt 6.12 停靠面板与配置对话框移植案例）。

新建 `android-abi-note.cpp`（**`<QtGlobal>` 必须在 `<obs-android-plugin-abi.h>` 之前引入**，否则 `QT_VERSION` 未定义会导致宏不可用）：

```cpp
#include <QtGlobal>
#include <obs-android-plugin-abi.h>

OBS_DECLARE_ANDROID_QT_PLUGIN_ABI()
```

**`CMakeLists.txt`（Tier 2）：**

```cmake
cmake_minimum_required(VERSION 3.24)
project(my-qt-plugin VERSION 1.0.0 LANGUAGES C CXX)

set(CMAKE_CXX_STANDARD 20)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

find_package(OBSAndroidPlugin REQUIRED)
find_package(Qt6 REQUIRED COMPONENTS Core Gui Widgets)

add_library(my-qt-plugin MODULE
  android-abi-note.cpp
  src/my-dock.hpp
  src/my-dock.cpp
)

obs_android_configure_qt_plugin(my-qt-plugin)
```

> `obs_android_configure_qt_plugin(<target>)` 会自动调用 `obs_android_configure_plugin`，核验 `Qt6` 主次版本与 SDK 一致（`6.12.x`），开启 `AUTOMOC`/`AUTOUIC`/`AUTORCC`，并链接 `OBS::libobs`、`OBS::frontend-api`、`Qt6::Core`、`Qt6::Gui`、`Qt6::Widgets`。如有需要可额外链接 `Qt6::Network`、`Qt6::Svg`、`Qt6::Xml`。

**配置与构建命令（Tier 2）：**

```bash
cmake -S . -B build-arm64 -G Ninja \
  -DCMAKE_BUILD_TYPE=Release \
  -DCMAKE_TOOLCHAIN_FILE="$ANDROID_NDK_ROOT/build/cmake/android.toolchain.cmake" \
  -DANDROID_ABI=arm64-v8a \
  -DANDROID_PLATFORM=android-29 \
  -DANDROID_STL=c++_shared \
  -DQT_HOST_PATH="$QT_HOST_PATH" \
  -DCMAKE_FIND_ROOT_PATH="$QT_ANDROID_PREFIX;$OBS_SDK_DIR" \
  -DCMAKE_PREFIX_PATH="$QT_ANDROID_PREFIX;$OBS_SDK_DIR"

cmake --build build-arm64
```

### 4.3 移植上游仓库的两种推荐组织方式

- **外层封装 CMake 仓**（参考 `obs-move-transition-android`、`obs-multi-rtmp-android`、`obs-source-record-android`）：在独立移植仓中仅维护 `CMakeLists.txt`、`android_plugin_abi.c`（或 `android-abi-note.cpp`）和 `upstream.json`，通过 `-DUPSTREAM_DIR=./src` 指向固定 commit 的上游源码。
- **补丁式移植仓**（参考 `obs-shaderfilter-android`）：维护 `android-support.patch`（以及如 `gles-shaders.patch`），在上游 `CMakeLists.txt` 顶部注入 `if(ANDROID) ... return() endif()` 并在源码中用 `#ifdef __ANDROID__` 隔离差异。

---

## 5. ABI、动态库与符号白名单

每个 `.so` 都会按照 `android-plugin-abi.json` 与 `obs-plugin-host-symbols.txt` 进行静态检查。

### 5.1 允许的 `DT_NEEDED` 动态依赖库

- **Tier 1（`pure-c`）与 Tier 2（`qt-ui`）通用白名单：**
  `liblibobs.so`、`libobs-frontend-api.so`、`libc++_shared.so`、`libc.so`、`libm.so`、`libdl.so`、`liblog.so`、`libz.so`、`libGLESv2.so`、`libGLESv3.so`、`libEGL.so`、`libandroid.so`、`libmediandk.so`、`libaaudio.so`、`libcamera2ndk.so`、`libjnigraphics.so`、`libnativewindow.so`、`libOpenSLES.so`
- **Tier 2（`qt-ui`）额外允许的库：**
  `libQt6Core_arm64-v8a.so`、`libQt6Gui_arm64-v8a.so`、`libQt6Widgets_arm64-v8a.so`、`libQt6Network_arm64-v8a.so`、`libQt6Svg_arm64-v8a.so`、`libQt6Xml_arm64-v8a.so`

任何白名单之外的 `DT_NEEDED`（例如 `libcurl.so`、`libssl.so`、`libavcodec.so`、`libQt6Quick_arm64-v8a.so`、`libobs.so`）都会导致**校验失败**，必须改为静态链接。

### 5.2 禁止使用的 Qt 私有 API

- 禁止任何匹配 `Qt_6_PRIVATE_API` 或 `*_PRIVATE_API` 的 ELF 符号版本依赖。
- 禁止引用包含以下片段的符号：`QtAndroidPrivate`、`QObjectPrivate`、`QWidgetPrivate`、`QWindowPrivate`、`QGuiApplicationPrivate`、`QApplicationPrivate`、`QPlatformNativeInterface`、`QPlatformIntegration`。

### 5.3 `obs-frontend-api` 白名单

- **Pure-C（Tier 1）**：标准非 Qt 接口（`obs_frontend_add_event_callback`、`obs_frontend_add_save_callback`、`obs_frontend_add_tools_menu_item`、`obs_frontend_get_current_scene`、`obs_frontend_get_scenes`、`obs_frontend_streaming_*`、`obs_frontend_recording_*`、`obs_frontend_get_profile_config` 等），完整清单见 [`hosts/0.5.1/android-plugin-abi.json`](../hosts/0.5.1/android-plugin-abi.json)。
- **Qt UI（Tier 2）额外允许接口**：
  - `obs_frontend_add_dock_by_id` *（注册停靠面板必须使用此接口，严禁调用已废弃的 `obs_frontend_add_dock`）*
  - `obs_frontend_remove_dock`
  - `obs_frontend_add_tools_menu_qaction`
  - `obs_frontend_get_main_window`
  - `obs_frontend_open_source_properties`、`obs_frontend_open_source_filters`、`obs_frontend_open_source_interaction`、`obs_frontend_open_sceneitem_edit_transform`
  - `obs_frontend_push_ui_translation`、`obs_frontend_pop_ui_translation`

### 5.4 Android 专属 `libobs` 导出接口

`liblibobs.so` 导出以下 Android 辅助符号（签名详见 `$OBS_SDK_DIR/include/obs/`）：
- `obs_android_host_plugin_abi_version`
- `obs_android_get_java_vm`
- `obs_android_get_app_context`
- `obs_android_storage_open`

### 5.5 查询宿主符号是否可用

如果不确定某个 `libobs`、`obs-frontend-api` 或 `Qt6` 符号是否存在于宿主 APK 中，直接检索 [`hosts/0.5.1/obs-plugin-host-symbols.txt`](../hosts/0.5.1/obs-plugin-host-symbols.txt)（或 `$OBS_SDK_DIR/abi/obs-plugin-host-symbols.txt`）。

---

## 6. Android 端常见工程坑点（来自真实移植经验）

在开发或移植时请主动检查以下高频问题：

1. **OpenGL ES 3.2 着色器兼容性（`.effect` / `.shader`）**：
   - OBS for Android 使用 **OpenGL ES 3.2**（Adreno / Mali / Immortalis），而非桌面端 D3D11 或桌面 OpenGL。
   - GLSL ES 类型检查严格：禁止 `int` 与 `float` 隐式混算，必须显式使用 `float(x)` 或浮点字面量 `1.0`。
   - 禁止定义与 GLSL ES 内置函数/关键字冲突的名称（如 `mod`、`fract`、`dot`、`mix`、`clamp`、`step`、`smoothstep`、`length`、`distance`、`reflect`、`refract`、`sample` 等）。
   - 标准写法可参考 [`examples/android-sample-tint-filter/data/tint.effect`](https://github.com/Keee7/OBS-for-Android/blob/main/examples/android-sample-tint-filter/data/tint.effect)。
2. **避免 `os_dlopen("obs")` / `dlsym` 桌面写法**：
   - 部分桌面插件通过 `os_dlopen("obs")` 动态查找 `gs_image_file_*` 等符号。在 Android 上，libobs 的 SONAME 为 **`liblibobs.so`**，且这些符号由 `liblibobs.so` 直接导出。应在 `#ifdef __ANDROID__` 分支下直接链接调用，而非 `dlopen`。
3. **Qt 停靠面板与移动端触控体验（Tier 2）**：
   - 必须通过 `obs_frontend_add_dock_by_id(id, title, widget)` 注册面板；Android 宿主会统一管理 `OBSDock`、在手机横屏下自动标签化并禁用悬浮窗。
   - 避免写死桌面大尺寸 `setFixedSize(...)`、依赖鼠标悬停交互或过密多列工具栏；长表单应套用 `QScrollArea`。
4. **硬件编码器（`MediaCodec`）并发上限**：
   - 移动端 SoC 对并发 `MediaCodec` 硬编实例数量有限制。推流/录制类插件（如 `obs-multi-rtmp`、`source-record`）应优先支持复用主推流编码器，或允许用户回退软件编码。
5. **Android 可写存储路径**：
   - 严禁硬编码 `/tmp`、`~/...` 或桌面目录。配置与状态使用 `obs_module_config_path(...)`，只读内置资源使用 `obs_module_file(...)`，用户录制/导出文件使用用户选择的 Android 可写路径或 `obs_android_storage_open`。
6. **x86 SIMD 指令迁移**：
   - 若上游源码包含 SSE/AVX 内联指令，可使用 SDK 已内置的 **SIMDe** 头文件（`$OBS_SDK_DIR/include/simde/`）平滑迁移至 `arm64-v8a` NEON。
7. **资源加载与多语言**：
   - 读取 `data/` 下资源使用 `obs_module_file("relative/path")` 并在使用后调用 `bfree(...)` 释放路径字符串。
   - 本地化文案放置于 `data/locale/en-US.ini` 与 `data/locale/zh-CN.ini`。

---

## 7. 打包 `.obsplugin` 与包体规范

### 7.1 标准包内结构

```text
my-plugin-1.0.0-arm64.obsplugin  （标准 ZIP / DEFLATE）
├── bin/
│   └── arm64-v8a/
│       └── my-plugin.so         # 唯一一个与模块名一致的 .so
└── data/
    ├── manifest.json            # 必填（pack-obsplugin.py 会自动写入 "android" 元数据）
    ├── locale/
    │   ├── en-US.ini
    │   └── zh-CN.ini
    └── my-effect.effect         # 可选着色器/纹理/素材（严禁包含 .so）
```

**宿主安装器安全限制：**
- 压缩后体积 <= **64 MB**
- 解压后总大小 <= **128 MB**
- 条目总数 <= **1,024**
- 禁止路径穿越（无前导 `/`、无 `..`、无 `\`）
- `data/` 下严禁包含任何 `.so` 文件

### 7.2 `data/manifest.json` 模板

```json
{
  "id": "org.example.my-plugin",
  "name": "my-plugin",
  "display_name": "My Plugin",
  "version": "1.0.0",
  "author": "Upstream Author",
  "description": "Concise description of what this plugin does.",
  "urls": {
    "repository": "https://github.com/your-user/my-plugin-android"
  }
}
```

> `pack-obsplugin.py` 会自动注入/更新 `"android"` 字段（`arch`、`tier`、`abi_version`、`ndk_major`、`min_sdk`、`binary_sha256`，以及可选的 `qt_version`、`porter`）。

### 7.3 打包与静态验包命令

运行 SDK 内的 `pack-obsplugin.py`：

```bash
python3 "$OBS_SDK_DIR/tools/pack-obsplugin.py" \
  --binary build-arm64/my-plugin.so \
  --data ./data \
  --output dist/my-plugin-1.0.0-arm64.obsplugin \
  --plugin-id org.example.my-plugin \
  --display-name "My Plugin" \
  --version 1.0.0 \
  --author "Upstream Author" \
  --porter "YourName" \
  --repository "https://github.com/your-user/my-plugin-android"
```

未显式指定 `--contract` 与 `--host-symbols` 时，`pack-obsplugin.py` 会自动加载 `$OBS_SDK_DIR/abi/android-plugin-abi.json` 和 `$OBS_SDK_DIR/abi/obs-plugin-host-symbols.txt`。

确认输出包含：
```text
PASS: packaged dist/my-plugin-1.0.0-arm64.obsplugin
  module:        my-plugin
  abi:           v1 (pure-c, NDK r30, p_align=16384)
  DT_NEEDED:     ...
  binary SHA256: ...
  pkg    SHA256: ...
```

接着使用目录仓库的独立单包校验入口直接校验刚产出的 `.obsplugin`（无 `lock.json` 缓存）：

```bash
python scripts/verify_plugin.py --package dist/my-plugin-1.0.0-arm64.obsplugin
```

### 7.4 三层校验范围对照（不要混淆）

不同校验工具覆盖的范围略有差异，具体对照如下：

| 校验项 | SDK `pack-obsplugin.py` | 目录 `verify_plugin.py --package` / PR CI | 宿主安装器 `OBSAndroidPluginValidator` + 运行时 |
| --- | --- | --- | --- |
| ELF64 / AArch64 / `ET_DYN` / 16 KB `p_align` | 支持 | 支持（含 `.so` <= 64 MB） | 支持（含 `.so` <= 64 MB） |
| `.note.obs.android.abi`（ABI、tier、NDK、minSdk、Qt） | 支持（按单版 SDK 契约） | 支持（核对 `hosts/hosts.json` 全部基线） | 支持（另校验 `LIBOBS_API_VER` 主版本不高于宿主） |
| `DT_NEEDED`、`Qt_6_PRIVATE_API`、frontend 白名单、4 个导出符号、`obs-plugin-host-symbols.txt` | 支持 | 支持 | 支持 |
| 包体安全限制（压缩 <= 64 MB、解压 <= 128 MB、条目 <= 1,024、禁软链接） | 不检查 | 支持 | 支持 |
| `data/manifest.json` 的 `"android"` 字段与 ELF 一致性 | 打包时自动生成 | 支持 | 支持 |
| 模块名与 22 个内置模块冲突检查 | 不检查 | 支持 | 支持 |
| `plugin.json` 元数据与 `lock.json` SHA-256 一致性 | 不检查 | 支持（目录模式 / PR CI） | App 内商店校验目录 SHA-256 |
| 真机 `dlopen` 加载、OpenGL ES 3.2 着色器编译、触控 UI 行为 | **不覆盖** | **不覆盖** | **覆盖（需真机实测）** |

---

## 8. 校验报错速查与自修复表（Agent 排查清单）

若 `pack-obsplugin.py` 或 `scripts/verify_plugin.py` 报错，直接按表定位修复：

| 报错信息 | 根本原因 | 精确修复方式 |
| --- | --- | --- |
| `Binary is not 16 KB page-aligned` | 缺少 16 KB 链接器页对齐参数 | 确保调用了 `obs_android_configure_plugin(target)`，或添加 `-Wl,-z,max-page-size=16384`。 |
| `Missing .note.obs.android.abi section` | 未编入 ABI Note 宏（或未编译该源文件） | 引入 `<obs-android-plugin-abi.h>` 并添加 `OBS_DECLARE_ANDROID_PLUGIN_ABI()`（Tier 1）或先 `#include <QtGlobal>` 再加 `OBS_DECLARE_ANDROID_QT_PLUGIN_ABI()`（Tier 2）。 |
| `Missing required exported symbol 'obs_module_load'`（或 `obs_module_set_pointer` / `obs_module_ver` / `obs_android_plugin_abi_version`） | 缺少 `OBS_DECLARE_MODULE()` 或导出可见性被覆盖 | 确认已编译 `OBS_DECLARE_MODULE()` 与 `OBS_DECLARE_ANDROID_*_PLUGIN_ABI()`，且未破坏 `EXPORT` 属性。 |
| `NDK major mismatch: ELF=rXX, contract=r30` | 使用了不匹配的 NDK 版本 | 将 `CMAKE_TOOLCHAIN_FILE` 切换到 Android NDK r30。 |
| `min_sdk too high` | `ANDROID_PLATFORM` 高于 29 | 传入 `-DANDROID_PLATFORM=android-29`。 |
| `Qt major.minor mismatch` | Qt Android 套件主次版本与宿主 `qt_series` 不符 | 使用与 `hosts/hosts.json` 匹配的 Qt `6.12.x` Android 套件。 |
| `Disallowed DT_NEEDED 'libfoo.so'` | 动态链接了白名单之外的库（或错用静态 STL / 桌面 `libobs.so`） | 将 `libfoo` 改为静态链接（`.a`），传入 `-DANDROID_STL=c++_shared`，并链接 `OBS::libobs`。 |
| `Disallowed Qt private API version 'Qt_6_PRIVATE_API'` / `Disallowed Qt private symbols` | 使用了 Qt 私有头文件（`private/q..._p.h`） | 重构为仅调用公开 Qt6 API。 |
| `Disallowed obs-frontend-api symbol(s)` | 调用了桌面专属或已废弃的 frontend 接口（如 `obs_frontend_add_dock`） | 替换为白名单接口（如 `obs_frontend_add_dock_by_id`），或在 `#ifdef __ANDROID__` 下裁剪。 |
| `Host missing required symbols: <sym> (<lib>)` | 引用了宿主 APK 未导出的符号 | 检索 `obs-plugin-host-symbols.txt`，改用已有符号、自行实现或静态链接。 |
| `Expected exactly [bin/arm64-v8a/<module>.so]` | 包内存在多余 `.so` 或模块名不匹配 | 删除额外 `.so`（改为静态链接），并确保 `--module-name` 与产物文件名一致。 |
| `manifest.json id/version mismatch` | `plugin.json` 与包内 `data/manifest.json` 不一致 | 保持 `plugin.json` 的 `id` 和 `releases[].version` 与 `data/manifest.json` 完全相同。 |

---

## 9. 真机验证与提交到插件目录

### 9.1 真机实测

1. 将 `dist/<module>-<version>-arm64.obsplugin` 发送到 Android 手机（或 `adb push` 到 `/sdcard/Download/`）。
2. 在 OBS for Android 中打开 **工具 → 插件管理器 → 导入插件**（或直接用 OBS for Android 打开该 `.obsplugin` 文件），然后**重启 OBS for Android**。
3. 通过 `adb logcat`（或 App 内日志查看器）确认：
   - 模块正常加载，无缺失符号或初始化报错；
   - 所有 `.effect` / `.shader` 在真机 GPU（OpenGL ES 3.2）上零报错编译通过；
   - 核心功能运行稳定（若启动时崩溃，OBS for Android 会自动触发安全模式恢复）。

### 9.2 提交到 `Keee7/OBS-for-Android-Plugins`

1. 将 `.obsplugin` 上传至你插件仓库的公开 GitHub Release。
2. 在本仓库新建 `plugins/<module>/plugin.json`（严格符合 [`schemas/plugin.schema.json`](../schemas/plugin.schema.json)），同时填写 `zh` 与 `en` 文案，并如实标注 `verification.status`（真机测通填 `verified_device`，仅静态通过填 `static_passed`）。
3. 本地运行验包与索引构建：
   ```bash
   python scripts/verify_plugin.py --check-downloads --force-reverify --update-lock
   python scripts/build_registry.py
   ```
   *（发布 GitHub Release 前，请先用 `python scripts/verify_plugin.py --package dist/<module>-<version>-arm64.obsplugin` 对单个本地包做独立验包，或用 `python scripts/verify_plugin.py --local-dir ./dist` 结合 `plugin.json` 校验——命中本地文件后会无条件执行校验，不会受 `lock.json` 缓存影响。）*
4. 向 [`Keee7/OBS-for-Android-Plugins`](https://github.com/Keee7/OBS-for-Android-Plugins) 发起 Pull Request，详见 [CONTRIBUTING_CN.md](../CONTRIBUTING_CN.md)。

---

## 10. 官方参考移植仓库

AI Agent 在开发或移植前可直接参考以下已通过验证的真实仓库：

- **Pure-C 首选示例仓库（滤镜 + MediaCodec 独立硬编录制）**：
  [`Keee7/obs-source-record-android`](https://github.com/Keee7/obs-source-record-android)
- **Qt UI（Tier 2 / Qt 6.12）首选示例仓库（自定义停靠面板 + 对话框）**：
  [`Keee7/obs-multi-rtmp-android`](https://github.com/Keee7/obs-multi-rtmp-android)
- **最小 Pure-C 滤镜 + GLES `.effect` + `manifest.json`（主仓 SDK 示例）**：
  [`Keee7/OBS-for-Android/examples/android-sample-tint-filter`](https://github.com/Keee7/OBS-for-Android/tree/main/examples/android-sample-tint-filter)
- **Pure-C 转场与滤镜（外层封装 CMake + `OBS::frontend-api`）**：
  [`Keee7/obs-move-transition-android`](https://github.com/Keee7/obs-move-transition-android)
- **Pure-C + 164 个 GLES 3.2 着色器 + 补丁工作流**：
  [`Keee7/obs-shaderfilter-android`](https://github.com/Keee7/obs-shaderfilter-android)
