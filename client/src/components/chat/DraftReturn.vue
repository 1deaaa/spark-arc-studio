<template>
  <details :open="pasted">
    <summary>{{ t('portableWriting.compare') }}</summary>
    <p>{{ t('portableWriting.keep') }}</p>
    <p v-if="base">{{ t('returnDraft.hint') }}</p>
    <small v-if="!differences.length">{{ t(base?'returnDraft.noChange':'portableWriting.same') }}</small>
    <fieldset v-else>
      <legend>{{ t('portableWriting.select') }}</legend>
      <div v-for="part in differences" :key="part.key">
        <label>
          <input type="checkbox" v-model="selected" :value="part.key"/>
          {{ t(part.field==='seed'?'ideaStage.seed':'ideaStage.opening') }}
          <b v-if="part.conflict"> · {{ t('returnDraft.conflict') }}</b>
          <b v-if="part.deletion"> · {{ t('returnDraft.delete') }}</b>
        </label>
        <details v-if="base" class="base">
          <summary>{{ t('returnDraft.original') }}</summary>
          <p>{{ part.base.join('\n') || '—' }}</p>
        </details>
        <div class="pair">
          <div v-for="(lines,i) in [part.working,part.incoming]" :key="i">
            <small>{{ t(i ? (pasted?'firstReader.alternate':'ideaStage.imported') : 'ideaStage.original') }}</small>
            <p>{{ lines.join('\n') || '—' }}</p>
          </div>
        </div>
      </div>
      <details v-if="(base || pasted) && chosen.length">
        <summary>{{ t('returnDraft.preview') }}</summary>
        <p>{{ replacement.seed }}</p>
        <p>{{ replacement.novel }}</p>
      </details>
    </fieldset>
    <button v-if="differences.length" type="button" :disabled="!chosen.length || !valid" @click="apply">
      {{ t('portableWriting.use') }}
    </button>
    <button v-if="undo" type="button" @click="restore">{{ t('portableWriting.undo') }}</button>
    <small v-if="!valid" role="alert">{{ t(fits?'portableWriting.invalid':'returnDraft.large') }}</small>
  </details>
</template>
<script setup lang="ts">
import { computed, ref, watch } from 'vue';
import { useI18n } from 'vue-i18n';
import type { IdeaContent } from '@/services/ideaDrafts';
import { pocketPlan, type PocketFields } from '@/services/pocketReturn';
import { compileIdea } from '@/services/ideaFile';

const props = defineProps<{base?:PocketFields; working:Required<IdeaContent>; incoming:PocketFields; pasted?:boolean}>();
const emit = defineEmits<{transfer:[fields:Pick<IdeaContent,'seed'|'novel'>]}>();
const {t}=useI18n();
const keys = ['seed','novel'] as const;
const plan=computed(()=>pocketPlan(props.working,props.incoming,props.base));
const differences=computed(()=>plan.value.offers);
const selected=ref<string[]>([]);
const chosen=computed(()=>selected.value.filter(k=>differences.value.some(row=>row.key===k)));
const replacement=computed(()=>plan.value.combine(chosen.value));
const fits=computed(()=>keys.every(key=>replacement.value[key].length<=8192));
const valid=computed(()=>fits.value && (replacement.value.novel===props.working.novel || props.working.dialogue!==null ||
  !!compileIdea({...props.working,...replacement.value},props.working.scene)));
type Fields = Pick<IdeaContent,'seed'|'novel'>;
const undo = ref<{before:Fields; after:Fields}>();
watch([() => props.working, () => props.pasted ? undefined : props.incoming], () => {
  undo.value = undefined;
  selected.value = [];
});
watch(() => [props.working.seed,props.working.novel,props.incoming.seed,props.incoming.novel], () => {
  selected.value = [];
  const prev = undo.value;
  if (prev && keys.some(k=>props.working[k] !== prev.after[k])) undo.value = undefined;
});
function apply() {
  if (!valid.value || !chosen.value.length) return;
  const {seed,novel} = props.working;
  undo.value = {before:{seed,novel},after:replacement.value};
  emit('transfer',replacement.value);
}
function restore() {
  if (undo.value) emit('transfer',undo.value.before);
  undo.value = undefined;
}
</script>
<style scoped>
details { color:var(--spark-revision-mark); margin:10px 0; font-size:14px; overflow-wrap:anywhere; }
summary, label,button { cursor:pointer; }
fieldset { padding:0; border:none; margin:8px 0; min-width:0; }
label { display:block; padding:8px 0; }
.pair { display:grid; grid-template-columns:repeat(auto-fit,minmax(min(152px,100%),1fr)); gap:8px; }
.pair div { background:var(--spark-revision-wash); padding:8px; margin-top:6px; cursor:text; }
.pair div+div { background:var(--action-paper); border-inline-start:2px solid var(--spark-revision-mark); }
p { margin:4px 0; color:var(--spark-revision-ink); }
.pair p { white-space:pre-wrap; max-height:14em; overflow:auto; }
button { color:inherit; background:var(--action-paper); padding:6px 12px; border:1px solid var(--spark-revision-rule); border-radius:8px; font:inherit; }
button:disabled { opacity:.5; cursor:default; }
</style>
