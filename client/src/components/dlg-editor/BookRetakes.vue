<template>
  <details v-if="hasTakes" class="book-retakes" :open="filter.open" @toggle="toggle">
    <summary>{{ t('retakes.book') }}</summary>
    <template v-if="filter.open">
      <p role="status">{{ t('retakes.batch',{ drafts:groups.length, n:count }) }}</p>
      <div class="filters">
        <select :value="filter.language" :aria-label="t('recording.language')" @change="setLanguage">
          <option value="">{{ t('recording.allLanguages') }}</option>
          <option v-if="filter.language && !languages.has(filter.language)" :value="filter.language">{{ filter.language }} · 0</option>
          <option v-for="[lang,n] in languages" :key="lang" :value="lang">{{ lang }} · {{ n }}</option>
        </select>
        <select :value="filter.excerpt" :aria-label="t('excerpt.library')" @change="setExcerpt">
          <option value="">{{ t('retakes.every') }}</option>
          <option v-if="filter.excerpt && !groups.length" :value="filter.excerpt">{{ t('retakes.cleared') }}</option>
          <option v-for="{item,rows} in localized" :key="item.id" :value="item.id">
            {{ title(item) }} · {{ rows.length }}
          </option>
        </select>
        <button type="button" :disabled="disabled || !count" @click="download">
          <Download :size="14" />{{ t('retakes.export',{ n:count }) }}
        </button>
      </div>
      <small>{{ t('retakes.scope') }}</small>
      <small>{{ t('retakes.snapshot') }}</small>
      <div class="queue">
        <section v-for="{ item, rows } in visible" :key="item.id">
          <strong>{{ title(item) }}</strong>
          <button v-for="row in rows" :key="row.key + row.language" type="button"
            :disabled="disabled" @click="emit('locate',item,row)">
            <span>{{ row.language }} · {{ recordingTrackTitle(row.track,t) }} ·
              {{ row.index === null ? t('retakes.detached') : t('retakes.line',{n:row.index+1}) }}</span>
            <span>{{ row.speaker || row.previousSpeaker }} {{ row.source || row.previous }}</span>
            <ChevronRight :size="15" />
          </button>
        </section>
        <button v-if="count>limit" type="button" @click="limit+=24">{{ t('novelSearch.more') }}</button>
      </div>
    </template>
  </details>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue';
import { useI18n } from 'vue-i18n';
import { ChevronRight, Download } from '@lucide/vue';
import { recordingTrackTitle, retakePlan, retakeSheet, type Retake } from '@/services/recordingSheet';
import type { SavedExcerpt } from '@/services/excerptDrafts';
import { downloadBlob } from '@/utils/downloadBlob';

const props = defineProps<{ items: SavedExcerpt[]; disabled: boolean }>();
const filter = defineModel<{ open:boolean; language:string; excerpt:string }>('filter',{ required:true });
const emit = defineEmits<{ locate: [item: SavedExcerpt, row: Retake] }>();
const { t } = useI18n();
const limit = ref(24);
const hasTakes = computed(() => props.items.some(item => item.cues?.some(cue => Object.keys(cue.takes).length)));
const plans = computed(() => props.items.flatMap(item => {
  const rows = retakePlan(item).rows;
  return rows.length ? [{ item, rows }] : [];
}));
const languages = computed(() => {
  const totals = new Map<string, number>();
  for (const { rows } of plans.value) for (const { language } of rows) {
    totals.set(language,(totals.get(language) ?? 0) + 1);
  }
  return totals;
});
const localized = computed(() => plans.value.flatMap(({item,rows}) => {
  const selected = filter.value.language ? rows.filter(row => row.language === filter.value.language) : rows;
  return selected.length ? [{ item, rows: selected }] : [];
}));
const groups = computed(() => localized.value.filter(({item}) => !filter.value.excerpt || item.id === filter.value.excerpt));
const count = computed(() => groups.value.reduce((total,group) => total + group.rows.length,0));
const visible = computed(() => {
  let left = limit.value;
  const entries: { item: SavedExcerpt; rows: Retake[] }[] = [];
  for (const { item, rows } of groups.value) {
    if (left <= 0) break;
    entries.push({ item, rows: rows.slice(0,left) });
    left -= rows.length;
  }
  return entries;
});
function title(item: SavedExcerpt) {
  return item.hit.display_path + ' · ' + t('reviewDesk.location',{ line:item.hit.line, column:item.hit.column }) + ' · v' + item.version + ' · ' + item.id.slice(0,6);
}
function toggle(event: Event) {
  const open = (event.currentTarget as HTMLDetailsElement).open;
  if (open !== filter.value.open) filter.value = { ...filter.value, open };
}
function setLanguage(event: Event) {
  filter.value = { ...filter.value, language:(event.target as HTMLSelectElement).value, excerpt:'' };
}
function setExcerpt(event: Event) {
  filter.value = { ...filter.value, excerpt:(event.target as HTMLSelectElement).value };
}
watch(() => filter.value, () => { limit.value=24; });
function download() {
  const sheets = groups.value.map(({item,rows}) => retakeSheet(item,rows,false,filter.value.language,''));
  downloadBlob(new Blob([JSON.stringify(sheets,null,2)], {type:'application/json'}),'SparkArc.book-retakes.json');
}
</script>

<style scoped>
.book-retakes { margin-block:8px; padding:8px 12px; background:linear-gradient(110deg,var(--spark-revision-wash),transparent); }
summary,button { color:var(--spark-revision-mark); cursor:pointer; }
small,strong { display:block; overflow-wrap:anywhere; }
small { color:var(--spark-text-muted); }
.filters { display:flex; flex-wrap:wrap; gap:8px; margin-block:8px; }
select,button { max-width:100%; min-height:38px; }
select { background:var(--spark-revision-paper); color:inherit; }
button { display:inline-flex; align-items:center; gap:6px; }
.queue { max-height:40dvh; overflow:auto; overscroll-behavior:contain; }
section { margin-block:12px; }
section button { width:100%; display:grid; grid-template-columns:minmax(0,1fr) auto; text-align:start;
  border-bottom:1px solid var(--spark-revision-rule); padding-block:8px; }
section span { grid-column:1; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; }
section span + span { color:var(--spark-revision-ink); }
section svg { grid-column:2; grid-row:1/3; }
</style>
