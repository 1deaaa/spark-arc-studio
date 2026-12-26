const tile = 64;
const variants = 6;

/** 墨珠一头积色，一头拖出飞白。只在预热时从纸纹取样，播放时复用这些笔触。 */
export function makeInkDrops(grain: Float32Array) {
  const canvas = document.createElement('canvas');
  canvas.width = variants * tile;
  canvas.height = tile;
  const ctx = canvas.getContext('2d');
  if (!ctx) return;
  const image = ctx.createImageData(canvas.width, tile);
  for (let y = 0; y < tile; y++) {
    for (let x = 0; x < canvas.width; x++) {
      const i = y * canvas.width + x;
      const u = (x % tile) / 32 - 1;
      const v = y / 32 - 1;
      const fibre = grain[(i * 179) % grain.length];
      const wash = grain[Math.floor(x / tile) * 8192 + y * 128 + (x % tile)];
      const distance = Math.hypot(u - 0.13, v * (1.3 - u * 0.63)) + wash * 1.6 + fibre * 0.85;
      const wet = Math.max(0, Math.min(1, (0.72 - distance) * 5));
      const pigment = 0.55 + u * 0.4 + fibre * 2 + (Math.abs(distance - 0.57) < 0.065 ? 0.35 : 0);
      image.data[i * 4 + 3] = 255 * wet * pigment * Math.min(1, (1 - Math.max(Math.abs(u), Math.abs(v))) * 6);
    }
  }
  ctx.putImageData(image, 0, 0);
  return canvas;
}

function plume(layer: HTMLElement, x: number, y: number, side: -1 | 1, space: number, height: number) {
  const canvas = document.createElement('canvas');
  const reach = Math.max(4, Math.min(134, space - 4));
  const narrow = reach < 32;
  const inset = narrow ? 54 : 88;
  const width = inset + reach + 26;
  const depth = 314;
  const scale = Math.min(window.devicePixelRatio, 2);
  canvas.width = width * scale;
  canvas.height = depth * scale;
  const ctx = canvas.getContext('2d');
  if (!ctx) return;
  // 两侧各一小块透明画布，局部坐标的正方向始终指向纸外。
  const origin = side < 0 ? width - inset : inset;
  canvas.style.cssText = `position:absolute;left:${x - origin}px;top:${y - 12}px;width:${width}px;height:${depth}px`;
  layer.append(canvas);
  ctx.scale(scale, scale);
  ctx.translate(origin, 12);
  ctx.scale(side, 1);

  const random = Math.random;
  const drops = Array.from({ length: narrow ? 34 : 80 }, (_, i) => {
    const mist = i % 10 === 0;
    const weight = random();
    const birth = random();
    const start = -(2 + random() * (narrow ? 23 : 53));
    const finish = reach * (0.12 + random() ** 1.45 * 0.86);
    return {
      tileX: Math.floor(random() * variants) * tile,
      delay: 95 + birth * 147,
      life: mist ? 280 + random() * 150 : 385 + weight * 208 + random() * 159,
      start,
      travel: finish - start,
      top: Math.min(height, narrow ? 110 : 158) * (0.48 - birth * 0.41) + random() * 6,
      lift: random() * 84 - 17,
      fall: (narrow ? 80 : 112) + random() * 108,
      drift: (random() - 0.5) * (narrow ? 7 : 32),
      size: (mist ? 12 + random() * 18 : 1.6 + weight ** 3 * 7.5) * (narrow ? 0.72 : 1),
      alpha: mist ? 0.16 : 0.72 + random() * 0.28,
    };
  });

  return (elapsed: number, ink: HTMLCanvasElement) => {
    ctx.clearRect(-inset, -12, width, depth);
    let alive = false;
    for (const drop of drops) {
      const t = (elapsed - drop.delay) / drop.life;
      if (t >= 1) continue;
      alive = true;
      if (t <= 0) continue;
      // 横向冲量很快耗尽，纵向继续加速。笔尖随切线转向，浓墨比轻雾留得久。
      const dx = drop.start + drop.travel * (1 - (1 - t) ** 3) + drop.drift * Math.sin(t * Math.PI);
      const dy = drop.top - drop.lift * t + drop.fall * t * t;
      const angle = Math.atan2(2 * drop.fall * t - drop.lift, 3 * drop.travel * (1 - t) ** 2);
      const size = drop.size * (1 - t * t * 0.64);
      ctx.save();
      ctx.translate(dx, dy);
      ctx.rotate(angle);
      // 飞过首字时只留淡痕，越过版心再显出墨色。
      const margin = Math.min(1, Math.max(0.24, 0.72 + dx / 15));
      ctx.globalAlpha = margin * drop.alpha * Math.min(1, t * 7, (1 - t) * 2.5);
      ctx.drawImage(ink, drop.tileX, 0, tile, tile, -size, -size / 2, 2 * size, size);
      ctx.restore();
    }
    return alive;
  };
}

/** 跨过消息的裁剪边界，随聊天内容一起滚动。只在出发时读取布局。 */
export function fallAtMargins(page: HTMLElement, spray: HTMLElement, drops: HTMLCanvasElement) {
  const content = page.closest('.chat-list-content');
  const list = content?.closest('.chat-list');
  if (!content || !list) return;
  const rect = page.getBoundingClientRect();
  const view = list.getBoundingClientRect();
  if (!rect.height || rect.top > view.bottom || rect.top + 280 < view.top) return;
  const root = content.getBoundingClientRect();
  const left = view.left + list.clientLeft;
  const width = list.clientWidth;
  const ink = drops.cloneNode() as HTMLCanvasElement;
  const ctx = ink.getContext('2d');
  if (!ctx) return;
  ctx.drawImage(drops, 0, 0);
  ctx.globalCompositeOperation = 'source-in';
  ctx.fillStyle = getComputedStyle(spray).color;
  ctx.fillRect(0, 0, ink.width, ink.height);

  const layer = document.createElement('div');
  layer.setAttribute('aria-hidden', 'true');
  layer.style.cssText = `position:absolute;inset-block:0;left:${left - root.left}px;width:${width}px;overflow:clip;pointer-events:none;z-index:3`;
  const y = rect.top - root.top;
  const drawLeft = plume(layer, rect.left - left, y, -1, rect.left - left, rect.height);
  const drawRight = plume(layer, rect.right - left, y, 1, left + width - rect.right, rect.height);
  content.prepend(layer);
  const controller = new AbortController();
  const start = performance.now();
  let frame: number;
  function draw(now: number) {
    const leftAlive = drawLeft?.(now - start, ink);
    const rightAlive = drawRight?.(now - start, ink);
    if (leftAlive || rightAlive) frame = requestAnimationFrame(draw);
    else controller.abort();
  }
  frame = requestAnimationFrame(draw);
  controller.signal.addEventListener('abort', () => {
    cancelAnimationFrame(frame);
    layer.remove();
  }, { once: true });
  return controller;
}
