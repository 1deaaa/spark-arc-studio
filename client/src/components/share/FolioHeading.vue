<script setup lang="ts">
import { useId } from 'vue';

defineProps<{
  scene: 'style' | 'structure' | 'world' | 'synopsis' | 'characters' | 'blueprint';
  title: string;
  hint: string;
}>();
const id = useId();
</script>
<template>
  <header class="folio-heading">
    <div class="folio-copy">
      <h3>{{ title }}</h3>
      <p>{{ hint }}</p>
    </div>
    <svg viewBox="0 0 380 164" aria-hidden="true" class="vignette">
      <defs>
        <filter :id="id" x="-10%" y="-15%" width="120%" height="130%">
          <feTurbulence type="fractalNoise" baseFrequency=".071 .18" numOctaves="4" seed="23" result="n" />
          <feDisplacementMap in="SourceGraphic" in2="n" xChannelSelector="R" yChannelSelector="G" scale="9" />
        </filter>
        <linearGradient :id="id + '-haze'" x2="0.88" y2="0.4">
          <stop stop-color="currentColor" stop-opacity="0" />
          <stop offset=".54" stop-color="currentColor" stop-opacity=".33" />
          <stop offset="1" stop-color="currentColor" stop-opacity=".04" />
        </linearGradient>
        <g :id="id + '-bird'" fill="var(--ink)">
          <path d="M-9 -4Q-3 -4 0 0Q4 -6 11 -6Q4 -4 0 3Q-3 -2 -9 -4" />
        </g>
      </defs>
      <g :filter="'url(#' + id + ')'">
        <path
          :fill="'url(#' + id + '-haze)'"
          d="M6 112L53 90L36 89L99 64L81 62L135 46L161 45L149 37L222 25L255 30L272 19L345 44L326 50L366 73L347 73L376 90L354 107L368 115L336 119L341 128L265 141L116 141L158 135L26 129L66 124Z"
        />
        <g v-if="scene === 'style'" fill="currentColor">
          <path opacity=".56" d="M34 103Q146 42 220 47L194 65Q132 70 34 103" />
          <path opacity=".47" d="M57 110Q168 60 257 67L234 84Q172 75 57 110" class="violet" />
          <path opacity=".4" d="M94 114Q142 86 222 88L209 98Z" class="rust" />
          <ellipse cx="221" cy="134" rx="83" ry="5" opacity=".28" />
          <path d="M135 120Q164 93 189 112T242 116Q171 112 135 120" />
        </g>
        <g v-else fill="currentColor">
          <circle cx="251" cy="57" r="25" class="rust" opacity=".53" />
          <path
            d="M46 116L112 74L123 76L161 48L198 85L224 73L245 88L309 56L354 87L334 93L349 105Z"
            opacity=".24"
          />
          <path
            d="M40 123L104 93L115 95L129 83L161 109L187 90L224 117L307 78L362 104L327 116Z"
            opacity=".46"
          />
          <path d="M122 128L221 115L261 106L319 85L342 96L358 112L305 116L324 121Z" opacity=".72" />
          <path d="M28 129L226 126L157 133L338 129L246 138L313 141L112 146L180 136Z" opacity=".32" />
        </g>
      </g>
      <g v-if="scene === 'style'" stroke="var(--ink)" stroke-linejoin="round">
        <path
          d="M199 112Q193 80 241 44L254 49L249 39Q285 9 340 8L318 41L304 49L316 47Q298 84 261 91L267 84L254 92Q227 107 209 102Z"
          fill="var(--wash)"
        />
        <path
          d="M202 109Q227 96 251 92L270 81L262 91Q308 66 312 52L294 55L316 43L336 11Q274 72 202 109"
          fill="currentColor"
          opacity=".77"
          :filter="'url(#' + id + ')'"
          stroke="none"
        />
        <path
          d="M185 121Q273 57 333 13M229 87L238 57M241 79L260 39M264 62L299 23M236 87L274 79M269 61L302 51"
          fill="none"
        />
        <path d="M189 120L207 101L212 105Z" fill="var(--ink)" />
        <path d="M262 132L258 110L271 103V97H295V103L308 111L304 132Q283 138 262 132" fill="var(--paper)" />
        <path d="M263 115L304 114L302 130Q287 134 265 130ZM269 96V91H297V97Z" fill="var(--ink)" />
        <path d="M268 117L270 127M274 117L275 123" stroke="var(--paper)" />
        <g fill="currentColor" stroke="none">
          <circle cx="137" cy="66" r="3" />
          <circle cx="123" cy="58" r="1.6" />
          <circle cx="328" cy="104" r="3" />
          <circle cx="336" cy="97" r="1" />
        </g>
      </g>
      <g v-else>
        <g class="flight">
          <use :href="'#' + id + '-bird'" transform="translate(180 38) rotate(-8)" />
          <use :href="'#' + id + '-bird'" transform="translate(157 26) scale(.61)" />
          <use :href="'#' + id + '-bird'" transform="translate(215 31) rotate(15) scale(.53)" />
        </g>
        <g v-if="scene === 'structure'" stroke="var(--ink)" stroke-width="1.15" stroke-linejoin="round">
          <path d="M116 128L196 104L206 128Z" fill="var(--paper)" />
          <path d="M117 118L159 125L214 111L198 135H139Z" fill="var(--wash)" />
          <path d="M117 118L139 135H159L153 125M159 135L214 111L186 124Z" fill="currentColor" />
          <path d="M147 125L165 96L184 119L159 129Z" fill="var(--paper)" />
          <path d="M165 96L171 121L184 119Z" fill="currentColor" />
        </g>
        <g v-else-if="scene === 'synopsis'" transform="rotate(-12 170 105)" stroke="var(--ink)">
          <path d="M118 79H218V140H118Z" fill="var(--paper)" />
          <path d="M119 138L166 103L217 138M118 80L165 118L218 80Z" fill="var(--wash)" />
          <circle cx="165" cy="116" r="7" class="rust" />
        </g>
        <g v-else-if="scene === 'characters'">
          <path
            d="M332 144Q253 141 209 85L168 42L210 80L198 40L218 84L244 108L283 125L303 126Z"
            fill="var(--ink)"
          />
          <path
            d="M263 119L249 82L250 59M252 89L225 65M217 90L156 79L134 61M193 84L159 95"
            fill="none"
            stroke="var(--ink)"
            stroke-width="2"
          />
          <g
            v-for="(point, i) in [
              [153, 80],
              [175, 88],
              [204, 49],
              [245, 62],
              [222, 63],
              [167, 40],
              [130, 60],
              [261, 93],
            ]"
            :key="i"
            :transform="
              'translate(' +
              point.join(' ') +
              ') rotate(' +
              i * 22 +
              ') scale(' +
              ((i % 3) * 0.21 + 0.64) +
              ')'
            "
          >
            <ellipse
              v-for="n in 5"
              :key="n"
              cy="-7"
              rx="5.5"
              ry="7.8"
              :transform="'rotate(' + n * 72 + ')'"
              class="rust"
              opacity=".82"
            />
            <circle r="2.7" fill="var(--paper)" />
          </g>
        </g>
        <g v-else-if="scene === 'blueprint'" stroke="var(--ink)" stroke-width="1.35">
          <path d="M91 128L89 62L138 43L187 66L232 43L235 109L186 132L141 113Z" fill="var(--paper)" />
          <path d="M138 43L141 113L186 132L187 66Z" fill="var(--wash)" />
          <path
            d="M107 106C145 31 157 153 215 73"
            fill="none"
            stroke="currentColor"
            stroke-width="2.5"
            stroke-dasharray="5 4"
          />
          <circle cx="107" cy="106" r="4" fill="currentColor" />
          <path d="M209 68L221 78M221 68L209 78" stroke="#bd6253" stroke-width="3" />
        </g>
        <g v-else stroke="var(--ink)">
          <path d="M126 118L141 59H154L166 118Z" fill="var(--paper)" />
          <path d="M149 59H154L166 118H153Z" fill="currentColor" />
          <path d="M136 58H159V63H136ZM133 44L147 33L162 44Z" fill="var(--ink)" />
          <path d="M139 44H156V58H139Z" class="rust" />
          <path d="M146 46V56M148 46V56" stroke="white" />
        </g>
      </g>
    </svg>
  </header>
</template>
<style scoped>
.folio-heading {
  width: 100%;
  display: flex;
  align-items: center;
  gap: 10px;
  padding-bottom: 12px;
  border-bottom: 1px solid var(--rule);
  margin-bottom: 22px;
  container-type: inline-size;
}
.folio-copy {
  flex: 1;
  padding-block: 10px;
}
h3 {
  color: var(--ink);
  font-weight: 500;
  font-size: clamp(22px, 3.55cqw, 32px);
  line-height: 1.42;
  letter-spacing: 0.035em;
  text-wrap: balance;
}
p {
  color: var(--spark-text-muted);
  font-size: 15px;
  line-height: 1.8;
  margin-top: 9px;
  max-width: 29em;
  text-wrap: pretty;
}
.vignette {
  width: 43%;
  max-width: 380px;
  color: var(--spark-primary);
  overflow: visible;
}
.rust {
  fill: color-mix(in oklab, #c95142 74%, currentColor);
}
.violet {
  fill: oklch(from currentColor l c calc(h + 58));
}
.flight {
  animation: soar 9s ease-in-out infinite alternate;
}
@keyframes soar {
  to {
    transform: translate(9px, -5px);
  }
}
@container (width < 540px) {
  .vignette {
    width: 34%;
  }
  p {
    font-size: 14px;
  }
}
@media (prefers-reduced-motion: reduce) {
  .flight {
    animation: none;
  }
}
</style>
