<script setup lang="ts">
import { useId } from 'vue';

defineProps<{ busy: boolean }>();
const id = useId();
</script>

<template>
  <svg class="lantern" :class="{ busy }" viewBox="0 0 100 100" aria-hidden="true">
    <defs>
      <radialGradient :id="id + 'light'" cx=".47" cy=".7" r=".69">
        <stop stop-color="#fffcec" />
        <stop offset=".43" stop-color="var(--light)" />
        <stop offset=".78" stop-color="var(--glass)" />
        <stop offset="1" stop-color="var(--metal)" />
      </radialGradient>
      <radialGradient :id="id + 'air'">
        <stop stop-color="var(--light)" stop-opacity=".74" />
        <stop offset="1" stop-color="currentColor" stop-opacity="0" />
      </radialGradient>
      <filter :id="id + 'ink'" x="-20%" y="-20%" width="140%" height="140%">
        <feTurbulence baseFrequency=".16 .25" numOctaves="3" seed="15" result="n" />
        <feDisplacementMap in="SourceGraphic" in2="n" scale="5" xChannelSelector="R" yChannelSelector="G" />
      </filter>
      <path :id="id + 'glint'" d="M0 -9Q1 -1 6 0Q1 1 0 9Q-1 1 -6 0Q-1 -1 0 -9" />
    </defs>
    <circle cx="50" cy="51" r="48" fill="var(--paper)" opacity=".87" />
    <g :filter="'url(#' + id + 'ink)'">
      <path
        fill="currentColor"
        opacity=".19"
        d="M5 62Q-3 23 36 9L25 18Q61 -6 84 21L79 20Q106 46 86 77L88 71Q67 105 28 88L31 92Q9 83 5 62"
      />
      <path fill="currentColor" opacity=".53" d="M9 54Q12 85 50 93Q9 87 9 54M27 14Q73 -11 94 38Q70 0 27 14" />
    </g>
    <circle class="breath" cx="50" cy="51" r="49" :fill="'url(#' + id + 'air)'" />
    <g
      class="pendant"
      stroke="var(--metal)"
      stroke-width="1.9"
      stroke-linecap="round"
      stroke-linejoin="round"
    >
      <path d="M45 23C34 4 65 4 55 23M34 39Q14 53 33 74M66 39Q86 53 67 74" fill="none" />
      <path d="M34 38Q23 56 36 72Q50 78 64 72Q77 57 66 38Z" :fill="'url(#' + id + 'light)'" />
      <path d="M37 43Q31 53 36 60M64 44L66 50" stroke="#fff" fill="none" opacity=".85" stroke-width="3" />
      <g class="flame" stroke="none">
        <path fill="var(--ember)" d="M50 69C35 67 43 52 50 44Q48 52 55 55L56 49C66 61 58 68 50 69" />
        <path fill="#ffffeb" d="M50 68Q44 65 51 55Q59 65 50 68" />
      </g>
      <path
        fill="var(--metal)"
        d="M33 71Q50 75 67 71L72 79Q50 87 28 79ZM28 39L39 29H61L72 39Q53 43 28 39M40 28L42 20H58L60 28Z"
      />
      <path
        stroke="var(--light)"
        fill="none"
        stroke-width="1.4"
        d="M43 25H47M52 25H56M35 37L47 38M35 77Q48 81 61 77"
      />
      <path stroke="currentColor" fill="none" d="M28 36Q18 50 34 61L64 42M72 36Q82 50 66 61" opacity=".55" />
    </g>
    <g fill="var(--spark-primary)">
      <use class="glint" :href="'#' + id + 'glint'" x="78" y="24" />
      <use class="glint second" :href="'#' + id + 'glint'" x="16" y="58" />
      <circle
        v-for="i in 5"
        :key="i"
        class="mote"
        :cx="i % 2 ? 16 + i : 78 + i"
        :cy="65 - i * 5"
        r="1.8"
        :style="{ animationDelay: -i * 0.73 + 's' }"
      />
    </g>
  </svg>
</template>

<style scoped>
.lantern {
  --metal: color-mix(in oklab, var(--spark-primary) 52%, var(--spark-text));
  --glass: color-mix(in oklab, var(--spark-primary) 44%, #fff);
  --light: color-mix(in oklab, #ffdb94 86%, var(--spark-primary));
  --ember: color-mix(in oklab, #ea6d30 88%, var(--spark-primary));
  width: 100%;
  height: 100%;
  pointer-events: none;
  overflow: visible;
  filter: drop-shadow(0 3px 4px color-mix(in oklab, var(--metal) 15%, transparent));
}
.pendant {
  transform-origin: 50px 11px;
  animation: sway 6s infinite ease-in-out alternate;
}
.flame {
  transition: scale 0.42s var(--ease-paper);
  transform-origin: 50px 68px;
  animation: kindle 1.9s ease-in-out infinite alternate;
}
.breath {
  transform-origin: center;
  animation: halo 3.7s infinite alternate ease-in-out;
}
.glint {
  transform-box: fill-box;
  transform-origin: center;
  animation: gleam 4.4s ease-in-out infinite;
}
.second {
  animation-delay: -2.4s;
}
.mote {
  animation: rise 4.7s infinite ease-in-out;
}
.busy .mote {
  animation-duration: 1.6s;
  fill: var(--ember);
}
.busy .breath {
  animation-duration: 0.9s;
}
.chat-float-launch:hover .pendant {
  animation: swing 0.92s var(--ease-paper) both;
}
.chat-float-launch:hover .flame {
  scale: 1.18;
}
@keyframes sway {
  from {
    transform: rotate(-3deg);
  }
  to {
    transform: rotate(3deg);
  }
}
@keyframes swing {
  20% {
    transform: rotate(-11deg);
  }
  48% {
    transform: rotate(7deg);
  }
  72% {
    transform: rotate(-3deg);
  }
  100% {
    transform: rotate(0);
  }
}
@keyframes kindle {
  0% {
    transform: skewX(-4deg) scale(0.93, 1.04);
  }
  48% {
    transform: skewX(5deg) scale(1, 0.86);
  }
  100% {
    transform: skewX(-2deg) scale(0.94, 1.11);
  }
}
@keyframes halo {
  from {
    transform: scale(0.84);
    opacity: 0.6;
  }
  to {
    transform: scale(1.15);
    opacity: 1;
  }
}
@keyframes gleam {
  0%,
  100% {
    opacity: 0.3;
    transform: scale(0.48);
  }
  50% {
    opacity: 1;
    transform: scale(1) rotate(15deg);
  }
}
@keyframes rise {
  0% {
    opacity: 0;
    transform: translate(0, 12px);
  }
  46% {
    opacity: 0.95;
  }
  100% {
    opacity: 0;
    transform: translate(6px, -21px);
  }
}
@media (prefers-reduced-motion: reduce) {
  .lantern * {
    animation: none !important;
  }
  .mote {
    opacity: 0;
  }
}
</style>
