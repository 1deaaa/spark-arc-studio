
<script setup lang="ts">
import { useMobile } from '../../composables/useMobile';
import { useScriptWriterLogic } from '../../composables/useScriptWriterLogic';
import {workspaceView} from '@/components/layouts/workspaceView';

const Desktop=workspaceView(()=>import('./ScriptWriterDesktop.vue'));
const Mobile=workspaceView(()=>import('../../components/layouts/mobile/MobileWorkspace.vue'));

const { isMobile } = useMobile();
const { initialSync } = useScriptWriterLogic();

// 全局路由与状态同步初始化
initialSync();
</script>

<template>
  <Mobile v-if="isMobile" />
  <Desktop v-else />
</template>
