<template>
  <button type="button" class="heading" :aria-label="t('worldRename.open',{name:target.title})" @click="open">
    <span>{{ target.title }}</span><PencilLine :size="16" aria-hidden="true"/>
  </button>
  <dialog ref="panel" @close="editing=false" :aria-label="t('worldRename.title')">
    <form v-if="editing" @submit.prevent="apply">
      <label>{{ t('worldRename.title') }}
        <input v-model="draft" required autofocus />
      </label>
      <p v-if="conflict" role="alert">{{ t('worldRename.conflict') }}</p>
      <p v-else-if="wouldConnect">{{ t('worldRename.connect',{n:wouldConnect}) }}</p>
      <p>{{ t('worldRename.hint') }}</p>
      <section>
        <label v-for="(ref,i) of references" :key="i">
          <input v-model="checked" type="checkbox" :value="i"/>
          <span>{{ sections[ref.section].title }} · {{ ref.name }}
            <small>{{ target.title }}<b v-if="checked.includes(i) && name && name!==target.title"> → {{ name }}</b></small>
          </span>
        </label>
      </section>
      <footer>
        <button type="button" @click="panel?.close()">{{ t('worldRename.cancel') }}</button>
        <button type="submit" :disabled="!changed || conflict">{{ t('worldRename.apply',{n:checked.length}) }}</button>
      </footer>
    </form>
  </dialog>
</template>

<script setup lang="ts">
import {computed, nextTick, ref, watch} from 'vue';
import {useI18n} from 'vue-i18n';
import {PencilLine} from '@lucide/vue';
import {renameWorldviewSection, type WorldviewSection} from '@/utils/worldviewMarkdown';
import type {CardReference, worldLinks} from '@/utils/worldviewCards';

const props = defineProps<{
  source:string; sections:WorldviewSection[]; target:WorldviewSection;
  references:CardReference[]; links:ReturnType<typeof worldLinks>;
}>();
const emit = defineEmits<{apply:[source:string]}>();
const {t} = useI18n();
const panel = ref<HTMLDialogElement>();
const editing = ref(false);
const draft = ref('');
const checked = ref<number[]>([]);
const name = computed(() => draft.value.trim());
const changed = computed(() => !!name.value && name.value !== props.target.title);
const conflict = computed(() => changed.value && props.links.titles.has(name.value));
const wouldConnect = computed(() => changed.value && !conflict.value
  ? props.links.issues.filter(issue=>issue.reason==='broken' && issue.value===name.value && issue.section!==props.target.index).length : 0);

async function open() {
  draft.value = props.target.title;
  checked.value = props.references.map((_,i)=>i);
  editing.value = true;
  await nextTick();
  if (editing.value) {
    panel.value?.showModal();
    panel.value?.querySelector('input')?.select();
  }
}
watch(() => props.source, () => {
  if (panel.value?.open) panel.value.close();
  editing.value = false;
});
function apply() {
  if (!changed.value || conflict.value || !editing.value) return;
  const fields = checked.value.map(i=>props.references[i]).map(({section,line})=>({section:props.sections[section],line}));
  const next = renameWorldviewSection(props.source,props.target,name.value,fields);
  panel.value?.close();
  emit('apply',next);
}
</script>

<style scoped>
button {background:none;border:0;cursor:pointer;font:inherit;color:inherit}
.heading {display:flex;align-items:center;gap:12px;font-size:26px;text-align:left;min-width:0;padding:2px 0}
.heading span {overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.heading svg,b {color:var(--spark-revision-mark);flex:none}
dialog {width:min(440px,92vw);padding:0;border-radius:14px;border:1px solid var(--spark-revision-rule);
  background:linear-gradient(165deg,var(--spark-revision-wash),transparent 42%),var(--spark-revision-paper);
  color:var(--spark-text);overflow-wrap:anywhere}
dialog::backdrop {background:color-mix(in srgb,var(--spark-text) 20%,transparent)}
form {display:grid;padding:22px;gap:12px;max-height:85dvh;overflow:auto}
form>label {font-size:19px}
input:not([type]) {display:block;background:transparent;color:inherit;font:inherit;width:100%;padding:8px 0;border:0;border-bottom:1px solid var(--spark-revision-mark)}
section {overflow:auto;max-height:40dvh;min-height:62px}
section label,footer {display:flex;align-items:center;gap:12px}
section label {border-top:1px dashed var(--spark-revision-rule);padding-block:10px;cursor:pointer}
small,p {display:block;font-size:14px;margin:0;color:var(--spark-text-muted)}
footer {justify-content:flex-end;flex-wrap:wrap}
footer button {border-radius:6px;padding:7px 12px}
footer button:last-child,button:hover {background:linear-gradient(115deg,var(--spark-revision-wash),transparent);color:var(--spark-revision-mark)}
button:disabled {opacity:.5;cursor:default}
</style>
