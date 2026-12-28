<template>
  <div class="exchange">
    <span v-for="(change, i) in changes" :key="i" :class="{ gain: change.delta > 0 }">
      <component :is="change.delta > 0 ? HandCoins : HandHelping" :size="16" aria-hidden="true" />
      <span>{{ change.item }}</span>
      <b>{{ change.delta > 0 ? '+1' : '−1' }}</b>
    </span>
  </div>
</template>

<script setup lang="ts">
import { HandCoins, HandHelping } from '@lucide/vue';
defineProps<{ changes: { item: string; delta: number }[] }>();
</script>

<style scoped>
.exchange { display: flex; justify-content: center; flex-wrap: wrap; gap: 6px 10px; margin-block: 10px; }
.exchange > span {
  --direction: -1;
  position: relative; isolation: isolate; display: inline-flex; align-items: center; gap: 8px;
  padding: 7px 13px; color: var(--route-b); font-size: 15px;
  animation: settle .42s cubic-bezier(.2,.8,.2,1) both;
}
.exchange > span::before {
  content: ''; position: absolute; inset: 0; z-index: -1; opacity: .15;
  background: linear-gradient(100deg, transparent, currentColor 19% 68%, transparent);
  clip-path: polygon(2% 13%, 35% 5%, 76% 10%, 98% 3%, 96% 43%, 100% 87%, 61% 94%, 32% 88%, 0 98%, 4% 59%);
}
.exchange > .gain { --direction: 1; color: var(--route-a); }
span + .gain { animation-delay: .14s; }
svg, b { flex: none; }
@keyframes settle {
  from { opacity: 0; transform: translate(calc(var(--direction) * 12px), 4px) rotate(calc(var(--direction) * 3deg)); }
  to { opacity: 1; transform: none; }
}
@media (prefers-reduced-motion: reduce) { .exchange > span { animation: none; } }
</style>
