import { makeInkDrops, fallAtMargins } from './inkFall';

// 同一张透明水痕供所有思考块使用。只在第一次展开时绘制，晕染时不逐帧计算噪声。
let stamps: string[] | undefined;
let warming = false;
let edge: { cut: string; flakes: string; drops: HTMLCanvasElement | undefined } | undefined;

// 正文和退墨共用行程，开头蓄力，中段推开，末尾收缓。
export const inkReturn = { duration: 365, easing: 'cubic-bezier(.33,.08,.24,1)' };

export function warmInkStamps() {
  if (stamps || warming || !window.requestIdleCallback) return;
  if (window.matchMedia?.('(prefers-reduced-motion: reduce)').matches) return;
  warming = true;
  window.requestIdleCallback(() => {
    warming = false;
    inkStamps();
  });
}

function inkStamps() {
  if (stamps) return stamps;
  const size = 256;
  const canvas = document.createElement('canvas');
  canvas.width = canvas.height = size;
  const ctx = canvas.getContext('2d');
  if (!ctx) return ['none'];

  // 从水洇的大轮廓到纸纤维的小毛边。固定种子让同一纹理可以预热和复用。
  let seed = 79;
  const grain = new Float32Array(size * size);
  for (let cells = 5; cells <= size; cells *= 2) {
    const side = cells + 1;
    const field = Float32Array.from({ length: side * side }, () => {
      seed = (Math.imul(seed, 1664525) + 1013904223) >>> 0;
      return (seed / 0x100000000 - 0.5) * 0.42 * Math.sqrt(5 / cells);
    });
    for (let y = 0; y < size; y++) {
      const v = y * cells / size;
      const fy = v % 1;
      for (let x = 0; x < size; x++) {
        const u = x * cells / size;
        const fx = u % 1;
        const i = Math.floor(v) * side + Math.floor(u);
        const top = field[i] * (1 - fx) + field[i + 1] * fx;
        const bottom = field[i + side] * (1 - fx) + field[i + side + 1] * fx;
        grain[y * size + x] += top * (1 - fy) + bottom * fy;
      }
    }
  }

  const image = ctx.createImageData(size, size);
  for (let i = 0; i < grain.length; i++) {
    const x = (i % size) / size - 0.5;
    const y = Math.floor(i / size) / size - 0.5;
    const radius = Math.sqrt(x * x + y * y) * 2;
    const wet = Math.max(0, Math.min(1, (0.91 - radius + grain[i]) / 0.32));
    // 水痕中心实、边缘湿润，最外圈保证全透明，放大后也不露出画布四角。
    const edge = Math.max(0, 1 - Math.abs(wet - 0.26) * 9);
    const alpha = Math.max((0.55 - radius) * 8, Math.min(wet * wet + edge * 0.17, (1 - radius) * 7));
    image.data[i * 4 + 3] = 255 * alpha;
  }
  // 每一角都从各自的墨心放大，保留纸纤维的方向差异。
  const crop = (x: number, y: number, width: number, height: number) => {
    canvas.width = width;
    canvas.height = height;
    ctx.putImageData(image, -x, -y);
    return `url("${canvas.toDataURL()}")`;
  };
  const half = size / 2;
  stamps = [
    crop(half, half, half, half),
    crop(0, half, half, half),
    crop(half, 0, half, half),
    crop(0, 0, half, half),
    crop(0, 0, size, size),
  ];
  edge = drawInkEdge(ctx, grain, size);
  return stamps;
}

// 同一条断边同时生成字迹的镂空和被推出的残墨。只在预热时处理像素。
function drawInkEdge(ctx: CanvasRenderingContext2D, grain: Float32Array, size: number) {
  const width = size * 2;
  const cut = ctx.createImageData(width, size);
  const band = size / 4;
  const bandTop = (size - band) / 2;
  const flakes = ctx.createImageData(width, band);
  const noise = (x: number, y: number) => grain[(y % size) * size + (x % size)];
  // 正文由左起笔，左侧先破开。保留几道高低不同的墨脊，让断口错开。
  for (let x = 0; x < width; x++) {
    const u = x / width;
    const crest = 0.019 * Math.cos(14 * u + 0.2) - 0.024 * Math.sin(6 * u) + 0.008 * Math.sin(31 * u);
    const density = 0.61 + 0.29 * Math.cos(36 * u) + 0.14 * Math.sin(81 * u);
    for (let y = 0; y < size; y++) {
      const i = (y * width + x) * 4 + 3;
      if (y < bandTop || y >= bandTop + band) {
        cut.data[i] = y < bandTop ? 255 : 0;
        continue;
      }
      const v = y / size - 0.5;
      const fibre = noise(x * 3, y * 12);
      const fleck = noise(x * 11 + y, y * 19 + x);
      const ridge = noise(x >> 1, y * 2) * 0.13 + noise(x, y * 5) * 0.11;
      const distance = v - crest - ridge - fibre * 0.16 - fleck * 0.14;
      // 上部由整片水痕逐渐碎成小岛。下部只留颜料，不把残字带进正文。
      const solid = Math.min((0.042 - v) * 32, 0.5 - distance * 53);
      cut.data[i] = 255 * Math.max(solid, (-v - 0.08) * 24);
      const rim = Math.max(0, 1 - Math.abs(distance - 0.008) * 65);
      const drops = Math.max(0, (fleck + fibre - 0.18) * 7);
      const envelope = Math.max(0, 1 - Math.abs(v - crest * 0.55) * 10);
      const j = i - bandTop * width * 4;
      const taper = Math.min(1, u * 8, (1 - u) * 8);
      flakes.data[j] = 255 * taper * envelope * (density * (rim + 0.13) + drops);
    }
  }
  const encode = (pixels: ImageData) => {
    ctx.canvas.width = pixels.width;
    ctx.canvas.height = pixels.height;
    ctx.putImageData(pixels, 0, 0);
    return `url("${ctx.canvas.toDataURL()}")`;
  };
  return { cut: encode(cut), flakes: encode(flakes), drops: makeInkDrops(grain) };
}

export function spillInk(page: HTMLElement, spray: HTMLElement) {
  if (edge?.drops) return fallAtMargins(page, spray, edge.drops);
}

export function pressInk(sheet: HTMLElement, page: HTMLElement, spray: HTMLElement) {
  if (!edge) return;
  sheet.style.maskImage = edge.cut;
  // 遮罩固定在 1.5 倍高的外层上。内页做等距离反向平移，文字停在原地，只有断边移动。
  sheet.style.maskSize = '100% 160%';
  spray.style.setProperty('--ink-edge', edge.flakes);

  // 残墨只占遮罩中间四分之一。两层沿同一条边向上，碎点沿纸面向外铺开。
  const stops = [
    { offset: 0, position: 0, width: 1, opacity: 0 },
    { offset: 0.18, position: 0.33, width: 1, opacity: 0.57 },
    { offset: 0.76, position: 0.75, width: 1.09, opacity: 0.72 },
    { offset: 1, position: 1, width: 1.25, opacity: 0 },
  ];
  const timing: KeyframeAnimationOptions = { ...inkReturn, fill: 'both' };
  const travel = (ratio: number) => stops.map(({ offset, position }) => ({
    offset,
    transform: `translateY(${position * 140 * ratio}%)`,
  }));
  const retreat = sheet.animate(travel(-1 / 1.5), timing);
  const keepStill = page.animate(travel(1), timing);
  const scatter = spray.animate(
    stops.map(({ offset, position, width, opacity }) => {
      // 以纸面高度为单位，240% 的遮罩位移范围为 140%，墨心在正中。
      const center = 1.2 - position * 1.4;
      const shift = (center / 0.6 - 0.5) * 100;
      return { offset, transform: `translateY(${shift}%) scaleX(${width})`, opacity };
    }),
    timing,
  );
  return { retreat, layers: [retreat, keepStill, scatter] };
}

const origins = ['0% 0%', '100% 0%', '0% 100%', '100% 100%', '50% 50%'];

/** 一次开合共享同一笔。限制起点和扩散速度，避免连续落在同一个角或短句长时间空白。 */
export function createInkBloom(previous?: number) {
  const first = previous === undefined
    ? Math.floor(Math.random() * origins.length)
    : (previous + 1 + Math.floor(Math.random() * (origins.length - 1))) % origins.length;
  const corner = first === 4 ? Math.floor(Math.random() * 4) : first;
  const order = first === 4 ? [4, corner, 3 - corner] : [corner, 4, 3 - corner];
  const images = inkStamps();
  const spread = 0.84 + Math.random() * 0.32;
  const lead = 0.12 + Math.random() * 0.08;
  function size(index: number, width: number, height: number) {
    const scale = order[index] === 4 ? 1.76 : 1;
    return `${width * scale}% ${height * scale}%`;
  }
  const frames: Keyframe[] = [
    { offset: 0, maskSize: '0% 0%, 0% 0%, 0% 0%' },
    { offset: lead, maskSize: `${size(0, 36 * spread, 73)}, 0% 0%, 0% 0%` },
    { offset: 0.39, maskSize: [size(0, 69 * spread, 136), size(1, 47, 70), size(2, 32, 64)].join(', ') },
    { offset: 0.68, maskSize: [size(0, 107, 186), size(1, 94, 143), size(2, 94, 161)].join(', ') },
    { offset: 1, maskSize: order.map(index => index === 4 ? '340% 340%' : '160% 245%').join(', ') },
  ];
  return {
    first,
    origin: origins[first],
    position: order.map(index => origins[index]).join(', '),
    image: images.length === 1 ? 'none' : order.map(index => images[index]).join(', '),
    frames,
  };
}
