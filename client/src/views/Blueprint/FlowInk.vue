<template>
  <svg ref="ink" aria-hidden="true" class="threads">
    <defs>
      <marker :id="tip" markerWidth="7" markerHeight="7" refX="6" refY="3.5" orient="auto">
        <path d="M0 0L7 3.5 0 7 2 3.5Z" fill="currentColor"/>
      </marker>
    </defs>
    <path v-for="link in links" :key="link.id" :d="link.d" fill="none"
      :marker-end="'url(#'+tip+')'" stroke="currentColor" stroke-width="1.4"
      :stroke-dasharray="link.back ? '4 3' : undefined" />
  </svg>
</template>

<script setup lang="ts">
import { onMounted, onBeforeUnmount, ref, useId, watch } from 'vue';
import type { FlowScene } from './storyFlow';

const props = defineProps<{ scenes: FlowScene[]; targets: Map<string, number> }>();
const ink = ref<SVGSVGElement>();
const tip = 'flow' + useId().replace(/[^a-z0-9]/gi, '');
const links = ref<{ id:string; d:string; back:boolean }[]>([]);
let observer: ResizeObserver | undefined;

// 以文字实际换行后的高度为准。只在尺寸或走向变化时测量，不监听滚动。
function draw() {
  const svg = ink.value;
  if (!svg?.parentElement) return;
  const rows = Array.from(svg.parentElement.querySelectorAll<HTMLElement>('[data-scene]'));
  const width = svg.clientWidth;
  const centers = rows.map(el => el.offsetTop + el.offsetHeight / 2);
  links.value = props.scenes.flatMap((scene, i) => {
    const destinations = new Set(scene.steps.map(step => step.target && props.targets.get(step.target)));
    return [...destinations].flatMap(to => {
      if (typeof to !== 'number' || to < 0 || centers[to] == null || centers[i] == null) return [];
      const y = centers[i] - 6;
      const end = centers[to] + 6;
      const bend = Math.min(width - 2, 18 + Math.abs(to - i) * 11);
      return [{ id:i + '-' + to, back:to <= i,
        d:'M' + width + ' ' + y + ' C' + (width-bend) + ' ' + y + ' ' + (width-bend) + ' ' + end + ' ' + width + ' ' + end }];
    });
  });
}
function observe() {
  observer?.disconnect();
  const parent = ink.value?.parentElement;
  if (!parent) return;
  observer?.observe(parent);
  parent.querySelectorAll('[data-scene]').forEach(el => observer?.observe(el));
  draw();
}
onMounted(() => {
  if (typeof ResizeObserver !== 'undefined') observer = new ResizeObserver(draw);
  observe();
});
watch(() => props.scenes, observe, { flush:'post' });
onBeforeUnmount(() => observer?.disconnect());
</script>
<style scoped>
.threads { position:absolute; left:0; top:0; height:100%; width:calc(var(--gutter) + 4px); overflow:visible; pointer-events:none; color:var(--spark-primary); opacity:.76; }
</style>
