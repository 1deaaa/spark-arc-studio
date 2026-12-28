<template>
  <nav ref="rail" :aria-label="t('excerpt.title')">
    <button v-for="(key, i) in items" type="button" :key="key" :aria-pressed="i === current"
      @click="current = i">
      {{ t(key) }}
      <span v-if="i === 1 && attention" :title="attention">!</span>
    </button>
    <i aria-hidden="true" :style="{ transform: 'translateX(' + current * 100 + '%)' }"></i>
  </nav>
</template>
<script setup lang="ts">
import { computed, ref, watch } from 'vue';
import { useI18n } from 'vue-i18n';

const props = defineProps<{ excerpt?: boolean; attention?: string }>();
const current = defineModel<number>({ required:true });
const rail = ref<HTMLElement>();
const { t } = useI18n();
const items = computed(() => [
  ...(props.excerpt ? ['studioTask.write','studioTask.shots'] : ['ideaStage.novel','ideaStage.script']),
  'ideaStage.game','studioTask.read',
]);
// 两个工作台在桌面使用独立面板滚动，切换任务时不让长面板的滚动位置盖过新内容。
watch(current, () => {
  const panel = rail.value?.parentElement;
  if (panel && panel.scrollTop) panel.scrollTop = 0;
}, { flush:'post' });
</script>
<style scoped>
nav { position:sticky; top:0; z-index:2; display:grid; grid-template-columns:repeat(4,minmax(0,1fr)); flex-shrink:0;
  background:var(--spark-revision-paper); border-bottom:1px solid var(--spark-revision-rule); }
button { font:inherit; font-size:15px; line-height:1.25; min-height:46px; padding:10px 2px; color:inherit; background:none; cursor:pointer;
  border:0; overflow-wrap:anywhere; opacity:.77; transition:opacity .2s; }
button:hover, button[aria-pressed=true] { opacity:1; color:var(--spark-revision-mark); }
button[aria-pressed=true] { font-weight:600; }
button:focus-visible { outline:2px solid var(--spark-revision-mark); outline-offset:-2px; }
span { color:var(--spark-revision-cut); margin-inline-start:4px; font-weight:700; }
i { pointer-events:none; position:absolute; inset:auto auto -2px 0; width:25%; height:6px; background:var(--spark-revision-mark);
  clip-path:polygon(7% 89%,18% 44%,39% 11%,61% 23%,85% 45%,96% 78%,74% 54%,42% 56%,16% 92%,24% 65%); }
@media(prefers-reduced-motion:no-preference) { i { transition:transform .32s cubic-bezier(.18,.74,.24,1); } }
@media(max-width:680px) { nav { position:relative; } button { font-size:14px; } }
</style>
