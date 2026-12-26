<script setup lang="ts">
import { computed } from 'vue'
import type { PluginEntry } from '@/types/registry'
import {
  CATEGORY_LABELS,
  PROVENANCE_LABELS,
  VERIFICATION_META,
  bestReleaseForHost,
  formatBytes,
  latestRelease,
  useStore,
} from '@/composables/useStore'

const props = defineProps<{
  plugin: PluginEntry
}>()

const { selectedHost, t, tr } = useStore()

const matchedRelease = computed(() => bestReleaseForHost(props.plugin, selectedHost.value))
const displayRelease = computed(() => matchedRelease.value || latestRelease(props.plugin))
const verMeta = computed(() => VERIFICATION_META[props.plugin.verification.status])
</script>

<template>
  <RouterLink
    :to="`/plugins/${plugin.module}`"
    class="group block border-b border-neutral-200 py-3.5 transition-colors hover:bg-neutral-50 dark:border-neutral-800/80 dark:hover:bg-neutral-900/50"
  >
    <div class="flex flex-col gap-1.5 sm:flex-row sm:items-baseline sm:justify-between">
      <div class="flex flex-wrap items-baseline gap-x-2.5 gap-y-0.5">
        <span
          class="font-mono text-sm font-semibold text-blue-700 group-hover:underline dark:text-blue-400"
        >
          {{ plugin.module }}
        </span>
        <span class="text-sm font-medium text-neutral-900 dark:text-neutral-100">
          {{ t(plugin.name) }}
        </span>
        <span v-if="displayRelease" class="font-mono text-xs text-neutral-500 dark:text-neutral-400">
          v{{ displayRelease.version }}
        </span>
        <span
          v-if="plugin.example"
          class="font-mono text-[11px] text-neutral-500 dark:text-neutral-400"
        >
          [demo]
        </span>
      </div>

      <div class="flex flex-wrap items-center gap-x-3 gap-y-1 font-mono text-xs">
        <span
          v-if="matchedRelease"
          class="text-emerald-700 dark:text-emerald-400"
        >
          {{ tr(`兼容 ${selectedHost}`, `compat:${selectedHost}`) }}
        </span>
        <span
          v-else
          class="text-red-700 dark:text-red-400"
        >
          {{ tr(`不兼容 ${selectedHost}`, `incompat:${selectedHost}`) }}
        </span>
        <span :class="verMeta.textClass">
          {{ t(verMeta.label) }}
        </span>
        <span class="text-neutral-500 dark:text-neutral-400">
          {{ displayRelease ? formatBytes(displayRelease.file_size) : '-' }}
        </span>
      </div>
    </div>

    <p class="mt-1 text-xs text-neutral-600 dark:text-neutral-400">
      {{ t(plugin.summary) }}
    </p>

    <div
      class="mt-1.5 flex flex-wrap items-center gap-x-3 gap-y-1 font-mono text-[11px] text-neutral-500 dark:text-neutral-500"
    >
      <span>cat:{{ t(CATEGORY_LABELS[plugin.category]) }}</span>
      <span>{{ tr(`移植:${plugin.author.porter}`, `port:${plugin.author.porter}`) }}</span>
      <span>{{ t(PROVENANCE_LABELS[plugin.provenance]) }}</span>
      <span>{{ plugin.license }}</span>
      <span>{{ plugin.latest_released_at }}</span>
    </div>
  </RouterLink>
</template>
