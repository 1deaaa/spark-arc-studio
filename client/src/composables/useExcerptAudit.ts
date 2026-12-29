import { computed, onBeforeUnmount, ref, shallowRef, watch } from 'vue';
import { checkExcerptSources, type SourceCheck, type SavedExcerpt } from '@/services/excerptDrafts';
import { excerptRows } from '@/services/excerptScene';

// 来源只从作者保存的改编稿中取。核对项用正文物理行号，试演和回信用去掉空行后的顺序。
export function useExcerptAudit(props: { project:string; item:SavedExcerpt }) {
  const open = ref(false);
  const pending = ref(false);
  const error = ref('');
  const checks = shallowRef<SourceCheck[]>([]);
  let controller:AbortController | undefined;
  function close() {
    controller?.abort();
    open.value = pending.value = false;
    error.value = '';
    checks.value = [];
  }
  watch([() => props.project, () => props.item.id, () => props.item.version], close, { flush:'sync' });
  onBeforeUnmount(close);

  async function toggle() {
    if (open.value) return close();
    open.value = pending.value = true;
    controller = new AbortController();
    const { signal } = controller;
    try {
      const result = await checkExcerptSources(props.project,props.item,signal);
      if (!signal.aborted) checks.value = result;
    } catch (e) {
      if (!signal.aborted) error.value = e instanceof Error && e.message === '409' ? 'excerpt.conflict' : 'sourceAudit.failed';
    } finally {
      if (!signal.aborted) pending.value = false;
    }
  }

  const sources = computed(() => {
    if (!checks.value.length) return [];
    const { line_sources:links = {}, hit, text } = props.item;
    const rows = excerptRows(text).map((row,index) => ({ ...row,index }));
    return checks.value.map(check => ({
      ...check,
      confirmed:check.status === 'verified' || check.status === 'intact',
      hit:check.line === null ? hit : links[check.line],
      rows:rows.filter(row => check.line === null ? !links[row.id] : row.id === check.line),
    }));
  });
  return { open,pending,error,sources,toggle,close };
}
