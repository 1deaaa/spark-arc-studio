import { inject, type InjectionKey } from 'vue';

export const flowViewportReady: InjectionKey<() => Promise<boolean> | undefined> =
  Symbol('flowViewportReady');

export function useFlowNavigation() {
  const pendingFullscreen = inject(flowViewportReady, () => undefined);
  return async (step: number) => {
    const target = document.getElementById(`step-${step}`);
    if (!target) return;
    // 首次点击也可能触发全屏，浏览器切换视口时会中止尚未完成的滚动。
    const pending = pendingFullscreen();
    if (pending && (await pending)) {
      await new Promise<void>((resolve) => requestAnimationFrame(() => resolve()));
    }
    if (!target.isConnected) return;
    const reduced = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches;
    target.scrollIntoView({ behavior: reduced ? 'instant' : 'smooth', block: 'start' });
  };
}
