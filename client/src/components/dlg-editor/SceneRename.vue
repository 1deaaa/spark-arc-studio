<template>
  <ui-button v-if="!headless && store.currentScene" block secondary @click="open(store.currentScene)">
    <ui-ellipsis>{{ store.currentScene.scene }}</ui-ellipsis> · {{ t('sceneRename.title') }}
  </ui-button>
  <SceneRenameDialog v-if="plan && Array.isArray(store.scriptData)" :plan="plan" :scenes="store.scriptData"
    :project="store._currentStoryIdentity()?.projectName"
    @cancel="plan = null" @apply="confirm" />
</template>

<script setup lang="ts">
import { shallowRef, watch, onDeactivated } from 'vue';
import { useI18n } from 'vue-i18n';
import { UiButton, UiEllipsis } from '@/components/controls';
import type { ArcScene } from '@/services/arcParser';
import { applySceneRename, previewSceneRename, type RenamePlan } from '@/services/sceneRename';
import { useSceneStore } from '../stores/sceneStore';
import { useBlueprintStore } from '../stores/blueprintStore';
import bus from '@/eventBus';
import SceneRenameDialog from './SceneRenameDialog.vue';

const props = defineProps<{ headless?: boolean }>();
const emit = defineEmits<{ changed: [file: string, name: string] }>();
const store = useSceneStore();
const blueprint = useBlueprintStore();
const { t } = useI18n();
const plan = shallowRef<RenamePlan | null>(null);
watch(() => store._currentStoryIdentity()?.key, () => { plan.value = null; });
watch(() => store.currentScene, () => { if (!props.headless) plan.value = null; });
onDeactivated(() => { plan.value = null; });

function open(target: ArcScene) {
  if (Array.isArray(store.scriptData)) plan.value = previewSceneRename(store.scriptData, target);
}

async function confirm(name: string, move: boolean[]) {
  const preview = plan.value;
  plan.value = null;
  const scenes = store.scriptData;
  const identity = store._currentStoryIdentity();
  if (!preview || !Array.isArray(scenes) || !identity) return;
  const issue = store.conflict?.key === identity.key ? 'stale' : applySceneRename(scenes, preview, name, move);
  if (issue) {
    bus.emit('toast', { type: 'error', message: t(`sceneRename.${issue}`) });
    return;
  }
  const saved = await store.flushStorySave();
  if (identity.key !== store._currentStoryIdentity()?.key || scenes !== store.scriptData) return;
  const { filePath, projectName } = identity;
  // 重名场景共用的旧布局和画布连线留给旧名称。
  if (saved && !preview.ambiguous && preview.target.scene === name) {
    const linked = await blueprint.renameScene(projectName, filePath, preview.original, name);
    if (!linked && identity.key === store._currentStoryIdentity()?.key) bus.emit('toast', { type: 'warning', message: t('sceneRename.layout') });
  }
  if (identity.key === store._currentStoryIdentity()?.key) emit('changed', filePath, name);
}

defineExpose({ open, plan });
</script>
