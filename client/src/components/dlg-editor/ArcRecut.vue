<template>
  <ui-button v-if="scene.fileFormat === 'arc'" text type="primary" class="entry" @click="open">
    {{ t('arcCut.title') }}
  </ui-button>
  <ui-modal :show="visible" preset="card" :title="t('arcCut.title')" style="width:min(94vw,760px)"
    @update:show="close">
    <div class="body">
      <p>{{ t('arcCut.hint') }}</p>
      <div class="columns">
        <section>
          <ui-select :value="unit" :options="options" filterable :disabled="busy"
            :placeholder="t('manuscript.source')" @update:value="load" />
          <div class="list" :key="unit">
            <p v-if="!busy && !available.length">{{ t('arcCut.empty') }}</p>
            <label v-for="row in available" :key="row.scene_index" class="row">
              <input type="checkbox" :disabled="busy" :checked="selected.has(key(row))" @change="toggle(row)" />
              <span>{{ row.scene }}<small>{{ row.start }}–{{ row.end }}
                <template v-if="row.targets.length"> → {{ row.targets.join(' · ') }}</template>
              </small></span>
            </label>
          </div>
        </section>
        <section>
          <header>{{ t('arcCut.order', { count: rows.length }) }}
            <ui-button text size="small" :disabled="!rows.length || busy" @click="replace([])">{{ t('arcCut.clear') }}</ui-button>
          </header>
          <div class="list">
            <p v-if="!rows.length">{{ t('arcCut.pick') }}</p>
            <div v-for="(row, index) in rows" :key="key(row)" class="row">
              <b>{{ index + 1 }}</b>
              <span>{{ row.scene }}<small>{{ files.pathsByUnit.get(row.unit_id) }} · {{ row.start }}–{{ row.end }}</small></span>
              <ui-button size="tiny" secondary :aria-label="t('manuscript.up', { title: row.scene })"
                :disabled="busy || !index" @click="move(index, -1)">↑</ui-button>
              <ui-button size="tiny" secondary :aria-label="t('manuscript.down', { title: row.scene })"
                :disabled="busy || index + 1 === rows.length" @click="move(index, 1)">↓</ui-button>
              <ui-button size="tiny" text :aria-label="t('arcCut.remove', { title: row.scene })"
                :disabled="busy" @click="toggle(row)">×</ui-button>
            </div>
          </div>
        </section>
      </div>
      <ui-alert v-if="error" type="error">{{ t(error) }}</ui-alert>
      <ui-alert v-else-if="report" :type="report.digest ? report.issues.length ? 'warning' : 'success' : 'error'">
        <strong>{{ t(report.digest ? 'arcCut.ready' : 'arcCut.blocked') }}</strong>
        <div v-for="(issue, i) in report.issues" :key="i">
          {{ t(`arcCut.${issue.code}`, { scene: issue.scene, target: issue.target }) }}
        </div>
      </ui-alert>
    </div>
    <template #footer>
      <div class="footer">
        <input ref="picker" hidden type="file" accept=".json,application/json" @change="importPlan" />
        <ui-button :disabled="busy" @click="picker?.click()">{{ t('arcCut.import') }}</ui-button>
        <ui-button :disabled="busy || !rows.length" @click="exportPlan">{{ t('arcCut.plan') }}</ui-button>
        <ui-button :loading="busy" :disabled="!rows.length || busy" @click="run()">{{ t('arcCut.check') }}</ui-button>
        <ui-button type="primary" :disabled="busy || !report?.digest" @click="run(report?.digest ?? undefined)">
          {{ t('arcCut.download') }}
        </ui-button>
      </div>
    </template>
  </ui-modal>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, onDeactivated, ref, shallowRef, watch } from 'vue';
import { UiAlert, UiButton, UiModal, UiSelect } from '@/components/controls';
import { useI18n } from 'vue-i18n';
import { cutPlan, readCutPlan, recutArc, sceneSpans, type SceneSpan, type CutReport } from '@/services/arcRecut';
import { downloadBlob } from '@/utils/downloadBlob';
import { useFileStore } from '../stores/fileStore';
import { useSceneStore } from '../stores/sceneStore';

const files = useFileStore();
const scene = useSceneStore();
const { t } = useI18n();
const identity = computed(() => scene._currentStoryIdentity());
const options = computed(() => {
  const tree = files.confirmedTree;
  if (!tree || tree.format !== 'arc' || tree.project !== identity.value?.projectName) return [];
  return Array.from(files.pathsByUnit).flatMap(([value, label]) => label ? [{ label, value }] : []);
});
const visible = ref(false);
const picker = ref<HTMLInputElement>();
const busy = ref(false);
const error = ref('');
const unit = ref('');
const available = shallowRef<SceneSpan[]>([]);
const rows = shallowRef<SceneSpan[]>([]);
const report = shallowRef<CutReport>();
const key = (s: SceneSpan) => s.unit_id + '/' + s.scene_index;
const selected = computed(() => new Set(rows.value.map(key)));
let generation = 0;

function open() {
  visible.value = true;
  const current = options.value.find(option => option.label === identity.value?.filePath) ?? options.value[0];
  if (current) void load(current.value);
}
function close() {
  generation++;
  busy.value = visible.value = false;
  unit.value = '';
  available.value = [];
  replace([]);
}
watch(() => identity.value?.key, close);
onDeactivated(close);
onBeforeUnmount(close);

function replace(next: SceneSpan[]) {
  rows.value = next;
  error.value = '';
  report.value = undefined;
}
function toggle(row: SceneSpan) {
  replace(selected.value.has(key(row)) ? rows.value.filter(r => key(r) !== key(row)) : [...rows.value, row]);
}
function move(index: number, delta: number) {
  const copy = [...rows.value];
  copy.splice(index + delta, 0, ...copy.splice(index, 1));
  replace(copy);
}
async function load(id: string) {
  if (!identity.value) return;
  const request = ++generation;
  unit.value = id;
  available.value = [];
  busy.value = true;
  error.value = '';
  try {
    const result = await sceneSpans(identity.value.projectName, id);
    if (generation !== request) return;
    if (rows.value.some(r => r.unit_id === id && r.revision !== result[0]?.revision)) {
      replace(rows.value.filter(r => r.unit_id !== id));
      error.value = 'arcCut.stale';
    }
    available.value = result;
  } catch {
    if (generation === request) error.value = 'arcCut.failed';
  } finally {
    if (generation === request) busy.value = false;
  }
}
function importPlan() {
  const file = picker.value?.files?.[0];
  if (!file || !picker.value) return;
  picker.value.value = '';
  if (!rows.value.length || window.confirm(t('arcCut.confirm'))) void run(undefined, file);
}
async function run(digest?: string, file?: File) {
  if (!identity.value || busy.value || (!rows.value.length && !file)) return;
  const project = identity.value.projectName;
  const request = ++generation;
  busy.value = true;
  error.value = '';
  try {
    const plan = file ? await readCutPlan(file) : rows.value;
    if (request !== generation) return;
    const result = await recutArc(project, plan, digest);
    if (request !== generation) return;
    if (result instanceof Blob) downloadBlob(result, 'story.zip');
    else {
      if (file) rows.value = result.scenes;
      report.value = result;
    }
  } catch (reason) {
    if (generation !== request) return;
    report.value = undefined;
    error.value = reason instanceof Error && reason.message === '409' ? 'arcCut.stale' : 'arcCut.failed';
  } finally {
    if (generation === request) busy.value = false;
  }
}
function exportPlan() {
  downloadBlob(new Blob([JSON.stringify(cutPlan(rows.value), null, 2)], { type: 'application/json' }), 'cut.json');
}
</script>

<style scoped>
.entry { margin: 8px 0 16px; }
.body { max-height: 60dvh; overflow: auto; overflow-wrap: anywhere; }
p { margin: 0 0 12px; opacity: .8; }
.columns { display: grid; grid-template-columns: 2fr 3fr; gap: 18px; margin-bottom: 14px; }
section { min-width: 0; }
.list { max-height: 35dvh; overflow: auto; margin-top: 8px; }
.row, header, .footer { display: flex; align-items: center; gap: 8px; }
header { height: 34px; justify-content: space-between; font-weight: 600; }
.row { padding: 8px 4px; border-bottom: 1px solid var(--spark-border); }
label { cursor: pointer; }
span { flex: 1; min-width: 0; }
small { display: block; opacity: .7; }
.footer { flex-wrap: wrap; justify-content: flex-end; }
@media (max-width: 620px) {
  .columns { grid-template-columns: 1fr; gap: 8px; }
  .list { max-height: 19dvh; }
}
</style>
