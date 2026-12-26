import { nextTick } from 'vue';
import { inkReturn } from './inkBloom';

const flights = new WeakMap<Element, Animation>();

/** 只采集视口附近会移动的内容。先记录屏幕位置，再一次性排版，回放时只变换图层。 */
export function captureReadingFlow(toggle: HTMLElement) {
  const line = toggle.closest('.manuscript-line');
  const message = line?.closest('.chat-msg');
  const list = message?.closest('.chat-list');
  if (!line || !message || !list || !line.animate || window.matchMedia?.('(prefers-reduced-motion: reduce)').matches) {
    return;
  }

  const viewport = list.getBoundingClientRect();
  const positions = new Map<Element, number>();
  function collectAfter(anchor: Element) {
    for (let item = anchor.nextElementSibling; item; item = item.nextElementSibling) {
      const rect = item.getBoundingClientRect();
      if (rect.top > viewport.bottom + viewport.height / 2) break;
      if (rect.bottom >= viewport.top && rect.height) positions.set(item, rect.top);
    }
  }
  const step = toggle.closest('.grouped .reasoning-bubble');
  if (step) collectAfter(step);
  collectAfter(line);
  collectAfter(message);

  return async () => {
    await nextTick();
    // 连点时上一次位移已包含在起点中。取消后批量读取终点，再集中写入动画。
    for (const item of positions.keys()) flights.get(item)?.cancel();
    const moves: { item: Element; delta: number }[] = [];
    for (const [item, top] of positions) {
      if (!item.isConnected) continue;
      const target = item.getBoundingClientRect().top;
      const delta = top - target;
      if (Math.abs(delta) >= 1 && Math.min(top, target) <= viewport.bottom) moves.push({ item, delta });
    }
    for (const { item, delta } of moves) {
      const flight = item.animate(
        [{ transform: `translateY(${delta}px)` }, { transform: 'translateY(0)' }],
        delta > 0 ? inkReturn : {
          duration: 195 + Math.min(105, Math.abs(delta) * 0.32),
          easing: 'cubic-bezier(.24,.68,.25,1)',
        },
      );
      flights.set(item, flight);
      flight.onfinish = () => {
        if (flights.get(item) === flight) flights.delete(item);
      };
    }
  };
}
