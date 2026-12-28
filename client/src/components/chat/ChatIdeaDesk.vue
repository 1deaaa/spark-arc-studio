<template>
  <IdeaStage ref="stage" detached :key="revision" :project="creating ? '' : projects.currentProject"
    :create-project="createFromDraft"
    :draft="draft" :novel-mode="projects.currentWorkspaceMode==='novel'"
    :readers="readers" @prepare="prepare" @committed="refreshChapters"/>
</template>

<script setup lang="ts">
import {ideaReaders} from './ideaReaders';
import { computed, ref, watch } from 'vue';
import { getUserId } from '@/services/apiClient';
import { useChatStore } from '@/components/stores/chatStore';
import { useAgentRegistry } from '@/composables/useAgentRegistry';
import { useProjectStore } from '@/components/stores/projectStore';
import { useFileStore } from '@/components/stores/fileStore';
import IdeaStage from './IdeaStage.vue';

// 归属聊天页。第一条消息出现、读取历史和切换角色都会卸载欢迎区，不能一起销毁试演稿。
const emit=defineEmits<{recipient:[id:string]}>();
const projects=useProjectStore();
const chat=useChatStore();
const {registry,load}=useAgentRegistry();
const readers=computed(()=>projects.currentProject ? ideaReaders.flatMap(([id,task])=>{
  const agent=registry.value.find(entry=>entry.key===id && entry.visibleInChat!==false);
  return agent ? [{id,task,name:agent.name,disabled:chat.unavailableReaders.has(id)}] : [];
}) : []);
const draft=defineModel<string>('draft',{required:true});
const stage=ref<InstanceType<typeof IdeaStage>>();
const revision = ref(0);
const creating = ref(false);
// 常规切换隔离各项目。只有从本地试演显式创建时，才允许保留当前试演现场。
watch(() => projects.currentProject, () => {
  if (!creating.value) revision.value++;
}, { flush: 'sync' });

async function createFromDraft(mode: 'novel' | 'script') {
  if (projects.currentProject || creating.value) return;
  const owner = getUserId();
  creating.value = true;
  let created: string | null = null;
  try {
    created = await projects.createProject(mode);
  } finally {
    if (owner !== getUserId() || (projects.currentProject || null) !== created) revision.value++;
    else if (created) void load();
    creating.value = false;
  }
}
function refreshChapters(project:string) {
  if (projects.currentProject===project && projects.currentWorkspaceMode==='novel') {
    void useFileStore().loadFileTree(project,'novel');
  }
}
function prepare(text:string,id:string) {
  draft.value=text;
  if (projects.currentProject) emit('recipient',id);
}
function open(idea?:string) {
  if (creating.value) return;
  if (projects.currentProject) void load();
  stage.value?.open(idea);
}
defineExpose({open});
</script>
