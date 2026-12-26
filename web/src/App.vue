<script setup lang="ts">
import Navbar from '@/components/Navbar.vue'
import { resolveAssetUrl, useStore } from '@/composables/useStore'

const { registry } = useStore()
</script>

<template>
  <div class="flex min-h-screen flex-col">
    <Navbar />
    <div class="flex-1">
      <RouterView />
    </div>
    <footer class="mt-12 border-t border-neutral-200 py-5 font-mono text-sm text-neutral-500 dark:border-neutral-800">
      <div class="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-2 px-5 sm:px-6">
        <span>OBS for Android / Plugins</span>
        <div class="flex items-center gap-5">
          <a
            :href="resolveAssetUrl('registry.json')"
            target="_blank"
            class="hover:text-neutral-900 dark:hover:text-neutral-200"
          >
            registry.json
          </a>
          <a
            href="https://github.com/Keee7/OBS-for-Android"
            target="_blank"
            rel="noopener"
            class="hover:text-neutral-900 dark:hover:text-neutral-200"
          >
            OBS for Android
          </a>
          <span>{{ registry.generated_at.slice(0, 10) }}</span>
        </div>
      </div>
    </footer>
  </div>
</template>
