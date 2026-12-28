import { computed, onBeforeUnmount, reactive, ref, watch } from 'vue';

// 小说阅读、网页演出和作者试走共用本机偏好，不写入作品。
export const sizes = [90, 100, 115, 130, 150];
export type ReadingOptions = { scale: number; contrast: boolean; still: boolean; instant: boolean };
const key = 'sparkarc.player.reading.v1';

function preferences(): ReadingOptions {
  const defaults = { scale: 100, contrast: false, still: false, instant: false };
  try {
    const saved = JSON.parse(localStorage.getItem(key) || '{}');
    return {
      scale: sizes.includes(saved.scale) ? saved.scale : defaults.scale,
      contrast: saved.contrast === true,
      still: saved.still === true,
      instant: saved.instant === true,
    };
  } catch {
    return defaults;
  }
}

export function useReadingOptions() {
  const options = reactive(preferences());
  const system = window.matchMedia?.('(prefers-reduced-motion: reduce)');
  const reduced = ref(!!system?.matches);
  const sync = () => { reduced.value = !!system?.matches; };
  system?.addEventListener?.('change', sync);
  onBeforeUnmount(() => system?.removeEventListener?.('change', sync));
  const still = computed(() => reduced.value || options.still);
  watch(options, () => {
    // 仅记住阅读设置。拒绝本地存储时，当前页面仍可正常调节。
    try { localStorage.setItem(key, JSON.stringify(options)); } catch { /* 仅本次生效 */ }
  });
  return { options, reduced, still, instant: computed(() => still.value || options.instant) };
}
