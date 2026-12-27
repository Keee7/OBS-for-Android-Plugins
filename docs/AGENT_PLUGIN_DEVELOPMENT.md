# OBS for Android Plugin Development Guide (For AI Agents)

**English** · [简体中文](AGENT_PLUGIN_DEVELOPMENT_CN.md)

This document is a **self-contained engineering specification** designed for AI coding agents (Claude Code, Codex, Cursor, Antigravity, GitHub Copilot, etc.) to build new native plugins or port existing desktop OBS Studio plugins to **OBS for Android**, package them as `.obsplugin`, verify full binary/ABI/symbol compatibility, and optionally publish them to the official [OBS for Android Plugins](https://github.com/Keee7/OBS-for-Android-Plugins) directory.

---

## 0. Ready-to-Use User Prompts

Copy and paste one of the prompts below into your AI coding agent:

**Port an existing desktop OBS plugin:**
> Read `https://raw.githubusercontent.com/Keee7/OBS-for-Android-Plugins/main/docs/AGENT_PLUGIN_DEVELOPMENT.md` carefully and follow every rule in it.
> Port `<upstream-github-url>` (version `<tag-or-commit>`) to OBS for Android (`arm64-v8a`).
> First assess feasibility (Pure-C Tier 1 vs Qt UI Tier 2 vs unsupported desktop-only APIs), explain your plan, then implement the Android build/patches, compile with the OBS for Android Plugin SDK, package and statically validate the `.obsplugin` with `pack-obsplugin.py`, and report all checks and desktop differences.

**Create a new OBS for Android plugin from scratch:**
> Read `https://raw.githubusercontent.com/Keee7/OBS-for-Android-Plugins/main/docs/AGENT_PLUGIN_DEVELOPMENT.md` carefully and follow every rule in it.
> Build a new OBS for Android plugin named `<module-name>` that does `<describe feature>`.
> Prefer Pure-C (Tier 1) unless custom Qt widgets/docks are strictly required. Set up CMake, ABI note macros, localized `data/locale/` strings, GLES 3.2-safe `.effect` shaders (if any), compile with the OBS for Android Plugin SDK, and package + verify the `.obsplugin` using `pack-obsplugin.py`.

---

## 1. Non-Negotiable Rules for the Agent

Before writing a single line of code, verify every constraint below:

1. **Never compile against desktop `libobs` headers.**
   OBS for Android adds Android-specific fields to public structs (`obs_source_frame`, `encoder_texture`, etc.). You MUST compile against headers and import libraries from the official **OBS for Android Plugin SDK** (`OBS-Android-plugin-sdk-arm64-v8a.tar.gz`).
2. **Exact target triple & toolchain:**
   - Architecture: `arm64-v8a` (ELF64, little-endian, `ET_DYN`, `EM_AARCH64`)
   - 16 KB ELF page alignment: `PT_LOAD` `p_align >= 16384` (`-Wl,-z,max-page-size=16384`)
   - Android NDK major version: **`r30`** (`ndk_major = 30` — must match host contract)
   - Android API level: **`ANDROID_PLATFORM=android-29`** (`min_sdk <= 29`)
   - C++ STL: **`ANDROID_STL=c++_shared`** (must match host `libc++_shared.so`; static STL is rejected)
   - Plugin ABI version: **`1`** (`SDK 2.0.0`)
   - Always check the latest host baseline in [`hosts/hosts.json`](../hosts/hosts.json) and [`hosts/<version>/android-plugin-abi.json`](../hosts/0.5.0/android-plugin-abi.json) for authoritative numbers.
3. **Exactly ONE `.so` per `.obsplugin` archive:**
   - Archive binary path MUST be `bin/arm64-v8a/<module>.so`.
   - **Never** ship extra `.so` files in `bin/` or `data/`. Statically link all third-party libraries (`.a` or header-only) and hide their symbols (`-Wl,--exclude-libs,ALL`).
4. **Mandatory ELF ABI Note & 4 exported symbols:**
   - The `.so` MUST include section `.note.obs.android.abi` (created by `OBS_DECLARE_ANDROID_PLUGIN_ABI()` or `OBS_DECLARE_ANDROID_QT_PLUGIN_ABI()`).
   - Required dynamic exports: `obs_module_load`, `obs_module_set_pointer`, `obs_module_ver`, `obs_android_plugin_abi_version`.
5. **Module naming & built-in conflict check:**
   - `module` MUST match `^[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}$` (no dots).
   - `module` MUST NOT collide with any built-in module in [`hosts/hosts.json`](../hosts/hosts.json):
     `android-audio`, `android-browser`, `android-camera`, `android-capture`, `android-mediacodec`, `android-ndi`, `android-screen`, `frontend-tools`, `image-source`, `libobslua`, `nikon-source`, `obs-encode-sink`, `obs-ffmpeg`, `obs-filters`, `obs-libfdk`, `obs-outputs`, `obs-transitions`, `obs-webrtc`, `obs-websocket`, `obs-x264`, `rtmp-services`, `text-freetype2`.
6. **Do not claim static verification passed until BOTH `pack-obsplugin.py` and `scripts/verify_plugin.py --package` print `PASS`.**
   Remember that static verification catches binary/ABI/symbol/archive issues, while real-device runtime loading and OpenGL ES 3.2 GPU shader compilation still require on-device testing (see Section 7.4 for the exact scope of each validator).

---

## 2. Feasibility & Tier Selection (Do This First)

Classify the plugin before touching build scripts:

| Tier | Value | When to Use | Build Dependencies | Compatibility |
| --- | --- | --- | --- | --- |
| **Tier 1: Pure-C** *(Preferred)* | `pure-c` (`1`) | Sources, filters, transitions, outputs, encoders, services, or tools configured via `obs_properties` + pure-C `obs-frontend-api` callbacks | Android NDK r30 + OBS Android Plugin SDK (no Qt needed!) | Survives host Qt minor upgrades (`qt_version = 0` in ELF note) |
| **Tier 2: Qt UI** | `qt-ui` (`2`) | Plugins requiring custom Qt6 widgets, dialogs, docks (`obs_frontend_add_dock_by_id`), or `QAction` tools menu entries | Android NDK r30 + OBS Android Plugin SDK + Qt `6.12.x` (`android_arm64_v8a` + host tools) | Compatible within the same host Qt `major.minor` series (`6.12.x`); public Qt6 APIs only |
| **Unsupported** | — | Plugins whose core functionality relies on desktop OS capture/audio/windowing (WASAPI, DirectShow, DXGI, WGC, X11, Wayland, PipeWire, CoreAudio, ScreenCaptureKit) or Qt private headers (`Qt_6_PRIVATE_API`) | Stop and inform the user early | Do not attempt hacky shims for non-existent OS APIs |

**Agent heuristic when porting:**
- If a desktop plugin has an optional Windows/macOS sub-component (e.g., DirectShow filter inside `move-transition`), exclude that sub-component on Android and document it in `desktop_differences`.
- If a plugin only uses Qt for a simple settings dialog that can be expressed with `obs_properties_*`, consider whether keeping Pure-C (Tier 1) is cleaner and longer-lived.
- For lightweight automation (timers, triggers, simple hotkeys/text updates), note that OBS for Android ships `libobslua` (`Tools → Scripts`), so a `.lua` script may not require compiling native C/C++ at all.

---

## 3. Obtaining the SDK & Toolchain

1. **Download the prebuilt Plugin SDK**:
   - From [OBS for Android Releases](https://github.com/Keee7/OBS-for-Android/releases), download `OBS-Android-plugin-sdk-arm64-v8a.tar.gz` (published starting from `v0.5.0`) and extract it (`tar -xzf OBS-Android-plugin-sdk-arm64-v8a.tar.gz`). It extracts into `android-plugin-sdk/`; point `$OBS_SDK_DIR` to that directory.
   - *(Windows tip: Keep `$OBS_SDK_DIR` and your CMake build directory under short paths, e.g., `C:\work\...`, to avoid Windows `MAX_PATH` errors during CMake `TryCompile`.)*
   - SDK layout:
     ```text
     $OBS_SDK_DIR/
       abi/
         android-plugin-abi.json          # ABI contract & symbol allowlists
         obs-plugin-host-symbols.txt      # Exported host symbols per shared library
       include/
         obs/                             # Android-patched libobs & obs-frontend-api headers
         simde/                           # SIMDe headers for porting x86 SSE/AVX to NEON
       lib/
         arm64-v8a/
           liblibobs.so
           libobs-frontend-api.so
         cmake/OBSAndroidPlugin/
           OBSAndroidPluginConfig.cmake
       tools/
         pack-obsplugin.py                # Static ELF/ABI validator & .obsplugin packager
     ```
2. **Android NDK**:
   - Install Android NDK **r30** (`$ANDROID_NDK_ROOT`). The CMake toolchain file is `$ANDROID_NDK_ROOT/build/cmake/android.toolchain.cmake`.
3. **Qt 6.12 Android Kit (Tier 2 Qt UI plugins only)**:
   - Install Qt matching the host's `qt_series` (currently `6.12.x` for OBS for Android 0.5.0) with both:
     - Android `arm64-v8a` target (`$QT_ANDROID_PREFIX`, e.g., `.../6.12.1/android_arm64_v8a`)
     - Host desktop tools (`$QT_HOST_PATH`, e.g., `.../6.12.1/gcc_64` or `msvc2022_64`) for `moc`, `uic`, and `rcc`.
4. **Build tools**: CMake >= 3.24, Ninja, Python >= 3.10.

---

## 4. Mandatory Source Declarations & CMake Templates

### 4.1 Pure-C Plugin (Tier 1)

> **Canonical Pure-C example repository:** [`Keee7/obs-source-record-android`](https://github.com/Keee7/obs-source-record-android) (real-world Pure-C filter + recording port).

Below is a **complete, minimal, compile-verified Pure-C video filter plugin** (`my-grayscale-filter`) that registers a working `obs_source_info` filter with `obs_properties`, localized strings, and a GLES 3.2-safe `.effect` shader:

**`src/grayscale-filter.c`:**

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

**`data/grayscale.effect`** (GLES 3.2-safe):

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

**`data/locale/en-US.ini`** & **`data/locale/zh-CN.ini`**:

```ini
# data/locale/en-US.ini
GrayscaleFilter="Grayscale Filter"
Intensity="Intensity"

# data/locale/zh-CN.ini
GrayscaleFilter="灰度滤镜"
Intensity="强度"
```

**`CMakeLists.txt` (Tier 1):**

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

*(If your plugin also uses pure-C `obs-frontend-api` callbacks or math functions, add `OBS::frontend-api m` to `target_link_libraries`. For upstream ports, you may keep `OBS_DECLARE_ANDROID_PLUGIN_ABI()` in a separate `android_plugin_abi.c` translation unit as done in `obs-source-record-android`.)*

> `obs_android_configure_plugin(<target>)` validates `ANDROID_ABI=arm64-v8a` and `ANDROID_STL=c++_shared`, sets `PREFIX ""` / `SUFFIX ".so"`, enables PIC and hidden visibility (`C_VISIBILITY_PRESET hidden`, `CXX_VISIBILITY_PRESET hidden`, `VISIBILITY_INLINES_HIDDEN ON`), and adds `-Wl,-z,max-page-size=16384` and `-Wl,--exclude-libs,ALL`.

**Configure & build command (Tier 1):**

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

> **Why `-DCMAKE_FIND_ROOT_PATH="$OBS_SDK_DIR"` is required:** Android NDK's `android.toolchain.cmake` sets `CMAKE_FIND_ROOT_PATH_MODE_PACKAGE` to `ONLY`, so `find_package(OBSAndroidPlugin REQUIRED)` will fail if you only pass `CMAKE_PREFIX_PATH`.

### 4.2 Qt UI Plugin (Tier 2)

> **Canonical Qt UI example repository:** [`Keee7/obs-multi-rtmp-android`](https://github.com/Keee7/obs-multi-rtmp-android) (real-world Qt 6.12 dock + dialogs port).

Add `android-abi-note.cpp` (**`<QtGlobal>` MUST come before `<obs-android-plugin-abi.h>`** so `QT_VERSION` is defined):

```cpp
#include <QtGlobal>
#include <obs-android-plugin-abi.h>

OBS_DECLARE_ANDROID_QT_PLUGIN_ABI()
```

**`CMakeLists.txt` (Tier 2):**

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

> `obs_android_configure_qt_plugin(<target>)` calls `obs_android_configure_plugin`, verifies that `Qt6` major.minor matches the SDK (`6.12.x`), enables `AUTOMOC`/`AUTOUIC`/`AUTORCC`, and links `OBS::libobs`, `OBS::frontend-api`, `Qt6::Core`, `Qt6::Gui`, `Qt6::Widgets`. You may additionally link `Qt6::Network`, `Qt6::Svg`, or `Qt6::Xml` if needed.

**Configure & build command (Tier 2):**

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

### 4.3 Porting Pattern for Existing Upstream Repos

Two clean patterns are used in official ports:
- **Wrapper CMake repo** (like `obs-move-transition-android`, `obs-multi-rtmp-android`, `obs-source-record-android`): Keep a thin Android repo with `CMakeLists.txt`, `android_plugin_abi.c` (or `android-abi-note.cpp`), and `upstream.json`, pointing `-DUPSTREAM_DIR=./src` at a pinned upstream commit.
- **Patch-based repo** (like `obs-shaderfilter-android`): Keep `android-support.patch` (and e.g. `gles-shaders.patch`) that injects an `if(ANDROID) ... return() endif()` block into upstream `CMakeLists.txt` and `#ifdef __ANDROID__` guards in source files.

---

## 5. ABI, Dynamic Library & Symbol Allowlists

Every `.so` is statically checked against `android-plugin-abi.json` and `obs-plugin-host-symbols.txt`.

### 5.1 Allowed `DT_NEEDED` Shared Libraries

- **Tier 1 (`pure-c`) & Tier 2 (`qt-ui`):**
  `liblibobs.so`, `libobs-frontend-api.so`, `libc++_shared.so`, `libc.so`, `libm.so`, `libdl.so`, `liblog.so`, `libz.so`, `libGLESv2.so`, `libGLESv3.so`, `libEGL.so`, `libandroid.so`, `libmediandk.so`, `libaaudio.so`, `libcamera2ndk.so`, `libjnigraphics.so`, `libnativewindow.so`, `libOpenSLES.so`
- **Tier 2 (`qt-ui`) additional allowed libraries:**
  `libQt6Core_arm64-v8a.so`, `libQt6Gui_arm64-v8a.so`, `libQt6Widgets_arm64-v8a.so`, `libQt6Network_arm64-v8a.so`, `libQt6Svg_arm64-v8a.so`, `libQt6Xml_arm64-v8a.so`

Any other `DT_NEEDED` (e.g., `libcurl.so`, `libssl.so`, `libavcodec.so`, `libQt6Quick_arm64-v8a.so`, `libobs.so`) **will fail validation**. Link third-party dependencies statically into your plugin `.so` instead.

### 5.2 Forbidden Qt Private APIs

- Any ELF version requirement matching `Qt_6_PRIVATE_API` or `*_PRIVATE_API` is forbidden.
- Any undefined symbol containing: `QtAndroidPrivate`, `QObjectPrivate`, `QWidgetPrivate`, `QWindowPrivate`, `QGuiApplicationPrivate`, `QApplicationPrivate`, `QPlatformNativeInterface`, `QPlatformIntegration`.

### 5.3 `obs-frontend-api` Allowlist

- **Pure-C (`Tier 1`)**: Standard non-Qt functions (`obs_frontend_add_event_callback`, `obs_frontend_add_save_callback`, `obs_frontend_add_tools_menu_item`, `obs_frontend_get_current_scene`, `obs_frontend_get_scenes`, `obs_frontend_streaming_*`, `obs_frontend_recording_*`, `obs_frontend_get_profile_config`, etc.). See the full list in [`hosts/0.5.0/android-plugin-abi.json`](../hosts/0.5.0/android-plugin-abi.json).
- **Qt UI (`Tier 2`) additions**:
  - `obs_frontend_add_dock_by_id` *(REQUIRED for docks — do NOT call deprecated `obs_frontend_add_dock`)*
  - `obs_frontend_remove_dock`
  - `obs_frontend_add_tools_menu_qaction`
  - `obs_frontend_get_main_window`
  - `obs_frontend_open_source_properties`, `obs_frontend_open_source_filters`, `obs_frontend_open_source_interaction`, `obs_frontend_open_sceneitem_edit_transform`
  - `obs_frontend_push_ui_translation`, `obs_frontend_pop_ui_translation`

### 5.4 Android-Specific `libobs` Exports

`liblibobs.so` exports these Android helpers (check `$OBS_SDK_DIR/include/obs/` headers for exact signatures):
- `obs_android_host_plugin_abi_version`
- `obs_android_get_java_vm`
- `obs_android_get_app_context`
- `obs_android_storage_open`

### 5.5 Checking Host Symbol Availability Before Debugging Blindly

If you are unsure whether a `libobs`, `obs-frontend-api`, or `Qt6` symbol is exported by the host APK, grep [`hosts/0.5.0/obs-plugin-host-symbols.txt`](../hosts/0.5.0/obs-plugin-host-symbols.txt) (or `$OBS_SDK_DIR/abi/obs-plugin-host-symbols.txt`).

---

## 6. Android-Specific Engineering Pitfalls (Learned from Real Ports)

Check these proactively while writing or porting code:

1. **OpenGL ES 3.2 Shaders (`.effect` / `.shader`)**:
   - OBS for Android renders with **OpenGL ES 3.2** (Adreno / Mali / Immortalis), NOT desktop Direct3D 11 or desktop OpenGL.
   - GLSL ES is strictly typed: never mix `int` and `float` implicitly in arithmetic or comparisons — write `float(i)` or `1.0` explicitly.
   - Never define functions/variables colliding with GLSL ES built-ins (`mod`, `fract`, `dot`, `mix`, `clamp`, `step`, `smoothstep`, `length`, `distance`, `reflect`, `refract`, `sample`, etc.).
   - Follow OBS's standard `.effect` structure (see [`examples/android-sample-tint-filter/data/tint.effect`](https://github.com/Keee7/OBS-for-Android/blob/main/examples/android-sample-tint-filter/data/tint.effect)).
2. **Avoid `os_dlopen("obs")` / `dlsym` hacks**:
   - Desktop plugins sometimes do `os_dlopen("obs")` to resolve helper symbols (e.g., `gs_image_file_*`). On Android the SONAME is **`liblibobs.so`**, and those functions are directly exported by `liblibobs.so`. Under `#ifdef __ANDROID__`, link and call them directly instead of `dlopen`.
3. **Qt Dock & Touch UX (Tier 2)**:
   - Always register docks with `obs_frontend_add_dock_by_id(id, title, widget)`. The Android host owns the `OBSDock` wrapper, tabifies it on phone landscape layouts, and prevents floating windows.
   - Avoid huge hardcoded `setFixedSize(...)` desktop dimensions, hover-only controls, or multi-column dense toolbars; use `QScrollArea` and responsive layouts so touchscreens can use the UI cleanly.
4. **Hardware Encoder (`MediaCodec`) Concurrency**:
   - Mobile SoCs enforce strict limits on concurrent `MediaCodec` encoder instances. For output/recording plugins (like `obs-multi-rtmp` and `source-record`), support reusing the primary streaming encoder or letting users choose software/hardware encoders gracefully.
5. **Android Writable File Paths**:
   - Never hardcode `/tmp`, `~/...`, or desktop paths. Use `obs_module_config_path(...)` for plugin config/state, `obs_module_file(...)` for read-only bundled assets under `data/`, and user-selected Android writable paths (or `obs_android_storage_open`) for user recordings/exports.
6. **x86 SIMD Intrinsics**:
   - If upstream code uses SSE/AVX intrinsics, replace or wrap them using the **SIMDe** headers already included in `$OBS_SDK_DIR/include/simde/`.
7. **Plugin Data & Localization**:
   - Load bundled assets with `obs_module_file("relative/path")` and free the returned pointer with `bfree(...)`.
   - Put UI translations in `data/locale/en-US.ini` and `data/locale/zh-CN.ini`.

---

## 7. Packaging `.obsplugin` & Archive Rules

### 7.1 Required Archive Layout

```text
my-plugin-1.0.0-arm64.obsplugin  (standard ZIP / DEFLATE)
├── bin/
│   └── arm64-v8a/
│       └── my-plugin.so         # Exactly ONE .so matching module name
└── data/
    ├── manifest.json            # Required (updated with "android" block by pack-obsplugin.py)
    ├── locale/
    │   ├── en-US.ini
    │   └── zh-CN.ini
    └── my-effect.effect         # Optional shaders/textures/assets (NO .so files)
```

**Host installer limits:**
- Compressed size <= **64 MB**
- Uncompressed size <= **128 MB**
- Total entries <= **1,024**
- No unsafe paths (no leading `/`, no `..`, no `\`)
- No `.so` files inside `data/`

### 7.2 `data/manifest.json` Template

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

> `pack-obsplugin.py` automatically injects/overwrites the `"android"` object (`arch`, `tier`, `abi_version`, `ndk_major`, `min_sdk`, `binary_sha256`, optional `qt_version`, and optional `porter`).

### 7.3 Packaging & Static Validation Command

Run `pack-obsplugin.py` from the extracted SDK:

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

When `--contract` and `--host-symbols` are omitted, `pack-obsplugin.py` automatically loads `$OBS_SDK_DIR/abi/android-plugin-abi.json` and `$OBS_SDK_DIR/abi/obs-plugin-host-symbols.txt`.

Confirm stdout prints:
```text
PASS: packaged dist/my-plugin-1.0.0-arm64.obsplugin
  module:        my-plugin
  abi:           v1 (pure-c, NDK r30, p_align=16384)
  DT_NEEDED:     ...
  binary SHA256: ...
  pkg    SHA256: ...
```

Then run the registry's standalone verifier against your freshly built archive (never uses `lock.json` caching):

```bash
python scripts/verify_plugin.py --package dist/my-plugin-1.0.0-arm64.obsplugin
```

### 7.4 What Each Validator Checks (Exact Scope)

Do not assume a single tool covers every layer — know the exact boundary between the three validators:

| Check | SDK `pack-obsplugin.py` | Registry `verify_plugin.py --package` / PR CI | Host App `OBSAndroidPluginValidator` + Runtime |
| --- | --- | --- | --- |
| ELF64 / AArch64 / `ET_DYN` / 16 KB `p_align` | Yes | Yes (+ `.so` <= 64 MB) | Yes (+ `.so` <= 64 MB) |
| `.note.obs.android.abi` (ABI, tier, NDK, minSdk, Qt) | Yes (single SDK contract) | Yes (all hosts in `hosts/hosts.json`) | Yes (+ `LIBOBS_API_VER` major <= host) |
| `DT_NEEDED`, `Qt_6_PRIVATE_API`, frontend allowlist, 4 exports, `obs-plugin-host-symbols.txt` | Yes | Yes | Yes |
| Archive caps (<= 64 MB zip, <= 128 MB unpacked, <= 1,024 entries, no symlinks) | No | Yes | Yes |
| `data/manifest.json` `"android"` fields match ELF | Generates `"android"` block | Yes | Yes |
| Module name conflict with `builtin_modules` | No | Yes | Yes |
| `plugin.json` metadata & `lock.json` SHA-256 sync | No | Yes (registry mode / PR CI) | In-app store enforces registry SHA-256 |
| Runtime `dlopen`, OpenGL ES 3.2 GPU shader compile, touch UI | **No** | **No** | **Yes (requires real Android device)** |

---

## 8. Troubleshooting Matrix (For Agent Self-Repair)

If `pack-obsplugin.py` or `scripts/verify_plugin.py` fails, apply the exact fix below:

| Error Message | Root Cause | Exact Fix |
| --- | --- | --- |
| `Binary is not 16 KB page-aligned` | Missing 16 KB linker alignment flag | Ensure `obs_android_configure_plugin(target)` is called, or pass `-Wl,-z,max-page-size=16384`. |
| `Missing .note.obs.android.abi section` | ABI note macro not compiled into the `.so` (or stripped by GC) | Include `<obs-android-plugin-abi.h>` and add `OBS_DECLARE_ANDROID_PLUGIN_ABI()` (Tier 1) or `#include <QtGlobal>` + `OBS_DECLARE_ANDROID_QT_PLUGIN_ABI()` (Tier 2). |
| `Missing required exported symbol 'obs_module_load'` (or `obs_module_set_pointer` / `obs_module_ver` / `obs_android_plugin_abi_version`) | Missing `OBS_DECLARE_MODULE()` or wrong symbol visibility | Include `OBS_DECLARE_MODULE()` and `OBS_DECLARE_ANDROID_*_PLUGIN_ABI()` in compiled sources; verify `EXPORT` visibility isn't overridden. |
| `NDK major mismatch: ELF=rXX, contract=r30` | Built with a different NDK version | Switch `CMAKE_TOOLCHAIN_FILE` to Android NDK r30. |
| `min_sdk too high` | `ANDROID_PLATFORM` > 29 | Pass `-DANDROID_PLATFORM=android-29`. |
| `Qt major.minor mismatch` | Qt Android kit version does not match host `qt_series` | Use Qt `6.12.x` Android kit matching `hosts/hosts.json`. |
| `Disallowed DT_NEEDED 'libfoo.so'` | Linked dynamically against a non-allowlisted library (or wrong STL / `libobs.so`) | Statically link `libfoo.a`, pass `-DANDROID_STL=c++_shared`, and link `OBS::libobs` (not desktop `libobs`). |
| `Disallowed Qt private API version 'Qt_6_PRIVATE_API'` / `Disallowed Qt private symbols` | Used private Qt headers (`private/q..._p.h`) | Refactor to public Qt6 APIs only. |
| `Disallowed obs-frontend-api symbol(s)` | Called a desktop-only or deprecated frontend symbol (e.g., `obs_frontend_add_dock`) | Replace with allowlisted equivalents (e.g., `obs_frontend_add_dock_by_id`) or guard out on `#ifdef __ANDROID__`. |
| `Host missing required symbols: <sym> (<lib>)` | Undefined symbol not exported by host APK | Check `obs-plugin-host-symbols.txt`; implement a fallback or statically link the helper. |
| `Expected exactly [bin/arm64-v8a/<module>.so]` | Extra `.so` inside archive or module name mismatch | Remove extra `.so` files (static-link them instead) and match `--module-name` to target output stem. |
| `manifest.json id/version mismatch` | `plugin.json` differs from archive `data/manifest.json` | Make `plugin.json` `id` and `releases[].version` identical to `data/manifest.json`. |

---

## 9. On-Device Testing & Submitting to the Directory

### 9.1 On-Device Verification

1. Transfer `dist/<module>-<version>-arm64.obsplugin` to an Android device (or `adb push` to `/sdcard/Download/`).
2. In OBS for Android, open **Tools → Plugin Manager → Import Plugin** (or open the `.obsplugin` file directly with OBS for Android), then **restart OBS for Android**.
3. Inspect logs via `adb logcat` (or OBS for Android's log viewer) to confirm:
   - Module loads cleanly without missing symbols.
   - Any `.effect` / `.shader` compiles cleanly on the device GPU (OpenGL ES 3.2).
   - Core features work without crashes (note: OBS for Android has automatic Safe Mode crash recovery if a plugin crashes during startup).

### 9.2 Submitting to `Keee7/OBS-for-Android-Plugins`

1. Upload the `.obsplugin` file to a public GitHub Release in your plugin repository.
2. Create `plugins/<module>/plugin.json` (conforming to [`schemas/plugin.schema.json`](../schemas/plugin.schema.json)) with both `zh` and `en` text fields and an accurate `verification.status` (`verified_device` if tested on device, otherwise `static_passed`).
3. Run:
   ```bash
   python scripts/verify_plugin.py --check-downloads --force-reverify --update-lock
   python scripts/build_registry.py
   ```
   *(Before publishing the GitHub Release, verify the archive standalone with `python scripts/verify_plugin.py --package dist/<module>-<version>-arm64.obsplugin`, or test against `plugin.json` via `python scripts/verify_plugin.py --local-dir ./dist` — matched local files are always verified unconditionally.)*
4. Open a Pull Request to [`Keee7/OBS-for-Android-Plugins`](https://github.com/Keee7/OBS-for-Android-Plugins). See [CONTRIBUTING.md](../CONTRIBUTING.md) for details.

---

## 10. Official Reference Implementations

Inspect these real, verified repositories as templates when building or porting:

- **Canonical Pure-C Reference Port (Filter + MediaCodec Hardware Recording)**:
  [`Keee7/obs-source-record-android`](https://github.com/Keee7/obs-source-record-android)
- **Canonical Tier 2 Qt 6.12 UI Reference Port (Custom Dock + Dialogs)**:
  [`Keee7/obs-multi-rtmp-android`](https://github.com/Keee7/obs-multi-rtmp-android)
- **Minimal Pure-C Filter + GLES `.effect` + `manifest.json` (Upstream SDK Sample)**:
  [`Keee7/OBS-for-Android/examples/android-sample-tint-filter`](https://github.com/Keee7/OBS-for-Android/tree/main/examples/android-sample-tint-filter)
- **Pure-C Transition & Filters (Wrapper CMake + `OBS::frontend-api`)**:
  [`Keee7/obs-move-transition-android`](https://github.com/Keee7/obs-move-transition-android)
- **Pure-C + 164 GLES 3.2 Shaders + Patch Workflow**:
  [`Keee7/obs-shaderfilter-android`](https://github.com/Keee7/obs-shaderfilter-android)
