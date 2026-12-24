<template>
  <div class="project-switch">
    <UiSelect
      filterable
      :value="projectStore.currentProject"
      :options="projectOptions"
      :render-label="renderProjectLabel"
      :placeholder="t('components.projectSelector.project')"
      @update:value="onProjectChange"
    />
    <UiPopover placement="bottom-start" trigger="click">
      <template #trigger
        ><UiButton quaternary circle :aria-label="t('paper.more')"><Ellipsis :size="17" /></UiButton
      ></template>
      <div class="project-actions">
        <StoryTagsPanel emphasized />
        <UiButton quaternary @click="handleRenameProject"
          ><SquarePen />{{ t('components.projectSelector.renameCurrentProject') }}</UiButton
        >
        <UiButton quaternary @click="handleDeleteProject"
          ><Trash />{{ t('components.projectSelector.deleteCurrentProject') }}</UiButton
        >
      </div>
    </UiPopover>
  </div>
</template>
<script setup lang="ts">
import { onMounted, computed, h } from 'vue';
import { useI18n } from 'vue-i18n';
import { UiPopover, UiSelect, UiButton, UiIcon, useDialog, type SelectOption } from '@/components/controls';
import { BookOpen, Clapperboard, Ellipsis, SquarePen, Trash } from '@lucide/vue';
import { useProjectStore } from '../stores/projectStore';
import { useFileStore } from '../stores/fileStore';
import bus from '@/eventBus';
import StoryTagsPanel from '../share/StoryTagsPanel.vue';

type ProjectWorkspaceMode = 'script' | 'novel';

const { t } = useI18n();
const dialog = useDialog();

const projectStore = useProjectStore();
const fileStore = useFileStore();
const projectOptions = computed(() =>
  projectStore.projects.map((p) => ({
    label: p,
    value: p,
    mode: projectStore.projectMode(p),
  })),
);

const currentProjectMode = computed<ProjectWorkspaceMode>(() =>
  projectStore.projectMode(projectStore.currentProject),
);
const currentProjectModeIcon = computed(() => getProjectModeIcon(currentProjectMode.value));

function getProjectModeIcon(mode: string | undefined) {
  return mode === 'novel' ? BookOpen : Clapperboard;
}

function renderProjectLabel(option: SelectOption) {
  const mode = option.mode === 'novel' ? 'novel' : 'script';
  const icon = getProjectModeIcon(mode);
  return h(
    'div',
    {
      class: 'project-option-label',
      style: {
        display: 'inline-flex',
        alignItems: 'center',
        gap: '8px',
        minWidth: '0',
        lineHeight: '1.2',
      },
    },
    [
      h(
        UiIcon,
        {
          class: ['project-option-mode-icon', `is-${mode}`],
          size: 16,
          style: {
            color: 'var(--spark-primary)',
            flex: '0 0 auto',
            transform: 'translateY(1.5px)',
          },
        },
        { default: () => h(icon) },
      ),
      h(
        'span',
        {
          class: 'project-option-name',
          style: {
            minWidth: '0',
            overflow: 'hidden',
            textOverflow: 'ellipsis',
            whiteSpace: 'nowrap',
          },
        },
        String(option.label ?? ''),
      ),
    ],
  );
}

async function onProjectChange(projectId) {
  await projectStore.setCurrentProject(projectId);
  await fileStore.loadFileTree(projectId);
}

async function handleRenameProject() {
  if (!projectStore.currentProject) return;
  const newName = await new Promise<unknown>((resolve) =>
    bus.emit('prompt', {
      title: t('components.projectSelector.renameProject'),
      message: t('components.projectSelector.renamePrompt', { project: projectStore.currentProject }),
      defaultValue: projectStore.currentProject,
      resolve,
    }),
  );
  if (typeof newName === 'string' && newName.trim()) {
    await projectStore.renameCurrentProject(newName);
  }
}

function handleDeleteProject() {
  if (!projectStore.currentProject) return;
  // 第一次确认
  dialog.warning({
    title: t('components.projectSelector.confirmDeleteTitle'),
    content: t('components.projectSelector.confirmDelete', { project: projectStore.currentProject }),
    positiveText: t('common.confirm'),
    negativeText: t('common.cancel'),
    onPositiveClick: () => {
      // 第二次确认
      dialog.error({
        title: t('components.projectSelector.confirmDeleteTitle'),
        content: t('components.projectSelector.confirmDeleteFinal', { project: projectStore.currentProject }),
        positiveText: t('common.delete'),
        negativeText: t('common.cancel'),
        onPositiveClick: () => {
          projectStore.deleteCurrentProject();
        },
      });
    },
  });
}

onMounted(() => {
  projectStore.loadProjects();
});
</script>
<style scoped>
.project-switch {
  display: flex;
  align-items: center;
  min-width: 0;
  width: clamp(164px, 17vw, 264px);
  gap: 2px;
}
.project-actions {
  display: grid;
  gap: 5px;
}
.project-actions button {
  justify-content: start;
}
.project-actions button:last-child {
  color: var(--spark-danger);
}
.project-switch :deep(.ui-select-trigger) {
  border: none;
  background: var(--soft);
}
</style>
