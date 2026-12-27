<script setup lang="ts">
import { computed, ref } from 'vue'
import { useRoute } from 'vue-router'
import { useHead } from '@unhead/vue'
import {
  CATEGORY_LABELS,
  PROVENANCE_LABELS,
  VERIFICATION_META,
  bestReleaseForHost,
  formatBytes,
  latestRelease,
  resolveAssetUrl,
  useStore,
} from '@/composables/useStore'

const route = useRoute()
const { registry, selectedHost, t, tr } = useStore()

const plugin = computed(() =>
  registry.plugins.find((p) => p.module === String(route.params.module || '')),
)

const matchedRelease = computed(() =>
  plugin.value ? bestReleaseForHost(plugin.value, selectedHost.value) : null,
)
const fallbackRelease = computed(() => (plugin.value ? latestRelease(plugin.value) : null))
const activeRelease = computed(() => matchedRelease.value || fallbackRelease.value)

const copiedSha = ref(false)
const copySha = async (sha: string) => {
  if (!sha || typeof navigator === 'undefined' || !navigator.clipboard) return
  try {
    await navigator.clipboard.writeText(sha)
    copiedSha.value = true
    window.setTimeout(() => {
      copiedSha.value = false
    }, 1500)
  } catch {
    // Ignore clipboard failure
  }
}

useHead({
  title: computed(() =>
    plugin.value
      ? `${plugin.value.module} — OBS for Android Plugins`
      : '404 — OBS for Android Plugins',
  ),
  meta: [
    {
      name: 'description',
      content: computed(() => (plugin.value ? t(plugin.value.summary) : '')),
    },
  ],
})
</script>

<template>
  <main class="mx-auto max-w-5xl px-4 py-6 sm:px-5">
    <div class="mb-4 font-mono text-xs sm:text-sm">
      <RouterLink to="/" class="text-neutral-500 hover:text-neutral-900 dark:text-neutral-400 dark:hover:text-neutral-100">
        ← {{ tr('返回目录', 'index') }}
      </RouterLink>
    </div>

    <div v-if="!plugin" class="border-t border-neutral-200 py-12 font-mono text-sm dark:border-neutral-800">
      404: {{ tr('插件不存在', 'plugin not found') }}
    </div>

    <template v-else>
      <!-- Header -->
      <section class="border-b border-neutral-200 pb-6 dark:border-neutral-800">
        <div
          v-if="plugin.example"
          class="mb-4 border-l-2 border-neutral-400 pl-3 font-mono text-sm text-neutral-600 dark:border-neutral-600 dark:text-neutral-400"
        >
          {{
            tr(
              'DEMO: 预置示例条目，正式发布前删除即可。',
              'DEMO: placeholder entry.',
            )
          }}
        </div>

        <div class="flex flex-col gap-5 md:flex-row md:items-start md:justify-between">
          <div>
            <div class="flex flex-wrap items-baseline gap-2.5">
              <h1 class="font-mono text-xl font-bold text-neutral-900 dark:text-white">
                {{ plugin.module }}
              </h1>
              <span v-if="activeRelease" class="font-mono text-xs text-neutral-500 sm:text-sm">
                v{{ activeRelease.version }}
              </span>
            </div>
            <p class="mt-0.5 text-base font-medium text-neutral-800 dark:text-neutral-200">
              {{ t(plugin.name) }}
            </p>
            <p v-if="plugin.aliases.length" class="mt-0.5 font-mono text-xs text-neutral-500">
              alias: {{ plugin.aliases.join(', ') }}
            </p>

            <div class="mt-2.5 flex flex-wrap items-center gap-x-3 gap-y-1 font-mono text-xs sm:text-sm">
              <span v-if="matchedRelease" class="text-emerald-700 dark:text-emerald-400">
                [{{ tr(`兼容 OBS for Android ${selectedHost}`, `compat: OBS for Android ${selectedHost}`) }}]
              </span>
              <span v-else class="text-red-700 dark:text-red-400">
                [{{ tr(`不兼容 OBS for Android ${selectedHost}`, `incompat: OBS for Android ${selectedHost}`) }}]
              </span>
              <span :class="VERIFICATION_META[plugin.verification.status].textClass">
                [{{ t(VERIFICATION_META[plugin.verification.status].label) }}]
              </span>
              <span class="text-neutral-600 dark:text-neutral-400">
                [{{ tr(`移植: ${plugin.author.porter}`, `port:${plugin.author.porter}`) }}]
              </span>
              <span class="text-neutral-500">
                [{{ t(CATEGORY_LABELS[plugin.category]) }}]
              </span>
            </div>
          </div>

          <!-- Download Block -->
          <div class="flex shrink-0 flex-col gap-2 md:items-end">
            <template v-if="matchedRelease && !matchedRelease.suspended">
              <a
                :href="matchedRelease.download_urls[0]"
                target="_blank"
                rel="noopener"
                class="inline-flex items-center justify-center border border-neutral-900 bg-neutral-900 px-5 py-2.5 font-mono text-sm font-semibold text-white transition-colors hover:bg-neutral-700 dark:border-neutral-200 dark:bg-neutral-100 dark:text-neutral-950 dark:hover:bg-neutral-300"
              >
                {{ tr(`下载 .obsplugin (v${matchedRelease.version})`, `download .obsplugin (v${matchedRelease.version})`) }}
              </a>
              <div class="flex items-center gap-3.5 font-mono text-xs text-neutral-500 dark:text-neutral-400">
                <span>{{ formatBytes(matchedRelease.file_size) }}</span>
                <span>{{ matchedRelease.arch }}</span>
                <button
                  v-if="matchedRelease.package_sha256"
                  type="button"
                  @click="copySha(matchedRelease.package_sha256)"
                  class="text-blue-700 hover:underline dark:text-blue-400"
                >
                  {{ copiedSha ? tr('已复制 sha256', 'copied') : 'sha256' }}
                </button>
              </div>
              <div v-if="matchedRelease.download_urls.length > 1" class="flex gap-3.5 font-mono text-xs">
                <a
                  v-for="(mirrorUrl, idx) in matchedRelease.download_urls.slice(1)"
                  :key="mirrorUrl"
                  :href="mirrorUrl"
                  target="_blank"
                  rel="noopener"
                  class="text-blue-700 hover:underline dark:text-blue-400"
                >
                  mirror#{{ idx + 1 }}
                </a>
              </div>
            </template>

            <div
              v-else-if="activeRelease?.suspended"
              class="border border-red-500/50 px-3.5 py-2.5 font-mono text-sm text-red-700 dark:text-red-400"
            >
              SUSPENDED: {{ activeRelease.suspend_reason || tr('完整性校验异常，已暂停下载。', 'integrity drift detected.') }}
            </div>

            <div
              v-else
              class="border border-amber-500/50 px-3.5 py-2.5 font-mono text-sm text-amber-700 dark:text-amber-400"
            >
              {{
                activeRelease?.incompatibilities?.[selectedHost] ||
                tr(`无适配 OBS for Android ${selectedHost} 的版本`, `no build for OBS for Android ${selectedHost}`)
              }}
            </div>
          </div>
        </div>

        <p class="mt-4 font-mono text-xs text-neutral-500 dark:text-neutral-400 sm:text-sm">
          {{
            tr(
              '安装方式：① 直接点击 .obsplugin 文件由 OBS for Android 打开导入；② 在 OBS for Android「工具 → 插件管理器 → 导入插件」中选择该文件。导入后重启 OBS for Android 生效。',
              'install: (1) open the .obsplugin file with OBS for Android directly, or (2) import via Tools -> Plugin Manager -> Import Plugin in OBS for Android. Restart OBS for Android to apply.',
            )
          }}
        </p>
      </section>

      <!-- Two-Column Technical Body -->
      <div class="mt-6 grid grid-cols-1 gap-8 md:grid-cols-3">
        <div class="space-y-6 md:col-span-2">
          <section>
            <h2 class="font-mono text-xs font-semibold uppercase tracking-wider text-neutral-500">
              {{ tr('说明', 'description') }}
            </h2>
            <p class="mt-2 whitespace-pre-line text-sm leading-relaxed text-neutral-800 dark:text-neutral-200 sm:text-[15px]">
              {{ t(plugin.description) }}
            </p>
          </section>

          <section v-if="plugin.media.length > 0" class="border-t border-neutral-200 pt-6 dark:border-neutral-800">
            <h2 class="font-mono text-xs font-semibold uppercase tracking-wider text-neutral-500">
              {{ tr('媒体', 'media') }}
            </h2>
            <div class="mt-3 space-y-4">
              <figure v-for="item in plugin.media" :key="item.src" class="border border-neutral-200 dark:border-neutral-800">
                <img
                  v-if="item.type === 'image'"
                  :src="resolveAssetUrl(item.src)"
                  :alt="t(item.caption)"
                  class="w-full"
                  loading="lazy"
                />
                <video
                  v-else
                  :src="resolveAssetUrl(item.src)"
                  controls
                  muted
                  playsinline
                  class="w-full"
                />
                <figcaption class="border-t border-neutral-200 px-3.5 py-2 font-mono text-xs text-neutral-500 dark:border-neutral-800">
                  {{ t(item.caption) }}
                </figcaption>
              </figure>
            </div>
          </section>

          <section
            v-if="plugin.desktop_differences"
            class="border-t border-neutral-200 pt-6 dark:border-neutral-800"
          >
            <h2 class="font-mono text-xs font-semibold uppercase tracking-wider text-neutral-500">
              {{ tr('与桌面版差异', 'desktop differences') }}
            </h2>
            <p class="mt-2 whitespace-pre-line text-sm leading-relaxed text-neutral-800 dark:text-neutral-200 sm:text-[15px]">
              {{ t(plugin.desktop_differences) }}
            </p>
          </section>

          <section
            v-if="plugin.usage_guide"
            class="border-t border-neutral-200 pt-6 dark:border-neutral-800"
          >
            <h2 class="font-mono text-xs font-semibold uppercase tracking-wider text-neutral-500">
              {{ tr('使用方式', 'usage') }}
            </h2>
            <p class="mt-2 whitespace-pre-line text-sm leading-relaxed text-neutral-800 dark:text-neutral-200 sm:text-[15px]">
              {{ t(plugin.usage_guide) }}
            </p>
          </section>

          <section class="border-t border-neutral-200 pt-6 dark:border-neutral-800">
            <h2 class="font-mono text-xs font-semibold uppercase tracking-wider text-neutral-500">
              {{ tr('版本历史', 'releases') }}
            </h2>
            <div class="mt-3 divide-y divide-neutral-200 border-t border-b border-neutral-200 dark:divide-neutral-800 dark:border-neutral-800">
              <div v-for="rel in plugin.releases" :key="rel.version" class="py-3.5">
                <div class="flex flex-wrap items-center justify-between gap-2 font-mono text-sm">
                  <div class="flex flex-wrap items-center gap-2.5">
                    <span class="font-semibold text-neutral-900 dark:text-neutral-100">v{{ rel.version }}</span>
                    <span class="text-neutral-500">{{ rel.released_at }}</span>
                    <span v-if="rel.suspended" class="text-red-700 dark:text-red-400">[suspended]</span>
                    <span v-else class="text-neutral-500">
                      [OBS for Android: {{ rel.compatible_hosts.join(',') || 'none' }}]
                    </span>
                  </div>
                  <a
                    v-if="!rel.suspended"
                    :href="rel.download_urls[0]"
                    target="_blank"
                    rel="noopener"
                    class="text-blue-700 hover:underline dark:text-blue-400"
                  >
                    {{ tr('下载', 'get') }} ({{ formatBytes(rel.file_size) }})
                  </a>
                </div>
                <p v-if="rel.changelog" class="mt-1.5 text-sm text-neutral-600 dark:text-neutral-400">
                  {{ t(rel.changelog) }}
                </p>
              </div>
            </div>
          </section>
        </div>

        <!-- Right Metadata Sidebar -->
        <aside class="space-y-4 font-mono text-xs sm:text-sm">
          <section class="border border-neutral-200 p-4 dark:border-neutral-800">
            <h2 class="text-xs font-semibold uppercase tracking-wider text-neutral-500">
              {{ tr('元信息', 'metadata') }}
            </h2>
            <dl class="mt-3 space-y-2.5">
              <div class="flex justify-between gap-2">
                <dt class="text-neutral-500">{{ tr('验证', 'verify') }}</dt>
                <dd :class="VERIFICATION_META[plugin.verification.status].textClass">
                  {{ t(VERIFICATION_META[plugin.verification.status].label) }}
                </dd>
              </div>
              <div v-if="plugin.verification.tested_obs_version" class="flex justify-between gap-2">
                <dt class="text-neutral-500">{{ tr('实测宿主', 'tested') }}</dt>
                <dd>OBS for Android {{ plugin.verification.tested_obs_version }}</dd>
              </div>
              <div v-if="plugin.verification.tested_device" class="flex justify-between gap-2">
                <dt class="text-neutral-500">{{ tr('设备', 'device') }}</dt>
                <dd class="text-right">{{ plugin.verification.tested_device }}</dd>
              </div>
              <div class="flex justify-between gap-2">
                <dt class="text-neutral-500">{{ tr('移植来源', 'port') }}</dt>
                <dd>{{ plugin.author.porter }}</dd>
              </div>
              <div class="flex justify-between gap-2">
                <dt class="text-neutral-500">{{ tr('构建方式', 'build') }}</dt>
                <dd>{{ t(PROVENANCE_LABELS[plugin.provenance]) }}</dd>
              </div>
              <div class="flex justify-between gap-2">
                <dt class="text-neutral-500">{{ tr('协议', 'license') }}</dt>
                <dd>{{ plugin.license }}</dd>
              </div>
              <div class="flex justify-between gap-2">
                <dt class="text-neutral-500">{{ tr('上游', 'upstream') }}</dt>
                <dd class="text-right">{{ plugin.author.upstream }}</dd>
              </div>
            </dl>

            <div class="mt-4 flex flex-col gap-2 border-t border-neutral-200 pt-3.5 dark:border-neutral-800">
              <a
                :href="plugin.urls.port"
                target="_blank"
                rel="noopener"
                class="text-blue-700 hover:underline dark:text-blue-400"
              >
                repo(android) ↗
              </a>
              <a
                v-if="plugin.urls.upstream"
                :href="plugin.urls.upstream"
                target="_blank"
                rel="noopener"
                class="text-blue-700 hover:underline dark:text-blue-400"
              >
                repo(upstream) ↗
              </a>
              <a
                v-if="plugin.urls.issues"
                :href="plugin.urls.issues"
                target="_blank"
                rel="noopener"
                class="text-blue-700 hover:underline dark:text-blue-400"
              >
                issues ↗
              </a>
            </div>
          </section>

          <p
            v-if="plugin.permissions_note"
            class="border border-neutral-200 p-4 font-sans text-sm text-neutral-600 dark:border-neutral-800 dark:text-neutral-400"
          >
            {{ t(plugin.permissions_note) }}
          </p>

          <details
            v-if="activeRelease"
            class="border border-neutral-200 p-4 dark:border-neutral-800"
          >
            <summary class="cursor-pointer font-semibold text-neutral-700 dark:text-neutral-300">
              {{ tr('ABI / SHA-256 详情', 'abi / sha256') }}
            </summary>
            <dl class="mt-3 space-y-2.5 break-all text-xs text-neutral-500">
              <div>
                <dt>id</dt>
                <dd class="text-neutral-800 dark:text-neutral-200">{{ plugin.id }}</dd>
              </div>
              <div>
                <dt>abi</dt>
                <dd class="text-neutral-800 dark:text-neutral-200">
                  {{ activeRelease.arch }} / {{ activeRelease.tier }} / abi={{ activeRelease.abi_version }} / ndk=r{{ activeRelease.ndk_major }} / minSdk={{ activeRelease.min_sdk }}
                  <span v-if="activeRelease.qt_version"> / qt={{ activeRelease.qt_version }}</span>
                </dd>
              </div>
              <div>
                <dt>package_sha256</dt>
                <dd class="text-neutral-800 dark:text-neutral-200">{{ activeRelease.package_sha256 }}</dd>
              </div>
              <div>
                <dt>binary_sha256</dt>
                <dd class="text-neutral-800 dark:text-neutral-200">{{ activeRelease.binary_sha256 }}</dd>
              </div>
              <div v-if="activeRelease.last_integrity_check_at">
                <dt>integrity_check</dt>
                <dd class="text-neutral-800 dark:text-neutral-200">
                  {{ activeRelease.last_integrity_check_at }}
                </dd>
              </div>
            </dl>
          </details>

          <p class="font-sans text-xs text-neutral-500">
            {{
              tr(
                '提示：原生 .so 插件与 OBS for Android 共享应用权限，请核对源码与 SHA-256 后再安装。',
                'note: native .so plugins run in-process with OBS for Android permissions; verify source & SHA-256.',
              )
            }}
          </p>
        </aside>
      </div>
    </template>
  </main>
</template>
