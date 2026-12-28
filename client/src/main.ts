import { createApp } from 'vue'
import { createPinia } from 'pinia'
import './styles/paper.css'
import './style.css'
import './styles/base.css'
import './styles/layout.css'
import './styles/theme.css'

import './styles/mobile.css'

import App from './App.vue'
import router from './router'
import { useThemeStore } from './components/stores/themeStore'
import { useLocaleStore } from './components/stores/localeStore'
import { i18n } from './i18n'
import { setupTauriOfflineFallback } from './utils/tauriOfflineFallback'
import { setupExternalLinkHandling } from './utils/externalLinks'
import { setupMobileTooltipGuard } from './utils/mobileTooltipGuard'
import './composables/useMobile' // 早期触发 safe-area 兜底检测
import './composables/usePlatform' // 早期同步平台壳类名，供响应式样式复用
import { collectFontWarmupText, ensureAppFontReadyForText } from './utils/fontWarmup'
import { ensureFullAppFontCss, hasAppFontWarmCacheHint, markAppFontWarmCacheHint } from './utils/fontAssets'
import bus from './eventBus'

const pinia = createPinia()
const app = createApp(App)

app.use(pinia)
app.use(i18n)

// Initialize theme store
const themeStore = useThemeStore()
const localeStore = useLocaleStore()
void themeStore
const languageReady = localeStore.initialize()

setupExternalLinkHandling()
setupTauriOfflineFallback()
setupMobileTooltipGuard()

async function bootstrap() {
  const hadWarmCacheHint = hasAppFontWarmCacheHint()
  const fonts = ensureFullAppFontCss({ timeoutMs: hadWarmCacheHint ? 1500 : 3500 })
  const ready = await languageReady
  app.use(router)
  const messages = i18n.global.getLocaleMessage(localeStore.locale) as Record<string, unknown>
  const loginFontText = collectFontWarmupText(
    '2024-2026 1deaaa AIdeaStudio SparkArc', messages.locale, messages.login,
  )
  const fontCssReady = await fonts
  const loginFontReady = fontCssReady
    ? await ensureAppFontReadyForText(loginFontText, {
        fontFamily: 'LXGW WenKai Screen',
        timeoutMs: hadWarmCacheHint ? 1500 : 3500,
        maxChars: 2400,
      })
    : false

  if (hadWarmCacheHint && !loginFontReady) {
    markAppFontWarmCacheHint(false)
  }

  app.mount('#app')
  if (!ready) bus.emit('toast',{type:'error',message:i18n.global.t('loadingArt.languageFailed')})
}

void bootstrap()
