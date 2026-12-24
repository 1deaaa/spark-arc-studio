import { computed, watchEffect } from 'vue';
import { getDerivedColors } from './tokens';
import { FONT_PRESET_STACKS, applyAppFontCssVars, normalizeUserFontFamily } from './fontStacks';
export const usePaperTheme = (themeStore) => {
  const isDark = computed(
    () => themeStore.themeMode === 'dark' || (themeStore.themeMode === 'system' && themeStore.prefersDark),
  );

  const colors = computed(() => {
    const primaryOverride = (isDark.value ? themeStore.primaryColorDark : themeStore.primaryColorLight || '')
      .toString()
      .trim();
    return getDerivedColors(isDark.value, primaryOverride);
  });
  watchEffect(() => {
    const body = document.body;
    const c = colors.value;

    // 字体：优先使用用户自定义字体；否则使用预设 key；都没有则让 theme.css 接管
    const customFont = normalizeUserFontFamily(themeStore.fontFamily);
    const preset = FONT_PRESET_STACKS[themeStore.fontKey] || '';
    const fontStack = customFont || preset;
    applyAppFontCssVars(body.style, fontStack);

    // 核心：将变量设置在 body 上，以覆盖 theme.css 中 body.light-mode/body.dark-mode 的定义
    body.style.setProperty('--spark-primary', c.primary);
    body.style.setProperty('--spark-primary-dim', c.primaryHover); // 对应 CSS 中的 dim
    body.style.setProperty('--spark-primary-glow', c.primaryGlow);
    body.style.setProperty('--spark-primary-container', c.primaryContainer);
    body.style.setProperty('--spark-border', c.border);
    body.style.setProperty('--spark-bg', c.body);

    // 同时也同步文字颜色，防止在极端自定义主色下出现对比度问题
    body.style.setProperty('--spark-text', c.text);
    body.style.setProperty('--spark-text-muted', c.textMuted);
    body.style.setProperty('--spark-text-inverse', c.textInverse);
    body.style.setProperty('--spark-panel-bg', c.panel);
    body.style.setProperty('--spark-text', c.text);
    body.style.setProperty('--spark-text-muted', c.textMuted);
    body.style.setProperty('--spark-border', c.border);

    // 状态颜色同步
    body.style.setProperty('--spark-success', c.success);
    body.style.setProperty('--spark-warning', c.warning);
    body.style.setProperty('--spark-danger', c.danger);
    body.style.setProperty('--spark-info', c.info);

    // 节点颜色同步：直接引用 CSS 中定义的动态变量，不再在 JS 中重复计算旋转
    body.style.setProperty('--node-dialogue', 'var(--spark-primary)');
    body.style.setProperty('--node-option', 'var(--spark-success)');
    body.style.setProperty('--node-action', 'var(--spark-warning)');
    body.style.setProperty('--node-jump', 'var(--spark-accent)');
    body.style.setProperty('--node-border-selected', 'var(--spark-primary)');

    // 同步亮暗类名，确保基于类名的 CSS 选择器依然有效
    if (isDark.value) {
      document.body.classList.add('dark-mode');
      document.body.classList.remove('light-mode');
    } else {
      document.body.classList.add('light-mode');
      document.body.classList.remove('dark-mode');
    }
    document.documentElement.classList.toggle('dark', isDark.value);
    body.style.colorScheme = isDark.value ? 'dark' : 'light';
    body.style.setProperty('--paper-action', c.primarySuppl);
  });
};
