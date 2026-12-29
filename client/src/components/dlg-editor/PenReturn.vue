<template>
  <div v-if="mark" class="pen-return">
    <button type="button" @click="resume">
      <Feather :size="16" aria-hidden="true"/>
      <span>{{ t('novelSearch.penReturn') }}</span>
      <q dir="auto">{{ mark.quote }}</q>
    </button>
    <button type="button" class="threads" @click="emit('threads',mark.caret)">{{ t('threads.open') }}</button>
    <button type="button" :aria-label="t('common.close')" @click="mark = null"><X :size="15"/></button>
  </div>
</template>

<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, shallowRef, watch } from 'vue';
import { Feather, X } from '@lucide/vue';
import { useI18n } from 'vue-i18n';
import { useFileStore } from '@/components/stores/fileStore';
import { getUserId } from '@/services/apiClient';
import { type NovelSelection, focusNovelRange, novelRangeOffsets, restoreNovelSelection } from '@/services/novelSearch';
import { penKey, readPen, rememberWriting, savePen } from '@/utils/novelResume';

const emit = defineEmits<{ threads: [caret: NovelSelection] }>();
const props = defineProps<{
  project: string; path: string; body: string; editor: HTMLElement | null; frame: HTMLElement | null;
}>();
const files = useFileStore();
const { t } = useI18n();
const chapter = computed(() => {
  const tree = files.confirmedTree;
  if (!tree || tree.project !== props.project || tree.owner !== getUserId() || tree.format !== 'novel' || files.recovery) return '';
  for (const [unit, path] of files.pathsByUnit) if (path === props.path) return unit;
  return '';
});
const id = computed(() => penKey(props.project, chapter.value));
const mark = shallowRef<Awaited<ReturnType<typeof readPen>>>(null);
let edited = false;
let revision = 0;
let timer: ReturnType<typeof setTimeout> | undefined;
let write: (() => void) | undefined;
function flush() {
  clearTimeout(timer);
  write?.();
  write = undefined;
}
watch(id, () => { flush(); edited = false; }, { flush:'sync' });
watch([id, () => props.body], async ([key, body]) => {
  const at = ++revision;
  mark.value = null;
  if (!key || edited) return;
  const saved = await readPen(key, body);
  if (revision === at && !edited) mark.value = saved;
}, { immediate:true });

// 只记输入后的光标。翻页、搜索、选段不会挪动停笔处。等输入暂停后再遍历正文。
function capture(body: string) {
  // 输入发生时记录章节，避免上章延迟完成的摘要计算把人带回旧章。
  if (!edited && chapter.value && id.value === penKey(props.project, chapter.value)) {
    rememberWriting(props.project, chapter.value);
  }
  edited = true;
  mark.value = null;
  clearTimeout(timer);
  write = undefined;
  const key = id.value;
  const editor = props.editor;
  const selection = window.getSelection();
  if (!key || !editor || !selection?.rangeCount || !selection.isCollapsed) return;
  const range = selection.getRangeAt(0).cloneRange();
  write = () => {
    const caret = novelRangeOffsets(editor, body, range);
    if (caret) void savePen(key, body, caret);
  };
  timer = setTimeout(flush, 400);
}
async function resume() {
  const saved = mark.value;
  const at = revision;
  mark.value = null;
  await nextTick();
  if (!saved || at !== revision || !props.editor || !props.frame || edited) return;
  const range = restoreNovelSelection(props.editor, props.body, saved.caret);
  if (range) focusNovelRange(props.editor, props.frame, range);
}
onBeforeUnmount(flush);
defineExpose({ capture });
</script>

<style scoped>
.pen-return { display:flex; align-items:center; gap:.35em; margin:.85em 0 1.1em; padding:.25em .45em;
  background:linear-gradient(103deg,var(--spark-revision-wash),transparent); border-radius:45% 8% 36% 5% / 10% 35% 12% 30%; }
button { color:var(--spark-revision-mark); display:flex; min-width:0; align-items:center; gap:.55em;
  cursor:pointer; font:inherit; font-size:.92em; padding:.4em; }
.threads { flex:none; max-width:35%; }
button:first-child { flex:1; flex-wrap:wrap; }
q { color:var(--spark-text-muted); overflow-wrap:anywhere; text-align:start; }
button:hover q { color:inherit; }
</style>
