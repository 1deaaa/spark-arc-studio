import { palette } from './palette';
/**
 * SparkArc Design Tokens
 * 唯一事实来源：定义基础色值及亮暗模式衍生逻辑
 */

export const tokens = {
  // 核心主色（保留原色）
  primary: {
    dark: '#a0c7ff',
    light: '#335d98',
  },
  // 背景色层级
  bg: {
    dark: {
      main: '#090b10',
      panel: '#151923',
      modal: '#1a1f2c',
    },
    light: {
      main: '#FAF6EE',
      panel: '#ffffff',
      modal: '#ffffff',
    },
  },
  // 状态色
  status: {
    success: '#50fa7b',
    warning: '#f1fa8c',
    danger: '#ff5555',
    info: '#a0c7ff',
  },
};

export type RgbColor = {
  r: number;
  g: number;
  b: number;
};

export type DerivedColors = {
  primary: string;
  primaryHover: string;
  primaryPressed?: string;
  primarySuppl: string;
  primaryGlow: string;
  primaryContainer: string;
  body: string;
  panel: string;
  modal: string;
  border: string;
  text: string;
  textMuted: string;
  textInverse: string;
  success: string;
  warning: string;
  danger: string;
  info: string;
};

// --- 颜色工具函数 ---
export const hexToRgb = (hex: string): RgbColor | null => {
  const h = (hex || '').toString().trim();
  const m = /^#?([0-9a-f]{3}|[0-9a-f]{6})$/i.exec(h);
  if (!m) return null;
  let v = m[1];
  if (v.length === 3)
    v = v
      .split('')
      .map((ch) => ch + ch)
      .join('');
  const n = parseInt(v, 16);
  return {
    r: (n >> 16) & 255,
    g: (n >> 8) & 255,
    b: n & 255,
  };
};

export const rgbToHex = ({ r, g, b }: RgbColor): string => {
  const to2 = (x: number) => x.toString(16).padStart(2, '0');
  return `#${to2(r)}${to2(g)}${to2(b)}`;
};

export const mixHex = (baseHex: string, mixHexColor: string, ratio: number): string => {
  const a = hexToRgb(baseHex);
  const b = hexToRgb(mixHexColor);
  if (!a || !b) return baseHex;
  const t = Math.max(0, Math.min(1, ratio));
  return rgbToHex({
    r: Math.round(a.r * (1 - t) + b.r * t),
    g: Math.round(a.g * (1 - t) + b.g * t),
    b: Math.round(a.b * (1 - t) + b.b * t),
  });
};

export const rgbaFromHex = (hex: string, alpha: number): string => {
  const rgb = hexToRgb(hex);
  if (!rgb) return `rgba(0,0,0,${alpha})`;
  return `rgba(${rgb.r}, ${rgb.g}, ${rgb.b}, ${alpha})`;
};

/**
 * 衍生颜色计算
 * 根据模式和主色生成配套的 UI 变体
 */
export const getDerivedColors = (isDark: boolean, primaryOverride: string | null = null): DerivedColors => {
  const input = primaryOverride?.trim() || '';
  const seed = /^#[a-f0-9]{6}$/i.test(input) ? input : tokens.primary[isDark ? 'dark' : 'light'];
  const c = palette(seed, isDark, isDark ? 60 : 50);
  return {
    primary: c.text,
    primaryHover: c.hover,
    primarySuppl: c.main,
    primaryGlow: rgbaFromHex(c.text, 0.17),
    primaryContainer: c.wash,
    body: c.paper,
    panel: c.side,
    modal: c.paper,
    border: c.line,
    text: c.ink,
    textMuted: c.muted,
    textInverse: c.on,
    success: isDark ? '#8cc5bd' : '#347571',
    warning: isDark ? '#edb398' : '#a64e24',
    danger: isDark ? '#ff9f99' : '#ae4242',
    info: c.text,
  };
};
