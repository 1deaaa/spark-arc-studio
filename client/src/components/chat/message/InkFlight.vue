<script setup lang="ts">
import { useId } from 'vue';
defineProps<{ writing: boolean }>();
const ink = useId();
</script>
<template>
  <svg class="ink-flight" :class="{ writing }" viewBox="0 0 340 54" aria-hidden="true" fill="none">
    <defs>
      <filter :id="ink" x="-5%" y="-20%" width="110%" height="140%">
        <feTurbulence baseFrequency=".07 .32" numOctaves="3" seed="18" result="grain" />
        <feDisplacementMap in="SourceGraphic" in2="grain" scale="6" />
      </filter>
    </defs>
    <g :filter="'url(#' + ink + ')'" fill="currentColor">
      <path opacity=".10" d="M6 52Q51 52 89 35L107 39L163 12L208 34L226 29Q254 49 320 53Z" />
      <path opacity=".18" d="M29 53L74 43L95 47L146 28L180 42L205 36L268 54Z" />
      <path opacity=".31" d="M6 54Q63 49 101 42L122 46L161 36L199 46L245 53L191 52L125 50Z" />
      <circle cx="127" cy="23" r="12" fill="var(--spark-danger)" opacity=".34" />
    </g>
    <g class="flock" stroke="currentColor" stroke-width="1.35" stroke-linecap="round">
      <path d="M184 12Q192 13 194 19Q196 10 207 9" />
      <path opacity=".65" d="M209 22Q214 21 217 25Q221 19 229 19" />
      <path opacity=".5" d="M225 10Q229 10 231 13Q234 9 239 8" />
    </g>
    <path
      class="breeze"
      pathLength="100"
      d="M3 42Q64 51 109 23T199 29T324 11"
      stroke="currentColor"
      opacity=".55"
      stroke-linecap="round"
    />
  </svg>
</template>
<style scoped>
.ink-flight {
  width: clamp(146px, 27cqw, 340px);
  height: 100%;
  color: var(--spark-primary);
  pointer-events: none;
}
.flock {
  transform-origin: 194px 19px;
  transition: transform 1.4s var(--ease-paper);
}
.chat-panel-header:hover .flock {
  transform: translate(9px, -3px) rotate(-4deg);
}
.breeze {
  visibility: hidden;
  stroke-dasharray: 12 89;
  stroke-dashoffset: 14;
}
.writing .breeze {
  visibility: visible;
  animation: gust 3.5s ease-in-out infinite;
}
.writing .flock {
  animation: soar 5s ease-in-out infinite alternate;
}
@keyframes gust {
  to {
    stroke-dashoffset: -87;
  }
}
@keyframes soar {
  from {
    transform: translate(-5px, 4px);
  }
  to {
    transform: translate(12px, -5px);
  }
}
@media (prefers-reduced-motion: reduce) {
  .ink-flight * {
    animation: none !important;
    transition: none;
  }
}
</style>
