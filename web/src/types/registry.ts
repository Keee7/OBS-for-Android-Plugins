export type Lang = 'zh' | 'en'

export interface LocalizedText {
  zh: string
  en: string
}

export type PluginCategory =
  | 'source'
  | 'audio'
  | 'filter'
  | 'transition'
  | 'output'
  | 'tool'
  | 'dock'

export type Provenance = 'source_port' | 'ci_source_build' | 'community_binary'

export type VerificationStatus =
  | 'verified_device'
  | 'static_passed'
  | 'partial'
  | 'broken'
  | 'unverified'

export type WishlistStatus =
  | 'ported'
  | 'in_progress'
  | 'planned'
  | 'seeking_maintainer'
  | 'unsupported'

export interface HostBaseline {
  version: string
  label: LocalizedText
  obs_upstream: string
  release_date: string
  release_url: string
  arch: string
  abi_version: number
  ndk_major: number
  min_sdk: number
  qt_version: string
  qt_series: string
  supported: boolean
}

export interface PluginMediaItem {
  type: 'image' | 'video'
  src: string
  caption: LocalizedText
}

export interface PluginVerification {
  status: VerificationStatus
  tested_obs_version?: string
  tested_android?: string
  tested_device?: string
  verified_at?: string
  notes?: LocalizedText
}

export interface PluginRelease {
  version: string
  released_at: string
  changelog?: LocalizedText
  download_urls: string[]
  suspended: boolean
  suspend_reason?: string
  tier: 'pure-c' | 'qt-ui'
  abi_version: number
  ndk_major: number
  min_sdk: number
  qt_version: string
  arch: string
  file_size: number
  package_sha256: string
  binary_sha256: string
  compatible_hosts: string[]
  incompatibilities: Record<string, string>
  verified_at: string
  last_integrity_check_at: string
}

export interface PluginEntry {
  module: string
  id: string
  example: boolean
  featured: boolean
  name: LocalizedText
  aliases: string[]
  summary: LocalizedText
  description: LocalizedText
  category: PluginCategory
  tags: string[]
  provenance: Provenance
  license: string
  author: {
    upstream: string
    porter: string
    porter_url?: string
  }
  urls: {
    upstream?: string
    port: string
    docs?: string
    issues?: string
  }
  icon: string
  media: PluginMediaItem[]
  desktop_differences?: LocalizedText
  usage_guide?: LocalizedText
  permissions_note?: LocalizedText
  verification: PluginVerification
  latest_released_at: string
  releases: PluginRelease[]
}

export interface WishlistItem {
  slug: string
  name: LocalizedText
  summary: LocalizedText
  category: PluginCategory
  status: WishlistStatus
  expected_tier?: 'pure-c' | 'qt-ui' | 'unknown'
  upstream_url: string
  issue_url?: string
  ported_module?: string
  maintainer?: string
  votes?: number
  reason?: LocalizedText
}

export interface PluginRegistry {
  schema_version: number
  generated_at: string
  default_host: string
  builtin_modules: string[]
  hosts: HostBaseline[]
  plugins: PluginEntry[]
  wishlist: {
    schema_version: number
    updated_at: string
    items: WishlistItem[]
  }
}
