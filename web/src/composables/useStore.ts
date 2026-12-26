import { computed, ref } from 'vue'
import rawRegistry from '@/data/registry.generated.json'
import type {
  Lang,
  LocalizedText,
  PluginCategory,
  PluginEntry,
  PluginRegistry,
  PluginRelease,
  Provenance,
  VerificationStatus,
  WishlistStatus,
} from '@/types/registry'

export const registry = rawRegistry as PluginRegistry

const lang = ref<Lang>('zh')
const selectedHost = ref<string>(registry.default_host)
const isDark = ref<boolean>(true)
let initialized = false

export function initClientPreferences(): void {
  if (initialized || typeof window === 'undefined') return
  initialized = true

  const urlLang = new URLSearchParams(window.location.search).get('lang')
  const savedLang = window.localStorage.getItem('obs_plugins_lang')
  if (urlLang === 'zh' || urlLang === 'en') {
    lang.value = urlLang
    window.localStorage.setItem('obs_plugins_lang', urlLang)
  } else if (savedLang === 'zh' || savedLang === 'en') {
    lang.value = savedLang
  } else if (window.navigator.language && !window.navigator.language.toLowerCase().startsWith('zh')) {
    lang.value = 'en'
  }

  const savedHost = window.localStorage.getItem('obs_plugins_host')
  if (savedHost && registry.hosts.some((h) => h.version === savedHost)) {
    selectedHost.value = savedHost
  }

  const savedTheme = window.localStorage.getItem('obs_plugins_theme')
  if (savedTheme === 'light' || savedTheme === 'dark') {
    isDark.value = savedTheme === 'dark'
  } else {
    isDark.value = window.matchMedia('(prefers-color-scheme: dark)').matches
  }
  applyThemeClass()
}

function applyThemeClass(): void {
  if (typeof document === 'undefined') return
  document.documentElement.classList.toggle('dark', isDark.value)
  document.documentElement.lang = lang.value === 'zh' ? 'zh-CN' : 'en'
}

export function useStore() {
  const setLang = (next: Lang) => {
    lang.value = next
    if (typeof window !== 'undefined') {
      window.localStorage.setItem('obs_plugins_lang', next)
      const url = new URL(window.location.href)
      if (url.searchParams.has('lang')) {
        url.searchParams.set('lang', next)
        window.history.replaceState(null, '', url.toString())
      }
    }
    applyThemeClass()
  }

  const toggleLang = () => setLang(lang.value === 'zh' ? 'en' : 'zh')

  const setHost = (version: string) => {
    selectedHost.value = version
    if (typeof window !== 'undefined') {
      window.localStorage.setItem('obs_plugins_host', version)
    }
  }

  const toggleTheme = () => {
    isDark.value = !isDark.value
    if (typeof window !== 'undefined') {
      window.localStorage.setItem('obs_plugins_theme', isDark.value ? 'dark' : 'light')
    }
    applyThemeClass()
  }

  const t = (text: LocalizedText | undefined, fallback = ''): string => {
    if (!text) return fallback
    return text[lang.value] || text.zh || text.en || fallback
  }

  const tr = (zh: string, en: string): string => (lang.value === 'zh' ? zh : en)

  const currentHostInfo = computed(
    () => registry.hosts.find((h) => h.version === selectedHost.value) || registry.hosts[0],
  )

  return {
    registry,
    lang,
    selectedHost,
    currentHostInfo,
    isDark,
    setLang,
    toggleLang,
    setHost,
    toggleTheme,
    t,
    tr,
  }
}

export function resolveAssetUrl(path: string): string {
  if (!path) return ''
  if (path.startsWith('https://') || path.startsWith('http://')) return path
  const base = import.meta.env.BASE_URL || '/'
  return `${base.replace(/\/$/, '')}/${path.replace(/^\//, '')}`
}

export function bestReleaseForHost(plugin: PluginEntry, hostVersion: string): PluginRelease | null {
  return (
    plugin.releases.find((r) => !r.suspended && r.compatible_hosts.includes(hostVersion)) || null
  )
}

export function latestRelease(plugin: PluginEntry): PluginRelease | null {
  return plugin.releases[0] || null
}

export function formatBytes(bytes: number): string {
  if (!bytes || bytes <= 0) return '-'
  if (bytes < 1024) return `${bytes}B`
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)}KB`
  return `${(bytes / (1024 * 1024)).toFixed(2)}MB`
}

export const CATEGORY_LABELS: Record<PluginCategory, LocalizedText> = {
  source: { zh: '视频源', en: 'source' },
  audio: { zh: '音频', en: 'audio' },
  filter: { zh: '滤镜', en: 'filter' },
  transition: { zh: '转场', en: 'transition' },
  output: { zh: '输出', en: 'output' },
  tool: { zh: '工具', en: 'tool' },
  dock: { zh: '面板', en: 'dock' },
}

export const PROVENANCE_LABELS: Record<Provenance, LocalizedText> = {
  source_port: { zh: '源码移植', en: 'source-port' },
  ci_source_build: { zh: 'CI 构建', en: 'ci-build' },
  community_binary: { zh: '社区预编译', en: 'community-bin' },
}

export const VERIFICATION_META: Record<
  VerificationStatus,
  { label: LocalizedText; textClass: string }
> = {
  verified_device: {
    label: { zh: '真机验证', en: 'device-verified' },
    textClass: 'text-emerald-700 dark:text-emerald-400',
  },
  static_passed: {
    label: { zh: '静态通过', en: 'abi-checked' },
    textClass: 'text-sky-700 dark:text-sky-400',
  },
  partial: {
    label: { zh: '部分可用', en: 'partial' },
    textClass: 'text-amber-700 dark:text-amber-400',
  },
  broken: {
    label: { zh: '已失效', en: 'broken' },
    textClass: 'text-red-700 dark:text-red-400',
  },
  unverified: {
    label: { zh: '待验证', en: 'unverified' },
    textClass: 'text-neutral-500 dark:text-neutral-400',
  },
}

export const WISHLIST_STATUS_META: Record<
  WishlistStatus,
  { label: LocalizedText; textClass: string }
> = {
  ported: {
    label: { zh: '已移植', en: 'ported' },
    textClass: 'text-emerald-700 dark:text-emerald-400',
  },
  in_progress: {
    label: { zh: '移植中', en: 'in-progress' },
    textClass: 'text-sky-700 dark:text-sky-400',
  },
  planned: {
    label: { zh: '计划中', en: 'planned' },
    textClass: 'text-neutral-700 dark:text-neutral-300',
  },
  seeking_maintainer: {
    label: { zh: '待认领', en: 'seeking' },
    textClass: 'text-amber-700 dark:text-amber-400',
  },
  unsupported: {
    label: { zh: '不支持', en: 'unsupported' },
    textClass: 'text-neutral-400 dark:text-neutral-500',
  },
}
