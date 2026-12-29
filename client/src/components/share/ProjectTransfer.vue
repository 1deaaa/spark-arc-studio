<template>
  <input ref="picker" type="file" hidden accept=".spark" @change="selectFile" />
  <UiModal :show="open" :mask-closable="!busy" :close-on-esc="!busy" @update:show="dismiss">
    <UiCard v-if="open" class="package" role="dialog" aria-modal="true"
      :title="t(project ? 'workCopy.export' : 'workCopy.preview')">
      <template v-if="project">
        <h3>{{ project }}</h3>
        <p>{{ t('workCopy.private') }}</p>
      </template>
      <template v-else-if="review">
        <h3>{{ review.name }}</h3>
        <p>{{ t(review.conflict ? 'workCopy.conflict' : 'workCopy.new') }}</p>
        <dl>
          <template v-for="(count, kind) in review.counts" :key="kind">
            <dt>{{ t('workCopy.' + kind) }}</dt><dd>{{ count }}</dd>
          </template>
          <dt>{{ t('workCopy.size') }}</dt><dd>{{ size }}</dd>
        </dl>
        <p :class="{ caution: !review.indexed }">{{ t(review.indexed ? 'workCopy.checked' : 'workCopy.legacy') }}</p>
        <p v-if="review.unknown_count" class="caution">
          {{ t('workCopy.unknown', { n: review.unknown_count }) }} · {{ review.unknown.join('、') }}
        </p>
        <details class="restore">
          <summary>{{ t('workCopy.rehearse') }}</summary>
          <p>{{ t('workCopy.coverage') }}</p>
          <p v-if="report" role="status">{{ t('workCopy.verified',{files:report.files,identities:report.identities}) }}</p>
          <UiButton v-else quaternary :disabled="busy" @click="rehearse">
            {{ t(checking?'workCopy.testing':'workCopy.rehearse') }}
          </UiButton>
        </details>
      </template>
      <p v-else-if="busy" role="status">{{ t('workCopy.checking') }}</p>
      <p v-if="error" role="alert" class="caution">{{ error }}</p>
      <footer>
        <UiButton quaternary :disabled="busy" @click="dismiss">{{ t('common.cancel') }}</UiButton>
        <UiButton v-if="project || review" secondary type="primary" :disabled="checking" :loading="busy && !checking" @click="confirm">
          {{ t(project ? 'workCopy.download' : 'workCopy.create') }}
        </UiButton>
        <UiButton v-else-if="error" secondary @click="choose">{{ t('workCopy.choose') }}</UiButton>
      </footer>
    </UiCard>
  </UiModal>
</template>

<script setup lang="ts">
import { computed, ref, shallowRef } from 'vue';
import { useI18n } from 'vue-i18n';
import { UiButton, UiCard, UiModal } from '@/components/controls';
import { useProjectStore } from '@/components/stores/projectStore';
import bus from '@/eventBus';
import {
  exportProjectAsSpark, importProjectFromSpark, previewProjectFromSpark,
  ProjectPackageError, type ImportPreview, rehearseProjectCopy, type RestoreCheck,
} from '@/services/projectService';

const { t } = useI18n();
const store = useProjectStore();
const picker = ref<HTMLInputElement>();
const project = ref('');
const open = ref(false);
const busy = ref(false);
const file = shallowRef<File>();
const review = shallowRef<ImportPreview>();
const error = ref('');
const report = shallowRef<RestoreCheck>();
const checking = ref(false);

async function rehearse() {
  if (!file.value || !review.value || busy.value) return;
  busy.value = checking.value = true;
  error.value = '';
  try {
    report.value = await rehearseProjectCopy(file.value, review.value);
  } catch (reason) {
    if (reason instanceof ProjectPackageError && reason.reason === 'changed') showError(reason);
    else error.value = t('workCopy.testFailed');
  } finally {
    busy.value = checking.value = false;
  }
}
const size = computed(() => {
  const bytes = review.value?.bytes ?? 0;
  return bytes < 1024 ? bytes + ' B' : bytes < 1048576
    ? Math.ceil(bytes / 1024) + ' KiB' : (bytes / 1048576).toFixed(1) + ' MiB';
});

function dismiss() {
  if (busy.value) return;
  open.value = false;
  report.value = undefined;
  project.value = error.value = '';
  file.value = review.value = undefined;
}
function choose() {
  if (!busy.value) picker.value?.click();
}
function download() {
  if (busy.value) return;
  if (!store.currentProject) {
    bus.emit('toast', { type: 'error', message: t('components.headerToolbar.selectProjectFirst') });
    return;
  }
  project.value = store.currentProject;
  open.value = true;
}
defineExpose({ choose, download });

function showError(reason: unknown) {
  error.value = t('workCopy.' + (reason instanceof ProjectPackageError ? reason.reason : 'failed'));
  review.value = undefined;
  file.value = undefined;
}
async function selectFile() {
  const selected = picker.value?.files?.[0];
  if (!selected || busy.value) return;
  picker.value!.value = '';
  dismiss();
  open.value = busy.value = true;
  try {
    review.value = await previewProjectFromSpark(selected);
    file.value = selected;
  } catch (reason) {
    showError(reason);
  } finally {
    busy.value = false;
  }
}
async function confirm() {
  if (busy.value) return;
  busy.value = true;
  error.value = '';
  try {
    if (project.value) {
      await exportProjectAsSpark(project.value);
      bus.emit('toast', { type: 'success', message: t('components.headerToolbar.exportProjectSuccess') });
    } else if (file.value && review.value) {
      const result = await importProjectFromSpark(file.value, review.value);
      const name = result.projectName;
      bus.emit('toast', { type: 'success', message: t('components.headerToolbar.importProjectSuccess', { name }) });
      if (result.importedStyle?.styleName) {
        bus.emit('toast', { type: 'success', message: t('components.headerToolbar.importProjectStyleRestored', {
          name: result.importedStyle.styleName,
        }) });
      }
      for (const reason of result.warnings ?? []) {
        bus.emit('toast', { type: 'warning', message: t('components.headerToolbar.importProjectWarning', { reason }) });
      }
      // 项目已创建。刷新列表失败时不能让作者重复提交。
      try {
        await store.loadProjects();
        store.setCurrentProject(name);
      } catch {
        bus.emit('toast', { type: 'warning', message: t('workCopy.reload', { name }) });
      }
    }
  } catch (reason) {
    if (project.value) error.value = t('components.headerToolbar.exportProjectFailed');
    else showError(reason);
  } finally {
    busy.value = false;
    if (!error.value) dismiss();
  }
}
</script>

<style scoped>
.package { width:min(29rem, calc(100vw - 24px)); max-height:90dvh; overflow:auto; overflow-wrap:anywhere; }
h3 { margin:0; font-size:1.3rem; color:var(--spark-revision-mark); }
p { line-height:1.65; margin:8px 0; }
dl { display:grid; grid-template-columns:1fr auto; gap:6px 16px; padding:14px; background:linear-gradient(115deg,var(--spark-revision-wash),transparent); border-block:1px solid var(--spark-revision-rule); }
dd { text-align:end; font-variant-numeric:tabular-nums; margin:0; }
.caution { border-inline-start:2px solid var(--spark-revision-mark); padding-inline-start:10px; }
.restore { border-block-start:1px dashed var(--spark-revision-rule); padding-block:.6em; }
.restore summary { cursor:pointer; color:var(--spark-revision-mark); }
footer { display:flex; flex-wrap:wrap; gap:8px; justify-content:flex-end; margin-top:18px; }
</style>
