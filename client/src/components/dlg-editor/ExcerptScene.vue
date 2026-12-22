<template>
  <button v-if="selection || source" class="play-excerpt" type="button"
    @pointerdown.stop.prevent @click.stop="open">
    <Clapperboard :size="17" />{{ t(selection && selection !== source ? 'excerpt.play' : 'excerpt.resume') }}
  </button>
  <dialog ref="dialog" aria-labelledby="excerpt-title" @close="restore">
    <header>
      <h2 id="excerpt-title">{{ t('excerpt.title') }}</h2>
      <button @click="dialog?.close()">{{ t('excerpt.back') }} ×</button>
    </header>
    <div class="spread">
      <section class="stage" aria-live="polite">
        <template v-if="position?.kind === 'line'">
          <strong>{{ position.node.chr === -1 ? t('excerpt.narrator') : position.node.speaker }}</strong>
          <p :key="position.node.id">{{ position.node.txt }}</p>
          <button v-for="(opt, index) in position.node.opt" :key="index" @click="advance(index)">
            {{ opt.optn }}
          </button>
          <button v-if="!position.node.opt?.length && hasNext" @click="advance()">{{ t('excerpt.next') }} →</button>
          <button v-if="position !== first" class="restart" @click="position = first">↺ {{ t('excerpt.replay') }}</button>
        </template>
        <p v-else>{{ t('excerpt.error') }}</p>
      </section>
      <section class="script">
        <details><summary>{{ t('excerpt.source') }}</summary><blockquote>{{ source }}</blockquote></details>
        <label>{{ t('excerpt.speaker') }}<input v-model="speaker" :placeholder="t('excerpt.narrator')" /></label>
        <label>{{ t('excerpt.dialogue') }}<textarea v-model="text" rows="3" /></label>
        <label class="toggle"><input type="checkbox" v-model="fork" />{{ t('excerpt.fork') }}</label>
        <template v-if="fork">
          <div v-for="(branch, i) in branches" :key="i" class="branch">
            <b>{{ i ? 'B' : 'A' }}</b>
            <input v-model="branch.label" :aria-label="t('excerpt.choice') + (i + 1)" />
            <textarea v-model="branch.outcome" :aria-label="t('excerpt.outcome') + (i + 1)" rows="2" />
          </div>
        </template>
        <small>{{ t('excerpt.hint') }}</small>
        <button :disabled="!draft" @click="download">{{ t('excerpt.download') }}</button>
      </section>
    </div>
  </dialog>
</template>

<script setup lang="ts">
import { computed, ref, shallowRef, watch, onMounted, onBeforeUnmount } from 'vue';
import { useI18n } from 'vue-i18n';
import { Clapperboard } from '@lucide/vue';
import { compileExcerpt, type ExcerptBranch } from '@/services/excerptScene';
import { advanceReplay, startReplay, type ReplayPosition } from '@/services/arcReplay';
import { downloadBlob } from '@/utils/downloadBlob';

const props = defineProps<{ editor: HTMLElement | null; frame: HTMLElement | null }>();
const { t } = useI18n();
const dialog = ref<HTMLDialogElement>();
const selection = ref('');
const source = ref('');
const text = ref('');
const speaker = ref('');
const fork = ref(false);
const branches = ref<ExcerptBranch[]>([]);
const position = shallowRef<ReplayPosition>();
let range: Range | undefined;
let top = 0;

function readSelection() {
  if (dialog.value?.open) return;
  const selected = window.getSelection();
  const current = selected?.rangeCount && !selected.isCollapsed ? selected.getRangeAt(0) : null;
  const inside = current && props.editor?.contains(current.commonAncestorContainer);
  selection.value = inside ? selected!.toString().trim() : '';
  if (selection.value && current) range = current.cloneRange();
  else if (props.editor === document.activeElement) range = undefined;
}

onMounted(() => document.addEventListener('selectionchange', readSelection));
onBeforeUnmount(() => document.removeEventListener('selectionchange', readSelection));

function open() {
  if (selection.value && selection.value !== source.value) {
    source.value = text.value = selection.value;
    speaker.value = '';
    fork.value = false;
    branches.value = [
      { label: t('excerpt.a'), outcome: t('excerpt.replyA') },
      { label: t('excerpt.b'), outcome: t('excerpt.replyB') },
    ];
  }
  if (dialog.value) dialog.value.scrollTop = 0;
  top = props.frame?.scrollTop ?? 0;
  dialog.value?.showModal();
}

function restore() {
  if (range && props.editor?.contains(range.commonAncestorContainer) && !range.collapsed) {
    props.editor.focus({ preventScroll: true });
    const current = window.getSelection();
    current?.removeAllRanges();
    current?.addRange(range);
  }
  if (props.frame) props.frame.scrollTop = top;
}

const draft = computed(() => compileExcerpt(t('excerpt.scene'), speaker.value, text.value, fork.value ? branches.value : []));
const first = computed(() => draft.value ? startReplay(draft.value.scenes) : undefined);
watch(first, (start) => { position.value = start; });
const hasNext = computed(() => draft.value && position.value?.kind === 'line' &&
  advanceReplay(draft.value.scenes, position.value).kind === 'line');

function advance(index?: number) {
  if (draft.value && position.value?.kind === 'line') {
    position.value = advanceReplay(draft.value.scenes, position.value, index);
  }
}

function download() {
  if (draft.value) downloadBlob(new Blob([draft.value.arc], { type: 'text/plain;charset=utf-8' }), 'excerpt.arc');
}
</script>

<style scoped>
button, input, textarea { font: inherit; color: inherit; border: 0; }
button { cursor: pointer; border-radius: 6px; padding: 9px 14px; background: transparent; }
button:hover { text-decoration: underline; }
button:disabled { opacity: .5; cursor: default; }
.play-excerpt, .script button {
  background: #24575e; color: white; display: flex; gap: 8px; align-items: center; justify-content: center;
}
.play-excerpt { position: absolute; z-index: 4; right: 16px; bottom: 54px; box-shadow: 0 4px 16px #0f293b30; }
dialog {
  padding: 0; margin: auto; width: min(920px, 94vw); max-height: 92dvh; border: none;
  border-radius: 14px; background: #f6f8fa; color: #183549; overflow: auto; overscroll-behavior: contain;
}
dialog::backdrop { background: #051727a6; }
header { position: sticky; top: 0; background: inherit; display: flex; align-items: center; justify-content: space-between; padding: 10px 16px; }
h2 { font: bold 18px serif; margin: 0; }
.spread { display: grid; grid-template-columns: 1fr 1fr; }
.stage, .script { display: flex; flex-direction: column; min-width: 0; gap: 12px; padding: clamp(16px, 3vw, 36px); overflow-wrap: anywhere; }
.stage {
  background: radial-gradient(ellipse at 80% 0, #356675, transparent 65%), #10253b;
  color: #fff; justify-content: center; text-align: center; min-height: 180px;
}
.stage strong { color: #94dfd9; }
.stage p { font: 20px/1.8 Georgia, 'Songti SC', serif; white-space: pre-wrap; max-height: 34dvh; overflow: auto; }
.stage button { border: 1px solid #ffffff66; }
.stage button:hover { background: #ffffff18; text-decoration: none; }
.stage .restart { border: none; }
.script { max-height: 72dvh; overflow: auto; }
summary, .toggle { cursor: pointer; }
blockquote { margin: 8px 0; white-space: pre-wrap; }
label, .branch { display: grid; gap: 6px; }
input:not([type=checkbox]), textarea { background: white; border: 1px solid #bbcbd4; border-radius: 5px; padding: 8px; min-width: 0; resize: vertical; }
.toggle { display: flex; align-items: center; }
.branch { grid-template-columns: auto 1fr; align-items: center; }
.branch textarea { grid-column: 2; }
small { color: #486478; }
@media (max-width: 680px) {
  .spread { display: block; }
  .script { max-height: none; overflow: visible; }
  .stage p { margin: 4px 0; }
}
</style>
