import { ViteSSG } from 'vite-ssg'
import App from './App.vue'
import HomePage from './pages/HomePage.vue'
import PluginDetailPage from './pages/PluginDetailPage.vue'
import WishlistPage from './pages/WishlistPage.vue'
import { initClientPreferences } from './composables/useStore'
import './style.css'

const routes = [
  { path: '/', component: HomePage },
  { path: '/porting', component: WishlistPage },
  { path: '/plugins/:module', component: PluginDetailPage },
  { path: '/:pathMatch(.*)*', redirect: '/' },
]

export const createApp = ViteSSG(
  App,
  {
    routes,
    base: import.meta.env.BASE_URL,
    scrollBehavior() {
      return { top: 0 }
    },
  },
  ({ isClient }) => {
    if (isClient) {
      initClientPreferences()
    }
  },
)
