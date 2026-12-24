<template>
  <ui-button v-if="store.fileFormat === 'arc'" text type="primary" class="entry" @click="open">
    {{ t('arcRefs.title') }}
  </ui-button>
  <ui-modal :show="visible" preset="card" :title="t('arcRefs.title')" style="width:min(94vw,560px)"
    :closable="!saving" :mask-closable="!saving" :close-on-esc="!saving" @update:show="close">
    <ui-spin :show="busy">
      <div v-if="page">
        <strong>{{ t('arcRefs.count', { total: page.total, pending: page.pending }) }}</strong>
        <p>{{ t('arcRefs.hint') }}</p>
        <ui-alert v-if="page.asset_issues" type="warning">
          {{ t('arcRefs.assetIssues', { count: page.asset_issues }) }}
          <ui-button text :disabled="busy" @click="showFirstIssue">{{ t('arcRefs.locate') }} →</ui-button>
        </ui-alert>
        <ui-alert v-if="page.ambiguous_jumps || page.missing_jumps" type="warning">
          {{ t('arcRefs.jumps', { ambiguous: page.ambiguous_jumps, missing: page.missing_jumps }) }}
        </ui-alert>
        <ui-alert v-if="page.blocked_line" type="error">{{ t('arcRefs.blocked', { line: page.blocked_line }) }}</ui-alert>
        <ui-alert v-else-if="!ready && !busy" type="warning">{{ t('arcRefs.stale') }}</ui-alert>
        <div :key="offset" ref="list" class="objects">
          <div v-for="row in page.items" :key="row.line + '-' + row.kind + row.name" class="object">
            <small>{{ row.line }} · {{ t(`arcRefs.${row.kind}`) }}</small>
            <div class="label">
              <ui-ellipsis>{{ row.name }}<template v-if="row.asset?.title"> · {{ row.asset.title }}</template></ui-ellipsis>
              <small v-if="row.asset" class="asset" :class="{ issue: !['id', 'legacy'].includes(row.asset.status) }">
                {{ t(`arcRefs.asset.${row.asset.status}`) }} · {{ row.asset.reference }}
              </small>
            </div>
            <ui-button v-if="row.ref_id" size="tiny" secondary :disabled="!ready || busy" @click="copy(row.ref_id)">
              {{ t('arcRefs.copy') }}
            </ui-button>
            <small v-else>{{ t('arcRefs.pending') }}</small>
          </div>
        </div>
      </div>
      <ui-alert v-if="error" type="error">{{ t(`arcRefs.${error}`) }}</ui-alert>
    </ui-spin>
    <template #footer>
      <div class="controls">
        <ui-button v-if="offset" :disabled="busy" @click="read(Math.max(0, offset - 50))">← {{ t('arcRefs.prev') }}</ui-button>
        <ui-button v-if="page?.next_offset" :disabled="busy" @click="read(page.next_offset)">{{ t('arcRefs.next') }} →</ui-button>
        <ui-button v-if="page?.pending" type="primary" :disabled="!ready || busy" @click="apply">
          {{ t('arcRefs.apply', { count: page.pending }) }}
        </ui-button>
      </div>
    </template>
  </ui-modal>
</template>

<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onDeactivated, ref, shallowRef, watch } from 'vue';
import { UiAlert, UiButton, UiEllipsis, UiModal, UiSpin } from '@/components/controls';
import { useI18n } from 'vue-i18n';
import bus from '@/eventBus';
import { enableObjects, previewObjects, type ObjectPage } from '@/services/sceneReferences';
import { useSceneStore } from '../stores/sceneStore';

const store = useSceneStore();
const { t } = useI18n();
const visible = ref(false);
const busy = ref(false);
const saving = ref(false);
const error = ref('');
const page = shallowRef<ObjectPage>();
const offset = ref(0);
const list = ref<HTMLElement>();

async function showFirstIssue() {
  const first = page.value?.first_asset_issue;
  if (first == null || busy.value) return;
  const start = Math.floor(first / 50) * 50;
  if (offset.value !== start) await read(start);
  await nextTick();
  if (offset.value === start) list.value?.children[first - start]?.scrollIntoView?.({ block: 'center' });
}
const story = computed(() => store._currentStoryIdentity());
const ready = computed(() => page.value?.unit_id && !page.value.blocked_line &&
  error.value !== 'stale' && error.value !== 'reload' && page.value.revision === store.replayRevision());
let generation = 0;
function close() {
  generation++;
  visible.value = busy.value = saving.value = false;
  page.value = undefined;
  offset.value = 0;
}
watch(() => story.value?.key, close);
onDeactivated(close);
onBeforeUnmount(close);

function open() {
  visible.value = true;
  void read(0);
}

async function read(start: number) {
  const current = story.value;
  if (!current) return;
  const request = ++generation;
  busy.value = true;
  error.value = '';
  try {
    const result = await previewObjects(current, start);
    if (generation !== request) return;
    page.value = result;
    offset.value = start;
  } catch {
    if (generation === request) error.value = 'failed';
  } finally {
    if (generation === request) busy.value = false;
  }
}

async function apply() {
  const current = story.value;
  const preview = page.value;
  if (!current || !preview?.unit_id || !ready.value || busy.value) return;
  const request = ++generation;
  saving.value = busy.value = true;
  let saved = false;
  error.value = '';
  try {
    const result = await enableObjects(current, preview.unit_id, preview.revision);
    saved = true;
    if (generation !== request || current.key !== story.value?.key || !ready.value) return;
    await store.loadStory(current.filePath, preview.unit_id);
    if (generation !== request || store.replayRevision() !== result.revision) return;
    saving.value = false;
    await read(offset.value);
  } catch (reason) {
    if (generation === request) error.value = reason instanceof Error && reason.message === '409' ? 'stale' : 'failed';
  } finally {
    if (generation === request) {
      busy.value = saving.value = false;
      if (saved) error.value = 'reload';
    }
  }
}

async function copy(ref_id: string) {
  if (!ready.value) return;
  try {
    await navigator.clipboard.writeText(JSON.stringify({ unit_id: page.value?.unit_id, ref_id }));
    bus.emit('toast', { type: 'success', message: t('arcRefs.copied') });
  } catch {
    error.value = 'copyFailed';
  }
}
</script>

<style scoped>
.entry { margin: 8px 0 16px; }
.objects { max-height: 38vh; overflow: auto; margin-top: 12px; }
.label { display: grid; min-width: 0; padding: 5px 0; }
.asset { overflow-wrap: anywhere; }
.issue { opacity: 1; color: var(--n-warning-color, #c57819); font-weight: 600; }
.object { display: grid; grid-template-columns: auto minmax(0, 1fr) auto; gap: 12px; align-items: center; min-height: 36px; }
small { opacity: .72; font-variant-numeric: tabular-nums; }
.controls { display: flex; flex-wrap: wrap; gap: 8px; justify-content: flex-end; }
</style>
