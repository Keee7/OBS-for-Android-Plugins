import { defineConfig } from 'vite'
import vue from '@vitejs/plugin-vue'
import tailwindcss from '@tailwindcss/vite'
import { readFileSync, existsSync } from 'node:fs'
import { resolve } from 'node:path'

const base = process.env.VITE_BASE || '/'

function getPrerenderRoutes(): string[] {
  const routes = ['/', '/porting']
  const regPath = resolve(__dirname, 'src/data/registry.generated.json')
  if (existsSync(regPath)) {
    const data = JSON.parse(readFileSync(regPath, 'utf-8')) as {
      plugins?: Array<{ module: string }>
    }
    for (const p of data.plugins || []) {
      if (p.module) {
        routes.push(`/plugins/${p.module}`)
      }
    }
  }
  return routes
}

export default defineConfig({
  base,
  plugins: [vue(), tailwindcss()],
  resolve: {
    alias: {
      '@': resolve(__dirname, 'src'),
    },
  },
  ssgOptions: {
    script: 'async',
    formatting: 'minify',
    dirStyle: 'nested',
    includedRoutes() {
      return getPrerenderRoutes()
    },
  },
})
