<script setup lang="ts">
import {useId} from 'vue';
const id='shore-'+useId();
</script>

<template>
  <svg viewBox="0 0 620 160" preserveAspectRatio="xMidYMax slice" aria-hidden="true" fill="currentColor">
    <defs>
      <filter :id="id">
        <feTurbulence type="fractalNoise" baseFrequency=".047 .13" numOctaves="3" seed="9" result="grain"/>
        <feDisplacementMap in="SourceGraphic" in2="grain" scale="11" xChannelSelector="R" yChannelSelector="G"/>
      </filter>
      <path :id="id+'-ridge'" d="M-10 102Q35 72 58 77L93 54 101 59 120 45 163 66 176 63Q254 117 291 98T380 92L430 68 451 74 512 42 543 53 562 47 640 81V132H-10Z"/>
    </defs>
    <g :filter="'url(#'+id+')'">
      <circle cx="415" cy="59" r="28" opacity=".15"/>
      <use :href="'#'+id+'-ridge'" opacity=".11"/>
      <use :href="'#'+id+'-ridge'" opacity=".12" transform="translate(620 22) scale(-1 .94)"/>
      <path opacity=".16" d="M-8 63Q32 69 74 91L100 88 158 109 245 122H-8ZM635 52L602 81 579 77 523 99 495 104 478 117H635Z"/>
      <path opacity=".17" d="M0 112L158 119 124 126 335 135 0 140ZM620 102L437 119 580 121 400 136 620 134Z"/>
    </g>
    <g class="flight" stroke="currentColor" stroke-linecap="round" fill="none" opacity=".62">
      <path d="M368 39q7-1 9 4 2-7 11-8M346 53q5-1 7 3 1-5 7-6M364 62q4 0 5 3 2-4 6-5"/>
    </g>
    <g class="boat" opacity=".62">
      <path d="M220 120l41-1-7 5h-27zM239 116l1-30q-2 15-15 27zM243 116l-1-21 11 19z"/>
      <path d="M240 85l1 35M201 126h53m-26 4h40" fill="none" stroke="currentColor" stroke-width=".7"/>
    </g>
  </svg>
</template>

<style scoped>
@media (prefers-reduced-motion:no-preference) {
  .flight {animation:drift 16s ease-in-out infinite alternate}
  .boat {animation:float 8s ease-in-out infinite alternate}
}
@keyframes drift {to{transform:translate(-21px,-7px)}}
@keyframes float {to{transform:translate(9px,1px)}}
</style>
