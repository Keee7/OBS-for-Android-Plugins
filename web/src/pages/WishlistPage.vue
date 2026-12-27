<script setup lang="ts">
import { computed, ref } from 'vue'
import { useHead } from '@unhead/vue'
import type { WishlistStatus } from '@/types/registry'
import { CATEGORY_LABELS, WISHLIST_STATUS_META, useStore } from '@/composables/useStore'

const { registry, t, tr } = useStore()

const statusFilter = ref<WishlistStatus | 'all'>('all')
const query = ref('')

const statuses: Array<WishlistStatus | 'all'> = [
  'all',
  'ported',
  'in_progress',
  'planned',
  'seeking_maintainer',
  'unsupported',
]

const items = computed(() => {
  const q = query.value.trim().toLowerCase()
  return registry.wishlist.items
    .filter((item) => {
      if (statusFilter.value !== 'all' && item.status !== statusFilter.value) return false
      if (!q) return true
      return [item.slug, item.name.zh, item.name.en, item.summary.zh, item.summary.en]
        .join(' ')
        .toLowerCase()
        .includes(q)
    })
    .sort((a, b) => (b.votes || 0) - (a.votes || 0))
})

const counts = computed(() => {
  const map: Record<string, number> = { all: registry.wishlist.items.length }
  for (const item of registry.wishlist.items) {
    map[item.status] = (map[item.status] || 0) + 1
  }
  return map
})

useHead({
  title: computed(() =>
    tr('移植进度 — OBS for Android 插件目录', 'Porting — OBS for Android Plugins'),
  ),
})
</script>

<template>
  <main class="mx-auto max-w-5xl px-4 py-6 sm:px-5">
    <section class="space-y-3 border-b border-neutral-200 pb-4 dark:border-neutral-800">
      <div class="flex flex-wrap items-baseline justify-between gap-2">
        <h1 class="font-mono text-base font-bold text-neutral-900 dark:text-white">
          {{ tr('移植进度追踪', 'porting tracker') }}
        </h1>
        <a
          href="https://github.com/Keee7/OBS-for-Android-Plugins/issues/new?template=port-request.yml"
          target="_blank"
          rel="noopener"
          class="font-mono text-xs text-blue-700 hover:underline dark:text-blue-400 sm:text-sm"
        >
          [+ {{ tr('提交移植需求 / 投票', 'request a port') }}]
        </a>
      </div>

      <div class="flex flex-col gap-2.5 sm:flex-row sm:items-center sm:justify-between">
        <div class="flex flex-wrap gap-x-3.5 gap-y-1 font-mono text-xs sm:text-sm">
          <button
            v-for="st in statuses"
            :key="st"
            type="button"
            @click="statusFilter = st"
            class="transition-colors"
            :class="
              statusFilter === st
                ? 'font-semibold text-neutral-900 underline underline-offset-4 dark:text-white'
                : 'text-neutral-500 hover:text-neutral-900 dark:text-neutral-400 dark:hover:text-neutral-200'
            "
          >
            {{ st === 'all' ? tr('全部', 'all') : t(WISHLIST_STATUS_META[st].label) }}({{ counts[st] || 0 }})
          </button>
        </div>

        <input
          v-model="query"
          type="search"
          :placeholder="tr('筛选...', 'filter...')"
          class="w-full border border-neutral-300 bg-white px-3 py-1.5 font-mono text-sm text-neutral-900 focus:border-neutral-900 focus:outline-none dark:border-neutral-700 dark:bg-[#0d1117] dark:text-neutral-100 sm:w-64"
        />
      </div>
    </section>

    <section class="divide-y divide-neutral-200 dark:divide-neutral-800/80">
      <article v-for="item in items" :key="item.slug" class="py-3.5">
        <div class="flex flex-col gap-1.5 sm:flex-row sm:items-baseline sm:justify-between">
          <div class="flex flex-wrap items-baseline gap-x-2.5 gap-y-0.5">
            <span class="font-mono text-sm font-semibold text-neutral-900 dark:text-neutral-100">
              {{ item.slug }}
            </span>
            <span class="text-sm text-neutral-700 dark:text-neutral-300">
              {{ t(item.name) }}
            </span>
            <span
              class="font-mono text-xs"
              :class="WISHLIST_STATUS_META[item.status].textClass"
            >
              [{{ t(WISHLIST_STATUS_META[item.status].label) }}]
            </span>
          </div>

          <div class="flex items-center gap-3 font-mono text-xs">
            <span v-if="item.expected_tier && item.expected_tier !== 'unknown'" class="text-neutral-500">
              {{ item.expected_tier }}
            </span>
            <span class="text-neutral-500">{{ t(CATEGORY_LABELS[item.category]) }}</span>
            <span v-if="typeof item.votes === 'number'" class="text-neutral-700 dark:text-neutral-300">
              +{{ item.votes }}
            </span>
            <RouterLink
              v-if="item.ported_module"
              :to="`/plugins/${item.ported_module}`"
              class="text-emerald-700 hover:underline dark:text-emerald-400"
            >
              open
            </RouterLink>
            <a
              :href="item.upstream_url"
              target="_blank"
              rel="noopener"
              class="text-blue-700 hover:underline dark:text-blue-400"
            >
              upstream↗
            </a>
          </div>
        </div>

        <p class="mt-1.5 text-sm text-neutral-600 dark:text-neutral-400">
          {{ t(item.summary) }}
        </p>
        <p v-if="item.reason" class="mt-1.5 font-mono text-xs text-neutral-500">
          // {{ t(item.reason) }}
        </p>
      </article>
    </section>
  </main>
</template>
