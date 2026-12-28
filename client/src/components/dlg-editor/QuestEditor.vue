<template>
  <section class="quest">
    <button type="button" v-if="!quest" @click="emit('change',{name:'',step:'accept',requires:'',excludes:''})">
      <FlagTriangleRight :size="15" /> {{ t('quest.link') }}
    </button>
    <template v-else>
      <div class="line">
        <select :aria-label="t('quest.step')" :value="quest.step" @change="set('step',$event)">
          <option v-for="key in Object.keys(transitions)" :key="key" :value="key">{{ t('quest.'+key) }}</option>
        </select>
        <input :aria-label="t('quest.name')" maxlength="48" :placeholder="t('quest.name')"
          :value="quest.name" @input="set('name',$event)" />
      </div>
      <div class="progress" aria-live="polite">
        <span>{{ t('quest.'+questStates[transitions[quest.step][0]]) }}</span>
        <ArrowRight :size="17" />
        <b>{{ t('quest.'+questStates[transitions[quest.step][1]]) }}</b>
      </div>
      <small v-if="!validQuest(quest)" role="alert">{{ t('quest.check') }}</small>
      <details>
        <summary>{{ t('quest.dependencies') }}
          <span v-if="quest.requires || quest.excludes"> · {{ [quest.requires,quest.excludes].filter(Boolean).join(' / ') }}</span>
        </summary>
        <label v-for="key in (['requires','excludes'] as const)" :key="key">
          {{ t('quest.'+key) }}
          <input :value="quest[key]" :placeholder="t('quest.other')" maxlength="48" @input="set(key,$event)" />
        </label>
        <small>{{ t('quest.authority') }}</small>
      </details>
      <button type="button" @click="emit('change',undefined)">{{ t('quest.unlink') }}</button>
    </template>
  </section>
</template>
<script setup lang="ts">
import { useI18n } from 'vue-i18n';
import { ArrowRight, FlagTriangleRight } from '@lucide/vue';
import { questStates, transitions, validQuest, type QuestStep } from '@/services/questRules';

const props = defineProps<{quest?:QuestStep}>();
const emit = defineEmits<{change:[quest?:QuestStep]}>();
const {t} = useI18n();
function set(key:keyof QuestStep,event:Event) {
  if (props.quest) emit('change',{...props.quest,[key]:(event.target as HTMLInputElement).value});
}
</script>
<style scoped>
.quest { min-width:0; border-block:1px solid var(--spark-revision-rule); padding:8px 0; }
.line,button,.progress { display:flex; align-items:center; gap:9px; }
.progress { font-size:.92em; margin:10px 0; background:linear-gradient(110deg,transparent,var(--spark-revision-wash),transparent); padding:5px 8px; }
b,summary,button { color:var(--spark-revision-mark); }
button,summary { cursor:pointer; }
input,select,button { min-width:0; font:inherit; color:inherit; border:0; padding:6px 2px; background:none; }
input { flex:1; width:100%; border-bottom:1px solid var(--spark-revision-rule); }
select { max-width:46%; border-radius:6px; padding:6px; background:var(--spark-revision-paper); }
label,small { display:block; margin:8px 0; line-height:1.55; }
button { font-size:.9em; color:var(--spark-revision-mark); }
</style>
