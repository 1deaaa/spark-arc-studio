<template>
  <div class="audit">
    <button ref="trigger" type="button" :aria-expanded="open" :disabled="disabled" @click="open = !open">
      <GitBranch :size="16" />{{ t('adaptationImpact.page') }}
      <ChevronDown :size="14" :class="{ up: open }" />
    </button>
    <div v-if="open" class="sheet">
      <small v-if="partial">{{ t('adaptationImpact.partial') }}</small>
      <p v-if="failed" role="alert">{{ t('adaptationImpact.failed') }}</p>
      <p v-else-if="!rows" role="status">{{ t('adaptationImpact.loading') }}</p>
      <template v-else>
        <div role="status">
          {{ t('adaptationImpact.counts', { checked: rows.checked, total: page.items.length, drafts: rows.drafts }) }}
        </div>
        <small>{{ t('adaptationImpact.scope') }}</small>
        <p v-for="gap in rows.gaps" :key="gap.path">
          {{ gap.path }} · {{ t('adaptationImpact.unchecked', { n: gap.count }) }}
        </p>
        <details v-if="rows.drafts" @toggle="sharing = ($event.target as HTMLDetailsElement).open">
          <summary>{{ t('adaptationImpact.delegate') }}</summary>
          <small>{{ t('adaptationImpact.privacy') }}</small>
          <button type="button" @click="selectAll">{{ t('adaptationImpact.all') }}</button>
          <label v-for="row in rows.affected.filter(item => item.report)" :key="row.index">
            <input v-model="selected" type="checkbox" :value="row.index" />
            {{ row.hit.display_path }} · {{ t('reviewDesk.location', row.hit) }} · {{ row.hit.matched }}
          </label>
          <template v-if="brief">
            <ReadingBrief :text="brief" :disabled="disabled" />
            <button type="button" :disabled="disabled" @click="prepare">{{ t('adaptationImpact.director') }}</button>
            <small v-if="notice" role="status">{{ t(notice) }}</small>
          </template>
        </details>
        <div v-for="row in rows.affected" :key="row.index" class="entry">
          <button type="button" :disabled="disabled" @click="emit('open', row.hit)">
            <BookOpen :size="14" />{{ row.hit.display_path }} · {{ t('reviewDesk.location', row.hit) }}
          </button>
          <p v-if="!row.report">{{ t('adaptationImpact.unverified') }}</p>
          <template v-else>
            <p>{{ row.hit.before }}<mark>{{ row.hit.matched }}</mark>{{ row.hit.after }}</p>
            <strong v-for="rule in row.rules" :key="rule">{{ rule }}</strong>
            <AdaptationImpact :project="project" :hit="row.hit" :checked="row.report" @refresh="refresh" />
          </template>
        </div>
      </template>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, defineAsyncComponent, ref, shallowRef, watch } from 'vue';
import { useI18n } from 'vue-i18n';
import { BookOpen, ChevronDown, GitBranch } from '@lucide/vue';
import type { NovelHit, NovelPage } from '@/services/novelSearch';
import bus from '@/eventBus';
import { adaptationBrief, inspectSearchPage, type ImpactResult, type PassageImpact } from '@/services/excerptDrafts';
import AdaptationImpact from './AdaptationImpact.vue';

const props = defineProps<{ project: string; page: NovelPage; partial: boolean; disabled: boolean }>();
const emit = defineEmits<{ open: [hit: NovelHit] }>();
const { t } = useI18n();
const trigger = ref<HTMLButtonElement>();
const open = ref(false);
const failed = ref(false);
const reload = ref(0);
const results = shallowRef<ImpactResult[]>();
const ReadingBrief = defineAsyncComponent(() => import('./ReadingBrief.vue'));
const selected = ref<number[]>([]);
const sharing = ref(false);
const notice = ref('');
const brief = computed(() => {
  if (!sharing.value || !results.value || !selected.value.length) return '';
  const data = adaptationBrief(props.project, props.page.items, results.value, selected.value, props.partial);
  return data.passages.length ? t('adaptationImpact.prompt') + '\n' + JSON.stringify(data, null, 2) : '';
});
watch(brief, () => { notice.value = ''; });

function selectAll() {
  const indices = rows.value?.affected.filter(row => row.report).map(row => row.index) ?? [];
  selected.value = selected.value.length === indices.length ? [] : indices;
}
function prepare() {
  if (!brief.value || props.disabled) return;
  notice.value = 'voiceEdit.occupied';
  bus.emit('prepare-chat-draft', {
    project: props.project, agent: 'agent_director', text: brief.value,
    accept: () => { notice.value = 'voiceEdit.prepared'; },
  });
}

function refresh() {
  trigger.value?.focus({ preventScroll: true });
  reload.value++;
}

watch([open, () => props.project, () => props.page, reload], async ([visible, project, page], _, cleanup) => {
  selected.value = [];
  sharing.value = false;
  results.value = undefined;
  failed.value = false;
  if (!visible) return;
  const controller = new AbortController();
  cleanup(() => controller.abort());
  try {
    const data = await inspectSearchPage(project, page.items, controller.signal);
    if (!controller.signal.aborted) results.value = data;
  } catch {
    if (!controller.signal.aborted) failed.value = true;
  }
});

const rows = computed(() => {
  if (!results.value) return;
  const drafts = new Set<string>();
  const gaps = new Map<string, { path: string; count: number }>();
  const affected: { hit: NovelHit; index: number; report?: PassageImpact; rules: string[] }[] = [];
  let checked = 0;
  results.value.forEach((row, index) => {
    const hit = props.page.items[index];
    if (typeof row === 'string' || row.status !== 'verified') {
      affected.push({ hit, index, rules: [] });
      return;
    }
    checked++;
    // 来源缺口按稿件计数，同章多次命中不重复累计。
    if (row.unchecked) gaps.set(hit.path, { path: hit.display_path, count: row.unchecked });
    if (!row.uses.length) return;
    const rules = new Set<string>();
    for (const use of row.uses) {
      drafts.add(use.excerpt);
      for (const rule of use.rules) {
        rules.add(t('adaptationImpact.' + rule.field) + ' · ' + rule.name);
      }
    }
    affected.push({ hit, index, report: row, rules: [...rules] });
  });
  return { affected, checked, drafts: drafts.size, gaps: [...gaps.values()] };
});
</script>

<style scoped>
.audit { margin-block: 6px 12px; overflow-wrap: anywhere; }
button { display: inline-flex; align-items: center; gap: 6px; min-height: 38px; text-align: start; color: var(--spark-revision-mark); }
summary { cursor: pointer; color: var(--spark-revision-mark); padding-block: 8px; }
label { display: block; padding-block: 6px; cursor: pointer; }
input { accent-color: var(--spark-revision-mark); }
.up { transform: rotate(180deg); }
.sheet { padding: 10px 14px; background: linear-gradient(115deg,var(--spark-revision-wash),transparent); }
small { display: block; color: var(--spark-text-muted); }
.entry { border-top: 1px solid var(--spark-revision-rule); margin-top: 10px; }
mark, strong { color: var(--spark-revision-mark); background: var(--spark-revision-wash); }
strong { display:inline-block; margin-inline-end: 10px; font-size:.9em; }
p { line-height: 1.75; }
</style>
