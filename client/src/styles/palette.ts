// 亮暗模式单独选色。把 sRGB 转为 OKLCH 后，按界面用途约束明度和彩度。
const rgb = (h: string) =>
  h
    .slice(1)
    .match(/../g)!
    .map((v) => parseInt(v, 16) / 255);
const linear = (x) => (x <= 0.04045 ? x / 12.92 : ((x + 0.055) / 1.055) ** 2.4);
function toLch(hex) {
  const [r, g, b] = rgb(hex).map(linear);
  const l = Math.cbrt(0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b);
  const m = Math.cbrt(0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b);
  const s = Math.cbrt(0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b);
  const a = 1.9779984951 * l - 2.428592205 * m + 0.4505937099 * s;
  const y = 0.0259040371 * l + 0.7827717662 * m - 0.808675766 * s;
  return [0.2104542553 * l + 0.793617785 * m - 0.0040720468 * s, Math.hypot(a, y), Math.atan2(y, a)];
}
function fromLch(L, C, H) {
  function convert(c) {
    const a = c * Math.cos(H),
      b = c * Math.sin(H);
    const l = (L + 0.3963377774 * a + 0.2158037573 * b) ** 3;
    const m = (L - 0.1055613458 * a - 0.0638541728 * b) ** 3;
    const s = (L - 0.0894841775 * a - 1.291485548 * b) ** 3;
    return [
      4.0767416621 * l - 3.3077115913 * m + 0.2309699292 * s,
      -1.2684380046 * l + 2.6097574011 * m - 0.3413193965 * s,
      -0.0041960863 * l - 0.7034186147 * m + 1.707614701 * s,
    ];
  }
  const fits = (arr) => arr.every((x) => x >= -1e-7 && x <= 1.0000001);
  let channels = convert(C);
  if (!fits(channels)) {
    let lo = 0,
      hi = C;
    for (let i = 0; i < 15; i++) {
      const mid = (lo + hi) / 2;
      if (fits(convert(mid))) lo = mid;
      else hi = mid;
    }
    channels = convert(lo);
  }
  return (
    '#' +
    channels
      .map((x) =>
        Math.round(255 * (x <= 0.0031308 ? 12.92 * x : 1.055 * x ** (1 / 2.4) - 0.055))
          .toString(16)
          .padStart(2, '0'),
      )
      .join('')
  );
}
export function contrast(a, b) {
  function lum(h) {
    const [r, g, b] = rgb(h).map(linear);
    return 0.2126 * r + 0.7152 * g + 0.0722 * b + 0.05;
  }
  const q = lum(a) / lum(b);
  return Math.max(q, 1 / q);
}
export function palette(seed: string, dark: boolean, tint = 50) {
  const [L, C, H] = toLch(seed);
  const neutral = (v, k = 1) => fromLch(v, ((Math.min(C * 0.12, 0.018) * tint) / 100) * k, H);
  const paper = dark ? neutral(0.211) : '#ffffff',
    side = neutral(dark ? 0.177 : 0.976),
    ink = neutral(dark ? 0.946 : 0.253),
    muted = neutral(dark ? 0.733 : 0.505);
  const accent = (l, c) => fromLch(l, c, H);
  const luminous = !dark && L > 0.68 && C > 0.035 && contrast(seed, '#101117') > 6.7;
  const on = dark || luminous ? '#101117' : '#ffffff';
  const wash = accent(dark ? 0.315 : 0.934, Math.min(0.039, C * 0.21));
  // 量化后的 sRGB 检查真实对比度。接近灰色的输入保留低彩度。
  function fit(l, c, surfaces, threshold) {
    for (let i = 0; i < 90; i++) {
      const hex = accent(l, c);
      if (surfaces.every((s) => contrast(s, hex) >= threshold)) return [hex, l];
      l += dark ? 0.005 : -0.005;
    }
    throw Error('无法派生可读色');
  }
  const c = Math.min(0.2, C);
  const [main, level] = luminous
    ? [seed, L]
    : fit(
        dark ? Math.min(0.849, Math.max(0.71, L)) : Math.min(0.611, Math.max(0.384, L)),
        c,
        [on, side, paper],
        4.55,
      );
  const [text] = fit(dark ? 0.79 : 0.534, Math.min(0.18, c), [wash, side, paper], 4.6);
  const step = dark ? 0.046 : luminous ? -0.024 : -0.041;
  return {
    main,
    on,
    boundary: contrast(main, paper) < 3 ? text : main,
    text,
    ink,
    muted,
    side,
    paper,
    wash,
    hover: accent(level + step, c),
    press: accent(level + 2 * step, c),
    line: neutral(dark ? 0.297 : 0.915),
    quiet: neutral(dark ? 0.266 : 0.951),
    ring: text,
  };
}
