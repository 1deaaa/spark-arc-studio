<template>
  <component
    :is="as"
    ref="rootRef"
    class="agent-avatar"
    :class="{ 'is-active': active, 'is-disabled': disabled }"
    :style="avatarStyle"
    :aria-label="ariaLabel || getAgentName(agentId)"
    :role="role || (as === 'button' ? undefined : 'img')"
    :disabled="as === 'button' ? disabled : undefined"
  >
    <svg
      :width="size" :height="size" viewBox="0 0 64 64" aria-hidden="true"
      fill="none" stroke="currentColor" :stroke-width="size < 28 ? 2.9 : strokeWidth"
      stroke-linecap="round" stroke-linejoin="round"
    >
      <defs>
        <linearGradient :id="uid" x1="0" y1="0" x2=".8" y2="1">
          <stop stop-color="var(--tint)" />
          <stop offset=".52" stop-color="var(--dye)" />
          <stop offset="1" stop-color="var(--shade)" />
        </linearGradient>
      </defs>
      <g fill="var(--dye)" stroke="none">
        <path d="M5 27Q7 14 19 15Q33 3 48 14L45 16Q59 19 58 37L54 35Q52 57 34 54L32 57Q13 55 8 39L4 40Z" opacity=".13" />
        <path d="M3 32Q8 24 16 24Q21 3 40 10L39 7Q55 13 56 22L61 28Q56 43 45 45Q41 59 22 54L14 56L16 51Q2 45 3 32Z" opacity=".09" />
        <circle cx="8" cy="16" r="1.7" /><circle cx="56" cy="47" r="1.2" />
        <path v-if="size >= 32" opacity=".62" d="M4 41Q6 45 11 47L12 51Q6 49 4 41M48 10L54 13L52 14ZM57 22L61 24L57 25ZM51 51L46 56L43 55Z" />
      </g>

      <!-- 导演 · 场记板，翻板下的那颗星同时是引火的火种。 -->
      <g v-if="icon === 'Compass'">
        <path d="M10 25H54V49Q54 53 49 53H14Q10 53 10 49Z" :fill="pigment" />
        <path d="M10 25H54V32H10Z" fill="var(--page)" />
        <path d="M19 25L14 32H22L27 25M34 25L29 32H37L42 25M49 25L44 32H52L54 29V25" fill="currentColor" stroke="none" />
        <g class="clap">
          <path d="M10 25L7 16L49 5L52 14Z" fill="var(--page)" />
          <path d="M11 15L19 23L26 21L19 13M26 11L34 19L41 17L34 9M41 7L48 15L52 14L49 5" fill="currentColor" stroke="none" />
        </g>
        <path d="M16 41H27M16 47H23" stroke="var(--page)" />
        <path v-if="size >= 32" d="M12 39L28 34L13 36M31 51L52 45L51 50L45 51L49 49Z" fill="var(--tint)" opacity=".55" stroke="none" />
        <path class="glint" d="M40 33Q41 40 49 42Q42 43 39 51Q38 44 31 42Q38 41 40 33" stroke="none" fill="var(--page)" />
      </g>

      <!-- 灵感 · 停在纸上的蝶 -->
      <g v-else-if="icon === 'Wand2'">
        <path d="M31 30Q31 16 24 15M33 30Q34 14 41 12" />
        <g v-for="side in [1, -1]" :key="side" :transform="side === -1 ? 'translate(64 0) scale(-1 1)' : undefined">
          <g class="wing">
            <path d="M31 37Q29 47 19 54L18 50Q6 49 13 36L18 32" fill="var(--tint)" />
            <path d="M31 37Q11 40 9 28L11 27Q5 17 7 9Q27 13 31 37Z" :fill="pigment" />
            <path d="M13 17Q17 27 25 31M19 44L24 40" stroke="var(--page)" />
            <path v-if="size >= 32" d="M19 16L25 25M14 29L19 32M15 39L18 38" stroke-width="1.35" stroke="var(--page)" />
          </g>
        </g>
        <path d="M32 28Q27 35 32 48Q37 35 32 28" fill="currentColor" />
      </g>

      <!-- 世界观 · 从书页升起的山与日 -->
      <g v-else-if="icon === 'ScrollText'">
        <circle class="sun" cx="43" cy="15" r="7" fill="var(--dye)" stroke="none" />
        <path d="M10 34L24 12L36 29L43 22L55 35Z" :fill="pigment" />
        <path d="M19 21L24 12L30 22L24 19Z" fill="var(--page)" stroke="none" />
        <path d="M6 31Q18 30 32 38Q43 30 58 31L55 48Q43 48 32 55Q20 48 9 48Z" fill="var(--page)" />
        <path d="M32 38V55M13 38L25 42M51 38L39 42" />
        <path d="M9 44Q22 44 32 51Q41 44 55 44L55 48Q43 48 32 55Q20 48 9 48Z" fill="var(--dye)" stroke="none" />
        <path v-if="size >= 32" d="M13 42L24 46M41 46L51 42M6 23L9 25L13 22" stroke-width="1.25" />
      </g>

      <!-- 策划 · 折起的星图 -->
      <g v-else-if="icon === 'Waypoints'">
        <path d="M7 17L23 10L40 17L56 10L57 46L40 54L23 47L7 54Z" fill="var(--page)" />
        <path d="M23 10L40 17V54L23 47Z" fill="var(--tint)" />
        <path d="M9 46L22 40L41 46L55 39V46L40 53L23 46L9 52" :fill="pigment" stroke="none" />
        <path class="route" d="M14 38L21 26L35 34L48 21" stroke-width="3.4" />
        <g fill="currentColor" stroke="none">
          <circle cx="14" cy="38" r="3.3" /><circle cx="21" cy="26" r="3.3" /><circle cx="35" cy="34" r="3.3" />
          <path class="glint" d="M48 13Q49 20 56 21Q49 22 48 29Q47 22 40 21Q47 20 48 13" />
        </g>
      </g>

      <!-- 编剧 · 羽尖蘸墨 -->
      <g v-else-if="icon === 'Feather'">
        <path d="M8 55Q19 51 32 54T54 52" stroke="var(--shade)" />
        <g class="quill">
          <path d="M17 43Q17 14 55 6L50 22L40 27L49 26Q41 43 17 43Z" :fill="pigment" />
          <path d="M10 52Q24 32 43 18Q22 38 18 48Z" fill="currentColor" stroke-width="1.3" />
          <path d="M24 39L45 17M32 29L32 21M31 32L40 31" stroke="var(--page)" stroke-width="1.6" />
          <path v-if="size >= 32" d="M21 32L24 26M26 26L27 22M38 17L45 13M41 34L35 37" stroke-width="1.2" />
        </g>
      </g>

      <!-- 评审 · 守夜的鸮 -->
      <g v-else-if="icon === 'ScanEye'">
        <path d="M10 10L24 16Q32 13 40 16L54 10L51 25Q59 47 32 56Q5 47 13 25Z" :fill="pigment" />
        <path d="M32 29C19 10 6 27 15 37Q21 44 32 38Q43 44 49 37C58 27 45 10 32 29Z" fill="var(--page)" />
        <g class="blink" fill="currentColor" stroke="none">
          <circle cx="23" cy="31" r="5" /><circle cx="41" cy="31" r="5" />
          <path stroke="var(--page)" d="M24 29h.3M42 29h.3" />
        </g>
        <path d="M28 38L32 45L36 38L32 35Z" fill="var(--page)" />
        <path v-if="size >= 32" d="M19 43L23 46L25 44M39 44L41 46L45 43M28 48L32 51L36 48" stroke-width="1.3" stroke="var(--page)" />
      </g>

      <!-- 风格 · 沾色的画笔 -->
      <g v-else-if="icon === 'Palette'">
        <path d="M29 10C5 9 -3 49 24 54Q37 56 35 47Q32 38 44 39Q58 39 54 26Q46 13 29 10Z" fill="var(--page)" />
        <g fill="var(--dye)" stroke="none">
          <circle cx="17" cy="26" r="4.2" /><circle cx="26" cy="18" r="3.2" />
          <circle cx="15" cy="38" r="3.4" /><circle cx="24" cy="46" r="4.5" fill="var(--shade)" />
        </g>
        <g class="brush">
          <path d="M35 28Q54 4 58 7Q61 12 40 33Z" :fill="pigment" />
          <path d="M35 28Q28 27 27 33Q26 37 22 38Q38 42 40 33Z" fill="var(--dye)" />
        </g>
      </g>

      <!-- 工具 · 镜头光圈 -->
      <g v-else-if="icon === 'Settings2'">
        <circle cx="32" cy="32" r="24" fill="var(--page)" />
        <g class="iris">
          <path v-for="n in 6" :key="n" :transform="'rotate(' + 60 * n + ' 32 32)'"
            d="M13.8 21.5A21 21 0 0 1 32 11L38.9 23.3H17Z" :fill="pigment" stroke="var(--page)" stroke-width="1" />
        </g>
        <path d="M32 24Q33 31 40 32Q33 33 32 40Q31 33 24 32Q31 31 32 24" stroke="none" fill="currentColor" />
      </g>

      <!-- 记忆 · 星砂漏刻 -->
      <g v-else-if="icon === 'Sparkles'">
        <path d="M16 11Q15 23 28 32Q16 41 16 52H48Q48 41 36 32Q48 23 48 11Z" fill="var(--page)" />
        <path d="M13 10H51M13 54H51" stroke-width="4" />
        <path d="M21 18Q32 22 43 18Q42 22 32 30Q22 22 21 18M19 50Q32 37 45 50Z" :fill="pigment" stroke="none" />
        <path class="sand" d="M32 31V43" stroke-dasharray="1 5" stroke-width="3" />
        <path class="glint" d="M51 25Q52 31 58 32Q52 33 51 39Q50 33 44 32Q50 31 51 25Z" fill="var(--dye)" stroke="none" />
      </g>
      <path v-else class="glint" d="M32 6Q35 28 57 32Q35 36 32 58Q29 36 7 32Q29 28 32 6Z" :fill="pigment" />
    </svg>
  </component>
</template>

<script setup lang="ts">
import { computed, ref, useId } from 'vue';
import { useAgentRegistry } from '@/composables/useAgentRegistry';

const props = withDefaults(defineProps<{
  as?: 'span' | 'div' | 'button' | 'g';
  agentId?: string;
  size?: number;
  active?: boolean;
  disabled?: boolean;
  strokeWidth?: number;
  ariaLabel?: string;
  role?: string;
}>(), { as: 'div', agentId: '', size: 32, strokeWidth: 2 });

const { getAgentIcon, getAgentColor, getAgentName } = useAgentRegistry();
const uid = 'agent-wash-' + useId();
const pigment = `url(#${uid})`;
const rootRef = ref<HTMLElement | SVGGElement | null>(null);
// 沿用注册表返回的图标标识。图案、配色与动效在这里成对维护。
const icon = computed(() => getAgentIcon(props.agentId));
const avatarStyle = computed(() => ({
  '--agent-avatar-color': getAgentColor(props.agentId),
  width: `${props.size}px`,
  height: `${props.size}px`,
}));

defineExpose({ getElement: () => rootRef.value, rootRef });
</script>

<style scoped>
.agent-avatar {
  --page: var(--paper, var(--spark-bg));
  --dye: color-mix(in oklab, var(--agent-avatar-color) 81%, var(--spark-primary));
  --tint: color-mix(in oklab, var(--dye) 38%, var(--page));
  --shade: color-mix(in oklab, var(--dye) 56%, var(--ink));
  color: color-mix(in oklab, var(--dye) 38%, var(--ink));
  flex: none;
  background: none;
  border: none;
  padding: 0;
  position: relative;
  vertical-align: middle;
}
.agent-avatar:not(g) {
  display: inline-grid;
  place-items: center;
}
.agent-avatar svg {
  display: block;
  pointer-events: none;
  overflow: visible;
}
.agent-avatar.is-disabled:not(.is-active) {
  opacity: 0.5;
  cursor: not-allowed;
}
.clap { transform-origin: 10px 25px; }
.glint { transform-box: fill-box; transform-origin: center; }
.wing { transform-origin: 32px 34px; }
.blink { transform-origin: 32px 31px; }
.iris { transform-origin: 32px 32px; }
.quill { transform-origin: 10px 52px; }
.brush { transform-origin: 47px 18px; }
@media (prefers-reduced-motion: no-preference) {
  .agent-avatar.is-active .clap { animation: slate 3.2s ease-in-out infinite; }
  .agent-avatar.is-active .glint { animation: catch-light 2s ease-in-out infinite; }
  .agent-avatar.is-active .wing { animation: flutter 2.3s ease-in-out infinite; }
  .agent-avatar.is-active .sun { animation: rise 3s ease-in-out infinite; }
  .agent-avatar.is-active .route { stroke-dasharray: 49; animation: trace 2.7s ease-in-out infinite; }
  .agent-avatar.is-active .quill { animation: write 2.2s ease-in-out infinite; }
  .agent-avatar.is-active .blink { animation: blink 3.6s ease-in-out infinite; }
  .agent-avatar.is-active .brush { animation: dab 2.3s ease-in-out infinite; }
  .agent-avatar.is-active .iris { animation: focus-lens 3.1s ease-in-out infinite; }
  .agent-avatar.is-active .sand { animation: fall 0.6s linear infinite; }
}
@keyframes slate {
  0%, 42%, 100% { transform: rotate(0); }
  18% { transform: rotate(-6deg); }
  27%, 32% { transform: rotate(14deg); }
}
@keyframes catch-light {
  0%, 100% { transform: scale(.73); opacity: .74; }
  50% { transform: scale(1.12) rotate(9deg); opacity: 1; }
}
@keyframes flutter {
  0%, 48%, 100% { transform: scaleX(1); }
  26% { transform: scaleX(.55) rotate(6deg); }
  67% { transform: scaleX(.78); }
}
@keyframes rise {
  0%, 100% { transform: translateY(4px); }
  50% { transform: translateY(-4px); }
}
@keyframes trace {
  0% { stroke-dashoffset: 49; }
  58%, 84% { stroke-dashoffset: 0; }
  100% { stroke-dashoffset: -49; }
}
@keyframes write {
  0%, 100% { transform: none; }
  21% { transform: translate(4px,-3px) rotate(-9deg); }
  44% { transform: translate(6px,0) rotate(4deg); }
  68% { transform: translate(9px,-3px) rotate(-5deg); }
}
@keyframes blink {
  0%, 39%, 46%, 100% { transform: scaleY(1); }
  42% { transform: scaleY(.08); }
}
@keyframes dab {
  0%, 100% { transform: none; }
  30% { transform: translate(4px,-4px) rotate(7deg); }
  57% { transform: translate(-1px,2px) rotate(-9deg); }
}
@keyframes focus-lens {
  0%, 15% { transform: rotate(0); }
  70%, 100% { transform: rotate(60deg); }
}
@keyframes fall { to { stroke-dashoffset: -6; } }
</style>
