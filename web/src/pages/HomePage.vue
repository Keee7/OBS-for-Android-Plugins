<script setup lang="ts">
import { computed, ref } from 'vue'
import { useHead } from '@unhead/vue'
import PluginCard from '@/components/PluginCard.vue'
import type { PluginCategory, VerificationStatus } from '@/types/registry'
import {
  CATEGORY_LABELS,
  VERIFICATION_META,
  bestReleaseForHost,
  useStore,
} from '@/composables/useStore'

const { registry, selectedHost, currentHostInfo, t, tr } = useStore()

const query = ref('')
const selectedCategory = ref<PluginCategory | 'all'>('all')
const onlyCompatible = ref(true)
const selectedVerification = ref<VerificationStatus | 'all'>('all')
const sortBy = ref<'updated' | 'name'>('updated')

const categories: Array<PluginCategory | 'all'> = [
  'all',
  'source',
  'filter',
  'transition',
  'audio',
  'output',
  'tool',
  'dock',
]

const filteredPlugins = computed(() => {
  const q = query.value.trim().toLowerCase()
  const list = registry.plugins.filter((p) => {
    if (selectedCategory.value !== 'all' && p.category !== selectedCategory.value) return false
    if (onlyCompatible.value && !bestReleaseForHost(p, selectedHost.value)) return false
    if (selectedVerification.value !== 'all' && p.verification.status !== selectedVerification.value) {
      return false
    }
    if (!q) return true
    const haystack = [
      p.module,
      p.id,
      p.name.zh,
      p.name.en,
      p.summary.zh,
      p.summary.en,
      p.author.upstream,
      p.author.porter,
      ...p.aliases,
      ...p.tags,
    ]
      .join(' ')
      .toLowerCase()
    return haystack.includes(q)
  })

  return [...list].sort((a, b) => {
    if (sortBy.value === 'updated') {
      return b.latest_released_at.localeCompare(a.latest_released_at)
    }
    return a.module.localeCompare(b.module)
  })
})

useHead({
  title: computed(() => tr('OBS for Android 插件目录', 'OBS for Android Plugins')),
  meta: [
    {
      name: 'description',
      content: computed(() =>
        tr(
          'OBS for Android 第三方移植插件静态索引，按宿主版本匹配 .obsplugin。',
          'Static directory of ported third-party OBS for Android plugins.',
        ),
      ),
    },
  ],
})
</script>

<template>
  <main class="mx-auto max-w-5xl px-4 py-6 sm:px-5">
    <!-- Filter & Search Bar -->
    <section class="space-y-3 border-b border-neutral-200 pb-4 dark:border-neutral-800">
      <div class="flex flex-col gap-2 sm:flex-row">
        <input
          v-model="query"
          type="search"
          :placeholder="
            tr(
              '搜索模块名 / 插件名 / 桌面原名 / 标签...',
              'search module, name, upstream alias, tag...',
            )
          "
          class="flex-1 border border-neutral-300 bg-white px-3 py-2 font-mono text-xs text-neutral-900 placeholder:text-neutral-400 focus:border-neutral-900 focus:outline-none dark:border-neutral-700 dark:bg-[#0d1117] dark:text-neutral-100 dark:focus:border-neutral-400 sm:text-sm"
        />

        <div class="flex gap-2 font-mono text-xs sm:text-sm">
          <select
            v-model="selectedVerification"
            class="border border-neutral-300 bg-white px-2.5 py-2 text-neutral-800 focus:border-neutral-900 focus:outline-none dark:border-neutral-700 dark:bg-[#0d1117] dark:text-neutral-200"
          >
            <option value="all">{{ tr('验证: 全部', 'status: all') }}</option>
            <option v-for="(meta, key) in VERIFICATION_META" :key="key" :value="key">
              {{ t(meta.label) }}
            </option>
          </select>

          <select
            v-model="sortBy"
            class="border border-neutral-300 bg-white px-2.5 py-2 text-neutral-800 focus:border-neutral-900 focus:outline-none dark:border-neutral-700 dark:bg-[#0d1117] dark:text-neutral-200"
          >
            <option value="updated">{{ tr('排序: 更新时间', 'sort: updated') }}</option>
            <option value="name">{{ tr('排序: 模块名', 'sort: module') }}</option>
          </select>
        </div>
      </div>

      <div class="flex flex-wrap items-center justify-between gap-2.5 text-xs sm:text-sm">
        <div class="flex flex-wrap items-center gap-x-3.5 gap-y-1 font-mono">
          <button
            v-for="cat in categories"
            :key="cat"
            type="button"
            @click="selectedCategory = cat"
            class="transition-colors"
            :class="
              selectedCategory === cat
                ? 'font-semibold text-neutral-900 underline underline-offset-4 dark:text-white'
                : 'text-neutral-500 hover:text-neutral-900 dark:text-neutral-400 dark:hover:text-neutral-200'
            "
          >
            {{ cat === 'all' ? tr('全部', 'all') : t(CATEGORY_LABELS[cat]) }}
          </button>
        </div>

        <label class="inline-flex cursor-pointer items-center gap-2 font-mono text-neutral-600 dark:text-neutral-400">
          <input
            v-model="onlyCompatible"
            type="checkbox"
            class="h-4 w-4 accent-neutral-900 dark:accent-neutral-200"
          />
          <span>{{ tr(`仅兼容 ${selectedHost}`, `compat:${selectedHost} only`) }}</span>
        </label>
      </div>
    </section>

    <!-- Status Line -->
    <div
      class="flex flex-wrap items-center justify-between gap-2 border-b border-neutral-200 py-2 font-mono text-xs text-neutral-500 dark:border-neutral-800 dark:text-neutral-400"
    >
      <span>
        {{ filteredPlugins.length }} {{ tr('个结果', 'results') }} · host={{ currentHostInfo.version }}
        (arm64-v8a / abi={{ currentHostInfo.abi_version }} / qt={{ currentHostInfo.qt_series }}.x)
      </span>
      <details class="inline-block">
        <summary class="cursor-pointer hover:text-neutral-900 dark:hover:text-neutral-200">
          {{ tr('查看已内置模块 (22)', 'builtin modules (22)') }}
        </summary>
        <p class="mt-1.5 max-w-2xl text-xs text-neutral-500 dark:text-neutral-400">
          {{ registry.builtin_modules.join(', ') }}
        </p>
      </details>
    </div>

    <!-- Plugin Index Rows -->
    <section v-if="filteredPlugins.length > 0">
      <PluginCard v-for="plugin in filteredPlugins" :key="plugin.module" :plugin="plugin" />
    </section>

    <section v-else class="py-14 text-center font-mono text-sm text-neutral-500 dark:text-neutral-400">
      <p>{{ tr('未找到匹配插件。', 'no matching plugins.') }}</p>
      <div class="mt-4 flex justify-center gap-5">
        <button
          type="button"
          @click="
            () => {
              query = ''
              selectedCategory = 'all'
              selectedVerification = 'all'
              onlyCompatible = false
            }
          "
          class="text-blue-700 hover:underline dark:text-blue-400"
        >
          [{{ tr('重置筛选', 'reset') }}]
        </button>
        <RouterLink to="/porting" class="text-blue-700 hover:underline dark:text-blue-400">
          [{{ tr('查看移植进度', 'porting tracker') }}]
        </RouterLink>
      </div>
    </section>
  </main>
</template>
