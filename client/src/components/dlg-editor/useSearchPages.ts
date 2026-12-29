import { computed, ref, shallowRef } from 'vue';
import type { NovelPage } from '@/services/novelSearch';

type Direction = 'first' | 'previous' | 'next';

// 仅保留回退位置和漏读文件。返回上一页时重新验证原稿和阅读截止版本。
export function useSearchPages<T extends NovelPage>() {
  const page = shallowRef<T>();
  const history = ref<{ cursor: string; skipped: string[] }[]>([]);
  let cursor = '0:0';
  const skipped = computed(() => [...new Set([
    ...history.value.flatMap(entry => entry.skipped), ...(page.value?.skipped ?? []),
  ])]);

  function resetPages() {
    page.value = undefined;
    history.value = [];
    cursor = '0:0';
  }

  function pageCursor(direction: Direction) {
    if (direction === 'first') return '0:0';
    return direction === 'previous' ? history.value.at(-1)?.cursor : page.value?.next_cursor;
  }

  function accept(direction: Direction, next: string, result: T) {
    if (direction === 'next' && page.value) history.value.push({ cursor, skipped: page.value.skipped });
    else if (direction === 'previous') history.value.pop();
    else history.value = [];
    cursor = next;
    page.value = result;
  }

  return { page, history, skipped, resetPages, pageCursor, accept };
}
