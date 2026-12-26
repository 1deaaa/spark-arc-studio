<script setup lang="ts">
import { useId } from 'vue';
defineProps<{ name: string }>();
const ink = useId();
</script>
<template>
  <svg class="motif" viewBox="0 0 100 100" :data-art="name" aria-hidden="true">
    <defs>
      <filter :id="ink" x="-15%" y="-15%" width="130%" height="130%">
        <feTurbulence type="fractalNoise" baseFrequency=".097" numOctaves="3" seed="16" result="stain" />
        <feDisplacementMap in="SourceGraphic" in2="stain" scale="3.3" />
      </filter>
    </defs>
    <g
      :filter="'url(#' + ink + ')'"
      stroke="currentColor"
      stroke-linecap="round"
      stroke-linejoin="round"
      stroke-width="2.7"
      fill="none"
    >
      <path
        class="blot"
        stroke="none"
        d="M9 68Q-4 25 33 21T88 46L78 46Q99 78 69 79L57 90L40 82Q20 91 12 76Z"
      />
      <template v-if="name === 'world'">
        <circle cx="50" cy="49" r="36" class="page" />
        <path
          class="paint"
          d="M47 15L28 21L18 32L25 42L39 46L42 58L53 64L58 82L73 74L69 62L79 47L61 43L52 34L41 36Z"
        />
        <path d="M15 41Q69 68 86 41M37 17Q75 33 63 80M10 72Q39 98 93 51" />
      </template>
      <template v-else-if="name === 'characters'">
        <g
          v-for="(flower, i) in [
            [33, 38, 1],
            [66, 34, 0.9],
            [51, 64, 1.08],
          ]"
          :key="i"
          :transform="'translate(' + flower[0] + ' ' + flower[1] + ') scale(' + flower[2] + ')'"
        >
          <path
            class="page"
            d="M0 0Q-37-2-18-18Q-6-30 0 0Q-3-31 18-20Q31-7 0 0Q36-3 18 17Q3 27 0 0Q-8 32-20 14Q-31 1 0 0Z"
          />
          <path class="paint" d="M0 0L-14-14L0-5L12-13L6 0L15 10L0 5L-16 9Z" />
        </g>
        <path d="M30 68L12 87Q37 89 47 82M63 78L88 85Q87 66 74 62" class="paint" />
      </template>
      <template v-else-if="name === 'engine'">
        <circle cx="50" cy="50" r="34" class="page" />
        <path d="M47 8H54M50 8V16M50 22V27M50 73V79M21 50H27M73 50H79M32 69L44 43L69 29L56 55Z" />
        <path class="paint" d="M32 69L44 43L56 55Z" />
        <circle cx="50" cy="49" r="3" class="page" />
      </template>
      <template v-else-if="name === 'structure'">
        <path class="page" d="M18 22L63 9L81 74L32 87Z" />
        <path class="page" d="M27 16L83 23L75 92L18 84Z" />
        <path d="M35 30L72 35M33 43L70 48M30 55L60 59M29 68L51 71" />
        <path class="paint" d="M62 21L73 22L69 47L64 40L59 44Z" />
      </template>
      <template v-else-if="name === 'style'">
        <path class="page" d="M9 29Q27 1 68 11Q100 20 84 52Q77 67 59 60Q39 56 48 70Q60 92 31 84Q2 72 9 29Z" />
        <circle
          v-for="(a, i) in [
            [27, 32],
            [48, 23],
            [68, 31],
            [25, 56],
          ]"
          :key="i"
          :cx="a[0]"
          :cy="a[1]"
          r="7"
          class="paint"
        />
        <path d="M86 18L62 76L56 72ZM62 76Q65 88 47 93L56 72Z" class="paint" />
      </template>
      <template v-else-if="name === 'production'">
        <path class="page" d="M9 35L36 76L78 82L87 28L53 62Z" />
        <path class="paint" d="M9 35L53 62L36 76ZM36 76L87 28L78 82Z" />
        <path d="M24 44L47 7L72 40L53 62ZM47 7L50 58M11 87H60M69 90H85" />
      </template>
      <template v-else-if="name === 'blueprint'">
        <path class="page" d="M15 23L34 13L64 28L88 12L85 75L60 87L35 73L9 86Z" />
        <path class="paint" d="M34 13L64 28L60 87L35 73Z" />
        <path stroke-dasharray="4 7" d="M18 63Q33 27 47 54T79 35" />
        <path d="M70 29L82 40M70 41L83 28" />
      </template>
      <template v-else-if="name === 'synopsis'">
        <g transform="rotate(-6 50 50)">
          <path class="paint" d="M8 38Q30 34 50 50Q70 34 92 38L90 79Q68 76 50 87Q32 76 10 79Z" />
          <path class="page" d="M15 28Q35 30 50 46Q65 30 85 28L83 70Q65 71 50 82Q35 71 17 70Z" />
          <path class="paint" stroke="none" d="M50 46Q65 30 85 28L83 39Q64 43 50 60Z" />
          <path d="M50 46V82M24 43Q34 45 42 52M25 54Q33 56 38 60M58 60Q68 53 76 52" />
          <path d="M25 25Q36 12 47 18T73 17" stroke-dasharray="3 6" />
          <path class="story-star" fill="currentColor" stroke="none" d="M54 6Q55 18 67 21Q55 22 52 35Q51 23 39 20Q51 19 54 6Z" />
        </g>
      </template>
      <template v-else-if="name === 'letter'">
        <g transform="rotate(-12 50 50)">
          <path class="page" d="M8 22H92V81H8Z" />
          <path class="paint" d="M9 24L50 58L91 24Z" />
          <path d="M8 81L39 49M92 81L60 49" />
          <circle cx="50" cy="56" r="9" fill="currentColor" />
        </g>
      </template>
      <template v-else-if="name === 'dashboard'">
        <path class="page" d="M10 74A41 41 0 1 1 90 74L80 79H20Z" />
        <path class="paint" d="M16 65A35 35 0 0 1 68 24L49 57Z" />
        <path
          d="M17 59L24 57M22 37L28 40M35 25L38 30M50 20V27M67 24L64 30M80 39L74 42M84 58L77 57M32 69H68"
        />
        <g class="needle">
          <path fill="currentColor" d="M43 55L73 32L53 61Z" />
          <circle class="page" cx="49" cy="56" r="6" />
        </g>
        <path d="M24 84H76" />
      </template>
      <template v-else-if="name === 'settings'">
        <g class="cog">
          <path
            class="page"
            d="M40 10H60L63 23L72 27L84 22L94 39L83 48V55L92 64L82 81L69 76L61 81L59 92H40L37 80L29 76L16 81L6 64L16 55V46L6 38L16 21L28 26L38 22Z"
          />
          <circle class="paint" cx="50" cy="51" r="25" />
          <circle class="page" cx="50" cy="51" r="14" />
          <path d="M34 53A17 17 0 0 1 54 34M50 72A21 21 0 0 0 71 51" />
        </g>
      </template>
      <template v-else>
        <path class="paint" d="M20 70Q13 45 41 30L38 41Q49 10 91 6Q88 28 72 38L60 40L66 43Q50 57 28 65Z" />
        <path
          d="M9 92L17 72L24 76L9 92M18 70Q46 45 78 17M21 68L28 75M23 65L30 72M42 50L47 29M51 42L68 31M58 35L62 20M34 57L48 52"
        />
        <circle cx="23" cy="88" r="2" />
      </template>
    </g>
  </svg>
</template>
<style scoped>
.motif {
  display: inline-block;
  flex: none;
  width: 32px;
  height: 32px;
  overflow: visible;
  color: var(--spark-primary);
  transition: transform 0.4s var(--ease-paper);
}
.blot {
  fill: currentColor;
  opacity: 0.09;
}
.page {
  fill: var(--paper);
}
.paint {
  fill: currentColor;
  fill-opacity: 0.39;
}
[data-art='world'],
[data-art='production'] {
  color: oklch(from var(--spark-primary) l calc(c * 0.85) calc(h - 32));
}
[data-art='characters'],
[data-art='style'] {
  color: oklch(from var(--spark-primary) l c calc(h + 47));
}
[data-art='synopsis'],
[data-art='letter'],
[data-art='engine'] {
  color: color-mix(in oklab, var(--spark-primary) 39%, var(--spark-danger));
}
@media (prefers-reduced-motion: no-preference) {
  .story-star {
    transform-origin: 53px 21px;
    transition: transform 0.45s var(--ease-paper);
  }
  .activity-item:hover .story-star {
    transform: translateY(-3px) rotate(18deg) scale(1.14);
  }
}
.needle,
.cog {
  transform-origin: 50px 51px;
  transition: transform 0.6s var(--ease-paper);
}
.activity-item:hover .needle {
  transform: rotate(29deg);
}
.activity-item:hover .cog {
  transform: rotate(60deg);
}
[data-art='dashboard'] {
  color: oklch(from var(--spark-primary) l c calc(h - 26));
}
[data-art='settings'],
[data-art='structure'] {
  color: oklch(from var(--spark-primary) l calc(c * 0.7) calc(h + 16));
}
</style>
