<script setup lang="ts">
import { useId } from 'vue';
defineProps<{ busy: boolean }>();
const ink = useId().replace(/[^a-zA-Z0-9_-]/g, '');
</script>

<template>
  <svg class="lantern" :class="{ busy }" viewBox="0 0 96 96" aria-hidden="true">
    <defs>
      <filter :id="ink" x="-20%" y="-20%" width="140%" height="140%">
        <feTurbulence type="fractalNoise" baseFrequency=".18" numOctaves="3" seed="13" result="grain"/>
        <feDisplacementMap in="SourceGraphic" in2="grain" scale="5" xChannelSelector="R" yChannelSelector="G"/>
      </filter>
      <linearGradient :id="ink+'wash'" x2=".85" y2="1">
        <stop stop-color="var(--spark-harmonious-a,var(--spark-primary))"/>
        <stop offset=".55" stop-color="var(--spark-primary)"/>
        <stop offset="1" stop-color="var(--spark-text)"/>
      </linearGradient>
    </defs>
    <g :filter="'url(#'+ink+')'">
      <path fill="var(--spark-panel-bg)" d="M7 45Q12 7 48 6T89 46Q86 86 49 89T7 45"/>
      <path fill="currentColor" opacity=".23" d="M5 58Q0 32 21 19T63 8Q96 20 88 57T39 89Q9 83 5 58"/>
      <path fill="currentColor" opacity=".24" d="M16 69Q6 36 32 15Q6 57 57 76L83 54Q73 91 37 85Z"/>
    </g>
    <path fill="none" stroke="currentColor" stroke-width="1.1" d="M15 26C31 -1 74 2 85 35M88 49C91 74 62 95 35 86M25 82Q5 68 8 43"/>
    <g class="quill">
      <path :fill="'url(#'+ink+'wash)'" d="M22 74Q33 62 30 48Q39 50 41 55C33 36 62 33 59 14Q82 38 62 50L75 43Q70 65 37 65Z"/>
      <path fill="var(--spark-panel-bg)" d="M32 68Q51 42 57 40L53 50 64 48Q49 53 32 68"/>
      <path d="M21 76Q45 49 58 42" stroke="currentColor" fill="none" stroke-width="1.7"/>
    </g>
    <g fill="currentColor">
      <path class="flare" d="M29 15Q30 27 40 28Q30 30 28 41Q27 31 17 29Q27 27 29 15"/>
      <path class="flare echo" d="M74 6Q75 13 81 14Q74 15 74 22Q73 16 67 14Q73 13 74 6"/>
      <path class="drop" d="M9 27q-6 6 -2 7t2 -7M39 6q3 -5 4 -1t-4 1M82 64q8 -4 5 1t-5 -1"/>
    </g>
  </svg>
</template>
<style scoped>
.lantern { display:block; width:100%; height:100%; overflow:visible; pointer-events:none; }
.quill,.flare,.drop { transform-box:fill-box; transform-origin:center; }
.quill { transform-origin:left bottom; transition:transform .55s cubic-bezier(.2,.9,.25,1.4); }
:global(.chat-float-launch:hover) .quill { transform:rotate(-9deg) translateY(-2px); }
@media(prefers-reduced-motion:no-preference) {
  .flare { animation:glint 4.8s ease-in-out infinite; }
  .echo { animation-delay:-2s; }
  .drop { animation:lift 4.8s ease-out infinite; }
  .busy .quill { animation:write 1.4s ease-in-out infinite; }
  .busy .flare { animation-duration:1.5s; }
}
@keyframes glint { 0%,72%,100% {opacity:.72;transform:scale(.8)} 84% {opacity:1;transform:scale(1.14) rotate(14deg)} }
@keyframes lift { 0%,55%,100% {opacity:0} 65% {opacity:.9} 90%,100% {opacity:0;transform:translate(3px,-9px)} }
@keyframes write { 35% { transform:rotate(-6deg) } 60% {transform:translate(3px,1px) rotate(2deg)} }
</style>
