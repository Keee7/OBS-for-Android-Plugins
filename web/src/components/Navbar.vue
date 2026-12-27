<script setup lang="ts">
import { useRoute } from 'vue-router'
import { useStore } from '@/composables/useStore'

const route = useRoute()
const { registry, selectedHost, setHost, lang, toggleLang, isDark, toggleTheme, tr } = useStore()

const isDirectory = () => route.path === '/' || route.path.startsWith('/plugins/')
const isPorting = () => route.path.startsWith('/porting')
</script>

<template>
  <header class="border-b border-neutral-200 dark:border-neutral-800">
    <div class="mx-auto flex max-w-5xl flex-wrap items-center justify-between gap-3 px-4 py-3 sm:px-5">
      <div class="flex items-center gap-5">
        <RouterLink
          to="/"
          class="font-mono text-sm font-semibold tracking-tight text-neutral-900 dark:text-neutral-100"
        >
          OBS for Android / Plugins
        </RouterLink>

        <nav class="flex items-center gap-4 text-xs sm:text-sm">
          <RouterLink
            to="/"
            class="transition-colors"
            :class="
              isDirectory()
                ? 'font-semibold text-neutral-900 underline decoration-2 underline-offset-8 dark:text-white'
                : 'text-neutral-500 hover:text-neutral-900 dark:text-neutral-400 dark:hover:text-neutral-200'
            "
          >
            {{ tr('目录', 'index') }}
          </RouterLink>
          <RouterLink
            to="/porting"
            class="transition-colors"
            :class="
              isPorting()
                ? 'font-semibold text-neutral-900 underline decoration-2 underline-offset-8 dark:text-white'
                : 'text-neutral-500 hover:text-neutral-900 dark:text-neutral-400 dark:hover:text-neutral-200'
            "
          >
            {{ tr('移植进度', 'porting') }}
          </RouterLink>
          <a
            href="https://github.com/Keee7/OBS-for-Android-Plugins"
            target="_blank"
            rel="noopener"
            class="text-neutral-500 hover:text-neutral-900 dark:text-neutral-400 dark:hover:text-neutral-200"
          >
            {{ tr('提交 PR', 'submit') }}
          </a>
        </nav>
      </div>

      <div class="flex items-center gap-3 font-mono text-xs sm:text-sm">
        <label class="flex items-center gap-1.5 text-neutral-500 dark:text-neutral-400">
          <span>OBS for Android:</span>
          <select
            :value="selectedHost"
            @change="setHost(($event.target as HTMLSelectElement).value)"
            class="border border-neutral-300 bg-transparent px-2 py-0.5 text-neutral-900 focus:border-neutral-900 focus:outline-none dark:border-neutral-700 dark:bg-[#0d1117] dark:text-neutral-100 dark:focus:border-neutral-400"
          >
            <option v-for="host in registry.hosts" :key="host.version" :value="host.version">
              {{ host.version }}
            </option>
          </select>
        </label>

        <button
          type="button"
          @click="toggleLang"
          class="text-neutral-500 hover:text-neutral-900 dark:text-neutral-400 dark:hover:text-neutral-100"
        >
          [{{ lang === 'zh' ? 'en' : 'zh' }}]
        </button>

        <button
          type="button"
          @click="toggleTheme"
          class="text-neutral-500 hover:text-neutral-900 dark:text-neutral-400 dark:hover:text-neutral-100"
        >
          [{{ isDark ? 'light' : 'dark' }}]
        </button>
      </div>
    </div>
  </header>
</template>
