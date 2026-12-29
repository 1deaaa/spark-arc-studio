<template>
  <section class="writing-start" :aria-busy="busy">
    <FolioHeading :scene="novel ? 'synopsis' : 'structure'" :title="project || t('activityBar.production')"
      :hint="hint" />
    <div class="choices">
      <UiButton v-if="!project" type="primary" @click="projects.createProject()">
        <Plus :size="16" />{{ t('components.projectSelector.newProject') }}
      </UiButton>
      <UiButton v-else-if="!ready" :disabled="busy" @click="refresh">
        <RefreshCw :size="16" />{{ t('common.retry') }}
      </UiButton>
      <template v-else>
        <button v-if="target" class="bookmark" :disabled="busy" @click="open(target.path)">
          <component :is="written ? Feather : BookOpen" :size="18" />
          <span>{{ written ? t('novelSearch.lastWritten') : recent ? t('novelSearch.resume') : t('novelSearch.openFirst') }}</span>
          <strong>{{ target.path }}</strong>
          <ArrowRight :size="16" />
        </button>
        <button v-if="written && recent && written.path !== recent.path" type="button" class="bookmark lookup"
          :disabled="busy" @click="open(recent.path)">
          <BookOpen :size="16" />
          <span>{{ t('novelSearch.lastOpened') }}</span>
          <strong>{{ recent.path }}</strong>
          <ArrowRight :size="16" />
        </button>
        <UiButton :type="target ? 'default' : 'primary'" :disabled="busy" @click="open()">
          <Plus :size="16" />{{ t(storyTerminologyKey(scene.workspaceMode,'story','create')) }}
        </UiButton>
      </template>
    </div>
  </section>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue';
import { useI18n } from 'vue-i18n';
import { ArrowRight, BookOpen, Feather, Plus, RefreshCw } from '@lucide/vue';
import { UiButton } from '@/components/controls';
import { useProjectStore } from '@/components/stores/projectStore';
import { useSceneStore } from '@/components/stores/sceneStore';
import { flattenFileTree, useFileStore } from '@/components/stores/fileStore';
import { getUserId } from '@/services/apiClient';
import { storyTerminologyKey } from '@/utils/storyTerminology';
import FolioHeading from '@/components/share/FolioHeading.vue';

const props = defineProps<{ createStory?: () => Promise<void> }>();
const busy = ref(false);
const emit = defineEmits<{ opened: [path: string] }>();
const { t } = useI18n();
const projects = useProjectStore();
const files = useFileStore();
const scene = useSceneStore();
const project = computed(() => projects.currentProject);
const novel = computed(() => scene.workspaceMode === 'novel');
const ready = computed(() => {
  const tree = files.confirmedTree;
  return !!tree && tree.owner === getUserId() && tree.project === project.value
    && tree.format === (novel.value ? 'novel' : 'arc') && !files.recovery;
});
const choosing = computed(() => ready.value && novel.value && !scene.currentFilePath);
const recent = computed(() => choosing.value ? files.resumeChapter(project.value) : null);
const written = computed(() => choosing.value ? files.resumeChapter(project.value, 'written') : null);
const target = computed(() => ready.value
  ? written.value ?? recent.value ?? flattenFileTree(files.fileTree).find(item => item.type === 'story' && item.path)
  : null);
const hint = computed(() => {
  if (!project.value) return t('novelSearch.startProject');
  if (!ready.value) return t('novelSearch.checkDirectory');
  if (target.value) return t('novelSearch.continueDraft');
  return t(novel.value ? 'novelSearch.firstChapter' : 'novelSearch.firstScene');
});

async function refresh() {
  busy.value = true;
  try {
    await files.loadFileTree(project.value, scene.workspaceMode);
  } finally {
    busy.value = false;
  }
}

async function open(path?: string) {
  if (!ready.value || busy.value) return;
  const name = project.value;
  busy.value = true;
  try {
    if (!path && props.createStory) return await props.createStory();
    const selected = path ?? await files.createFile('story', '', {
      title: t(storyTerminologyKey(scene.workspaceMode, 'story', 'promptTitle')),
      message: t(storyTerminologyKey(scene.workspaceMode, 'story', 'promptMessage')),
    });
    if (!selected || !ready.value || name !== project.value) return;
    await files.setCurrentFile(name, selected, true);
    if (name === project.value && scene.currentFilePath === selected) emit('opened', selected);
  } finally {
    busy.value = false;
  }
}
</script>

<style scoped>
.writing-start { width:min(94%,720px); margin:clamp(14px,7vh,84px) auto; overflow-wrap:anywhere; }
.choices { display:flex; align-items:center; flex-wrap:wrap; gap:12px; padding:12px 4%; }
.bookmark {
  display:grid; grid-template-columns:auto minmax(0,1fr) auto; gap:3px 12px;
  align-items:center; flex:1 1 235px; min-width:0; padding:12px 16px;
  color:var(--spark-revision-mark); font:inherit; text-align:start;
  border:0; border-block:1px dashed var(--spark-revision-rule); cursor:pointer;
  background:linear-gradient(112deg,transparent,var(--spark-revision-wash) 38%,transparent);
}
.lookup { background:none; color:var(--spark-text-muted); }
.bookmark svg { grid-row:1 / 3; }
.bookmark svg:last-child { grid-column:3; }
.bookmark span { font-size:14px; }
.bookmark strong { grid-column:2; color:var(--spark-text); overflow-wrap:anywhere; }
@media (prefers-reduced-motion:no-preference) {
  .bookmark svg:last-child { transition:transform .2s ease; }
  .bookmark:is(:hover,:focus-visible) svg:last-child { transform:translateX(4px); }
}
</style>
