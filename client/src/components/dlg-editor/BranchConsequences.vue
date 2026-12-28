<template>
  <section class="consequences">
    <header><GitFork :size="16" />{{ t('consequence.title') }}</header>
    <small>{{ t('consequence.hint') }}</small>
    <article v-for="(branch, i) in branches" :key="i">
      <button type="button" class="heading" :aria-expanded="selected === i" @click="selected = selected === i ? -1 : i">
        <b>{{ String.fromCharCode(65 + i) }}</b>
        <span>{{ branch.label || t('excerpt.choice') }}</span>
        <ChevronDown :size="16" />
      </button>
      <div v-if="selected === i" class="edit">
        <div class="triptych">
          <details v-if="novel" open>
            <summary>{{ t('three.page') }}</summary>
            <p>{{ novel }}</p>
          </details>
          <div>
            <small>{{ t('three.stage') }}</small>
            <p v-if="dialogue && dialogue !== novel">{{ dialogue }}</p>
            <label>{{ t('excerpt.outcome') }}
              <textarea ref="outcomeFields" rows="2" maxlength="2048" :value="branch.outcome" @input="update(i,{ outcome:($event.target as HTMLTextAreaElement).value })"/>
            </label>
          </div>
          <div>
            <small>{{ t('three.player') }}</small>
            <strong>{{ branch.label }}</strong>
            <p>{{ branch.consequence ? summary(branch.consequence) : t('three.words') }}</p>
            <button type="button" @click="emit('preview',i)" :disabled="!branch.outcome.trim() || !branch.label.trim() || (!!branch.consequence && !validConsequence(branch.consequence))">
              <Play :size="14" />{{ t('three.try') }}
            </button>
          </div>
        </div>
        <RevealTiming :branch="branch" @change="update(i, $event)" />
        <label v-if="lighting" class="toggle">
          <input type="checkbox" :checked="branch.lightMain" @change="update(i, { lightMain: !branch.lightMain })" />
          {{ t(branch.consequence ? 'consequence.light' : 'ideaStage.light') }}
        </label>
        <template v-if="branch.consequence">
          <label>{{ t('consequence.wait') }}
            <input maxlength="48" :value="branch.consequence.event" :placeholder="t('consequence.eventSample')"
              @input="edit(i, 'event', $event)" />
          </label>
          <label>{{ t('consequence.after') }}
            <textarea rows="2" maxlength="2048" :value="branch.consequence.text"
              :placeholder="t('consequence.textSample')" @input="edit(i, 'text', $event)" />
          </label>
          <div class="trade">
            <label v-for="key in (['cost', 'reward'] as const)" :key="key">
              {{ t('consequence.' + key) }}
              <input maxlength="48" :value="branch.consequence[key]" :placeholder="t('consequence.' + key + 'Sample')"
                @input="edit(i, key, $event)" />
            </label>
          </div>
          <template v-if="branch.consequence.cost.trim()">
            <label class="toggle">
              <input type="checkbox" :checked="owned.has(branch.consequence.cost.trim())"
                @change="requireItem(branch.consequence.cost.trim(), ($event.target as HTMLInputElement).checked)" />
              {{ t('inventoryTrial.require', {item:branch.consequence.cost.trim()}) }}
            </label>
            <small v-if="!owned.has(branch.consequence.cost.trim())">{{ t('consequence.inventory') }}</small>
          </template>
          <QuestEditor :quest="branch.consequence.quest" @change="setQuest(i,$event)" />
          <ConsequenceTrial v-if="branch.consequence.quest || owned.has(branch.consequence.cost.trim()) || branch.consequence.event.trim()"
            :event-only="!branch.consequence.quest && !owned.has(branch.consequence.cost.trim())"
            :draft="draft" :index="i" :change="branch.consequence" @revise="reviseOutcome" />
          <small role="status" v-if="!validConsequence(branch.consequence)">{{ t('consequence.invalid') }}</small>
          <button type="button" class="muted" @click="remove(i)">{{ t('consequence.remove') }}</button>
        </template>
        <button v-else type="button" class="add" @click="update(i, { consequence: { cost: '', reward: '', event: '', text: '' } })">
          <Plus :size="15" />{{ t('consequence.add') }}
        </button>
      </div>
      <small class="recap" v-else-if="branch.consequence">{{ summary(branch.consequence) }}</small>
    </article>
  </section>
</template>

<script setup lang="ts">
import { computed, nextTick, ref } from 'vue';
import QuestEditor from './QuestEditor.vue';
import RevealTiming from './RevealTiming.vue';
import ConsequenceTrial from './ConsequenceTrial.vue';
import { useI18n } from 'vue-i18n';
import { ChevronDown, GitFork, Plus, Play } from '@lucide/vue';
import { validConsequence, ownedItems, type CompiledExcerpt, type StageBranch, type Consequence } from '@/services/excerptScene';

defineProps<{ draft?:CompiledExcerpt|null; lighting?: boolean; novel?:string; dialogue?:string }>();
const emit = defineEmits<{preview:[index:number]}>();
const branches = defineModel<StageBranch[]>({ required: true });
const selected = ref(-1);
defineExpose({
  selectBranch(index:number) { selected.value=index; },
  async reviseBranch(index:number) {
    selected.value=index;
    await nextTick();
    reviseOutcome();
  },
});
const outcomeFields = ref<HTMLTextAreaElement[]>([]);
function reviseOutcome() {
  const field = outcomeFields.value[0];
  if (!field) return;
  // 试演停在即时结果的最后一句，作者可把过早透露的结果留给条件满足以后。
  const end = field.value.trimEnd().length;
  const start = field.value.lastIndexOf('\n', end-1) + 1;
  field.focus({preventScroll:true});
  field.setSelectionRange(start,end);
  field.scrollIntoView({block:'center'});
}
const owned = computed(() => ownedItems(branches.value));
function requireItem(item:string, required:boolean) {
  branches.value = branches.value.map(branch => {
    const c = branch.consequence;
    if (!c || c.cost.trim() !== item) return branch;
    return { ...branch, consequence:{ ...c, owned:required || undefined } };
  });
}
const { t } = useI18n();
function update(index: number, patch: Partial<StageBranch>) {
  branches.value = branches.value.map((branch, i) => i === index ? { ...branch, ...patch } : branch);
}
function setQuest(index:number,quest:Consequence['quest']) {
  update(index,{consequence:{...branches.value[index].consequence!,quest}});
}
function edit(index: number, key: Exclude<keyof Consequence,'owned'|'quest'>, event: Event) {
  const value = (event.target as HTMLInputElement).value;
  const consequence = { ...branches.value[index].consequence!, [key]:value };
  if (!consequence.cost.trim()) delete consequence.owned;
  update(index, { consequence });
}
function remove(index: number) {
  const change = branches.value[index].consequence;
  if (change && Object.values(change).some(Boolean) && !window.confirm(t('consequence.confirm'))) return;
  update(index, { consequence: undefined });
}
function summary(item: Consequence) {
  if (!validConsequence(item)) return t('consequence.invalid');
  return [item.quest && t('quest.'+item.quest.step)+' · '+item.quest.name, item.event, item.cost && '−1 ' + item.cost, item.reward && '+1 ' + item.reward].filter(Boolean).join(' · ') || item.text;
}
</script>

<style scoped>
.triptych { display:grid; gap:10px; margin:0 0 12px 6px; padding-left:15px; border-left:1px dashed var(--spark-revision-rule); }
.triptych > * { position:relative; min-width:0; }
.triptych > *::before { content:''; position:absolute; left:-19px; top:8px; width:6px; height:6px; background:var(--spark-revision-paper); border:1px solid var(--spark-revision-mark); transform:rotate(45deg); }
.triptych p { white-space:pre-wrap; max-height:9em; overflow:auto; margin:5px 0; }
.triptych small,summary { color:var(--spark-revision-mark); display:block; }
.triptych button { color:var(--spark-primary); }
summary { cursor:pointer; }
.consequences { display: grid; gap: 8px; min-width: 0; overflow-wrap: anywhere; }
header, button, .toggle { display: flex; align-items: center; gap: 8px; }
header { font-weight: 600; }
article { border-top: 1px solid var(--spark-revision-rule); min-width: 0; }
button { font: inherit; color: inherit; cursor: pointer; border: none; background: transparent; padding: 6px 0; }
.heading { width: 100%; text-align: start; padding-block: 11px; }
.heading span { flex: 1; }
.heading svg { transition: transform .22s; }
.heading[aria-expanded=true] svg { transform: rotate(180deg); }
b { color: var(--spark-revision-mark); padding: 2px 7px; background: linear-gradient(120deg, var(--wash), transparent); }
.edit, label { display: grid; gap: 6px; min-width: 0; }
.edit { padding: 0 4px 10px 24px; gap: 10px; }
.trade { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px; }
input:not([type=checkbox]), textarea { background: transparent; color: inherit; font: inherit; font-size: 16px;
  min-width: 0; border: 0; border-bottom: 1px solid var(--spark-revision-rule); padding: 6px 0; resize: vertical; }
textarea { line-height: 1.6; }
.add { color: var(--action-ink); }
small, p, .muted { margin: 0; font-size: 13px; line-height: 1.55; color: var(--spark-text); }
.recap, p { display: -webkit-box; -webkit-line-clamp: 2; -webkit-box-orient: vertical; overflow: hidden; }
.recap { margin: -4px 0 10px 25px; }
@media (prefers-reduced-motion: reduce) { .heading svg { transition: none; } }
</style>
