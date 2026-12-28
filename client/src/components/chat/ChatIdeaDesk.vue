<template>
  <IdeaStage ref="stage" detached :key="projects.currentProject" :project="projects.currentProject"
    :draft="draft" :novel-mode="projects.currentWorkspaceMode==='novel'"
    :readers="readers" @prepare="prepare" @committed="refreshChapters"/>
</template>

<script setup lang="ts">
import {ideaReaders} from './ideaReaders';
import { computed, ref } from 'vue';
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
  if (projects.currentProject) void load();
  stage.value?.open(idea);
}
defineExpose({open});
</script>
