<script setup lang="ts">
import { defineAsyncComponent, shallowRef, watch } from 'vue';
import { useRoute } from 'vue-router';
import { fetchWithAuth } from '@/services/apiClient';

// 两种屏幕共用播放器，旋转设备不重新载入作品，也不清空未发送的反馈。
const ScriptPlayer = defineAsyncComponent(() => import('./PlayerDesktop.vue'));
const NovelReader = defineAsyncComponent(() => import('./NovelPlayerReader.vue'));
const route = useRoute();
const target = shallowRef<{ path: string; novel?: { title?: string; description?: string; project_name?: string } }>();

watch(() => route.path, async (path, _, cleanup) => {
  target.value = undefined;
  const controller = new AbortController();
  cleanup(() => controller.abort());
  const version = path.includes('/play/v/') ? 'v/' : '';
  const id = encodeURIComponent(String(route.params.shareId || ''));
  try {
    const response = await fetchWithAuth('/api/play/' + version + id + '/info', { signal: controller.signal });
    const info = response.ok ? await response.json() : undefined;
    if (!controller.signal.aborted) target.value = { path, novel: info?.content_format === 'novel' ? info : undefined };
  } catch {
    // 旧服务或临时故障时以数据接口的实际格式为准。
    if (!controller.signal.aborted) target.value = { path };
  }
}, { immediate: true });
</script>

<template>
  <NovelReader v-if="target?.novel" :key="target.path" :info="target.novel" />
  <ScriptPlayer v-else-if="target" :key="target.path" />
</template>
