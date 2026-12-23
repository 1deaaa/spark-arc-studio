<template>
  <!-- 沿用雾港样例的海岸轮廓，让同一个灯塔随分支动作改变。 -->
  <svg viewBox="0 0 1200 620" class="harbor" :class="{ on }" aria-hidden="true">
    <defs>
      <linearGradient :id="sky" x2="0" y2="1">
        <stop stop-color="var(--ink)" />
        <stop offset=".72" stop-color="var(--haze)" />
        <stop offset="1" stop-color="var(--ink)" />
      </linearGradient>
      <linearGradient :id="beam">
        <stop stop-color="var(--route-a)" stop-opacity="0" />
        <stop offset="1" stop-color="var(--light)" stop-opacity=".84" />
      </linearGradient>
    </defs>
    <path :fill="'url(#' + sky + ')'" d="M0 0H1200V620H0z" />
    <circle cx="274" cy="197" r="70" fill="var(--light)" opacity=".78" />
    <path d="M0 427L164 298 283 381 471 341 686 428 1084 339 1200 413V480H0" fill="var(--ink)" opacity=".48" />
    <path d="M0 439H1200V700H0z" fill="var(--ink)" opacity=".42" />
    <path d="M0 405L172 448 269 520 0 623M1200 366L946 396 724 490 1200 590" fill="var(--ink)" />
    <path d="M914 187h55l31 233H884zM903 180h77v14h-77zM941 91l43 39h-86zM910 132h59v47h-59z" fill="var(--ink)" />
    <path d="M180 454h190m-135 23h109m-123 19h72m2 24h88m-83 33h115" stroke="var(--light)" stroke-width="5" opacity=".4" />
    <g v-if="on">
      <path class="ray" d="M0 52L939 151 0 374z" :fill="'url(#' + beam + ')'" />
      <path class="lamp" d="M910 132h59v47h-59z" fill="var(--light)" />
      <path d="M654 467h115m-200 32h104m-35 26h183m-302 28h215m-390 39h270" stroke="var(--route-b)" stroke-width="6" opacity=".7" />
    </g>
  </svg>
</template>

<script setup lang="ts">
import { useId } from 'vue';
defineProps<{ on: boolean }>();
const sky = useId();
const beam = useId();
</script>

<style scoped>
.harbor { display: block; width: 100%; border-radius: var(--spark-radius-sm); }
.on { --haze: color-mix(in srgb, var(--route-a) 58%, var(--route-b)); }
.lamp { filter: drop-shadow(0 0 26px var(--light)); }
@media (prefers-reduced-motion: no-preference) {
  .ray { transform-origin: 939px 151px; animation: sweep .72s ease-out; }
  @keyframes sweep { from { opacity: .2; transform: rotate(-12deg) scaleY(.18); } }
}
</style>
