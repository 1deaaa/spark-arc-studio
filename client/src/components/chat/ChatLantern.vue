<script setup lang="ts">
import { useId } from 'vue';

/**
 * 悬浮聊天入口徽章 ——「引火星弧」星盘印记
 * 全量使用主题色与纸墨令牌衍生（主色、和谐邻近色、纸面、墨色），不硬编码固定暖色火焰。
 */
defineProps<{ busy: boolean }>();
const uid = useId().replace(/[^a-zA-Z0-9_-]/g, '');
</script>

<template>
  <svg class="spark-orb" :class="{ busy }" viewBox="0 0 100 100" aria-hidden="true">
    <defs>
      <radialGradient :id="uid + 'aura'" cx="50%" cy="50%" r="50%">
        <stop offset="0%" stop-color="var(--orb-glow)" stop-opacity="0.46" />
        <stop offset="56%" stop-color="var(--spark-primary)" stop-opacity="0.16" />
        <stop offset="100%" stop-color="var(--spark-primary)" stop-opacity="0" />
      </radialGradient>

      <radialGradient :id="uid + 'disc'" cx="36%" cy="28%" r="76%">
        <stop offset="0%" stop-color="var(--orb-disc-core)" stop-opacity="0.98" />
        <stop offset="52%" stop-color="var(--orb-disc-mid)" stop-opacity="0.95" />
        <stop offset="86%" stop-color="var(--orb-tint)" stop-opacity="0.93" />
        <stop offset="100%" stop-color="var(--orb-rim-wash)" stop-opacity="0.92" />
      </radialGradient>

      <linearGradient :id="uid + 'rim'" x1="14%" y1="10%" x2="86%" y2="90%">
        <stop offset="0%" stop-color="var(--orb-pearl)" stop-opacity="0.95" />
        <stop offset="34%" stop-color="var(--spark-primary)" stop-opacity="0.58" />
        <stop offset="72%" stop-color="var(--orb-harm-b)" stop-opacity="0.44" />
        <stop offset="100%" stop-color="var(--orb-ink)" stop-opacity="0.52" />
      </linearGradient>

      <linearGradient :id="uid + 'arcA'" x1="0%" y1="50%" x2="100%" y2="50%">
        <stop offset="0%" stop-color="var(--orb-harm-a)" stop-opacity="0" />
        <stop offset="48%" stop-color="var(--spark-primary)" stop-opacity="0.62" />
        <stop offset="82%" stop-color="var(--orb-pearl)" stop-opacity="0.95" />
        <stop offset="100%" stop-color="var(--spark-primary)" stop-opacity="0.1" />
      </linearGradient>

      <linearGradient :id="uid + 'arcB'" x1="100%" y1="50%" x2="0%" y2="50%">
        <stop offset="0%" stop-color="var(--orb-harm-b)" stop-opacity="0" />
        <stop offset="52%" stop-color="var(--orb-harm-b)" stop-opacity="0.55" />
        <stop offset="84%" stop-color="var(--orb-pearl)" stop-opacity="0.88" />
        <stop offset="100%" stop-color="var(--orb-harm-a)" stop-opacity="0.08" />
      </linearGradient>

      <linearGradient :id="uid + 'facetLight'" x1="0%" y1="0%" x2="100%" y2="100%">
        <stop offset="0%" stop-color="var(--orb-pearl)" />
        <stop offset="55%" stop-color="var(--orb-star-light)" />
        <stop offset="100%" stop-color="var(--spark-primary)" />
      </linearGradient>

      <linearGradient :id="uid + 'facetDeep'" x1="0%" y1="0%" x2="100%" y2="100%">
        <stop offset="0%" stop-color="var(--spark-primary)" />
        <stop offset="72%" stop-color="var(--orb-ink)" />
        <stop offset="100%" stop-color="var(--orb-harm-b)" />
      </linearGradient>

      <linearGradient :id="uid + 'facetHarm'" x1="100%" y1="0%" x2="0%" y2="100%">
        <stop offset="0%" stop-color="var(--orb-harm-a)" stop-opacity="0.9" />
        <stop offset="100%" stop-color="var(--orb-harm-b)" stop-opacity="0.4" />
      </linearGradient>

      <linearGradient :id="uid + 'sheen'" x1="0%" y1="0%" x2="100%" y2="100%">
        <stop offset="0%" stop-color="var(--orb-pearl)" stop-opacity="0" />
        <stop offset="46%" stop-color="var(--orb-pearl)" stop-opacity="0.58" />
        <stop offset="58%" stop-color="var(--orb-pearl)" stop-opacity="0" />
      </linearGradient>

      <clipPath :id="uid + 'discClip'">
        <circle cx="50" cy="50" r="35" />
      </clipPath>

      <path
        :id="uid + 'miniStar'"
        d="M0 -6.2Q0.6 -0.8 5.2 0Q0.6 0.8 0 6.2Q-0.6 0.8 -5.2 0Q-0.6 -0.8 0 -6.2Z"
      />
    </defs>

    <!-- 1. 柔和呼吸晕光 -->
    <circle class="orb-aura" cx="50" cy="50" r="49" :fill="'url(#' + uid + 'aura)'" />

    <!-- 2. 焦点扩散墨涟漪 -->
    <circle class="orb-ripple orb-ripple--a" cx="50" cy="50" r="36" fill="none" stroke="var(--spark-primary)" stroke-width="1.15" />
    <circle class="orb-ripple orb-ripple--b" cx="50" cy="50" r="36" fill="none" stroke="var(--orb-harm-a)" stroke-width="0.9" />

    <!-- 3. 外圈手绘感淡淡墨晕弧（无滤镜模糊，高清矢量缩放） -->
    <path
      class="orb-wash-arc"
      d="M11 49C10 26 27 9 50 10C68 10 83 20 88 37C82 22 67 13 49 14C29 15 15 30 15 50C15 69 29 85 49 87C64 88 78 81 85 69C77 83 63 91 46 90C24 89 12 72 11 49Z"
      fill="var(--spark-primary)"
      opacity="0.16"
    />

    <!-- 4. 星盘刻度外环 -->
    <g class="orb-dial">
      <circle
        cx="50"
        cy="50"
        r="41.5"
        fill="none"
        stroke="var(--orb-ink)"
        stroke-width="0.95"
        stroke-opacity="0.34"
        stroke-dasharray="28 9 4 9 18 9 4 9"
        stroke-linecap="round"
      />
      <g fill="var(--spark-primary)" opacity="0.72">
        <path d="M50 5.5L51.9 9.1L50 11.4L48.1 9.1Z" />
        <path d="M50 94.5L51.9 90.9L50 88.6L48.1 90.9Z" />
        <path d="M5.5 50L9.1 48.1L11.4 50L9.1 51.9Z" />
        <path d="M94.5 50L90.9 48.1L88.6 50L90.9 51.9Z" />
      </g>
    </g>

    <!-- 5. 焦点准星弧角（悬停/聚焦/忙碌时轻盈收拢） -->
    <g class="orb-reticle" fill="none" stroke="var(--spark-primary)" stroke-width="1.35" stroke-linecap="round">
      <path class="reticle-seg reticle-tl" d="M22 30A34 34 0 0 1 30 22" />
      <path class="reticle-seg reticle-tr" d="M70 22A34 34 0 0 1 78 30" />
      <path class="reticle-seg reticle-br" d="M78 70A34 34 0 0 1 70 78" />
      <path class="reticle-seg reticle-bl" d="M30 78A34 34 0 0 1 22 70" />
    </g>

    <!-- 6. 后层交错轨道弧 -->
    <g class="orb-orbit orb-orbit--back" fill="none" stroke-linecap="round">
      <g transform="rotate(-30 50 50)">
        <ellipse cx="50" cy="50" rx="43" ry="15.5" stroke="var(--spark-primary)" stroke-opacity="0.16" stroke-width="0.9" />
      </g>
      <g transform="rotate(28 50 50)">
        <ellipse cx="50" cy="50" rx="41" ry="14" stroke="var(--orb-harm-b)" stroke-opacity="0.14" stroke-width="0.85" />
      </g>
    </g>

    <!-- 7. 珠光纸印圆盘主体 -->
    <g class="orb-medallion">
      <circle cx="50" cy="50" r="35" :fill="'url(#' + uid + 'disc)'" />
      <!-- 内嵌极细天体经纬暗纹 -->
      <g :clip-path="'url(#' + uid + 'discClip)'">
        <circle cx="50" cy="50" r="24.5" fill="none" stroke="var(--spark-primary)" stroke-opacity="0.16" stroke-width="0.75" stroke-dasharray="3 5" />
        <path
          d="M22 50Q50 38 78 50M22 50Q50 62 78 50"
          fill="none"
          stroke="var(--spark-primary)"
          stroke-opacity="0.11"
          stroke-width="0.7"
        />
        <!-- 焦点掠光（外层负责斜角，内层动画只做平移以免覆盖 rotate） -->
        <g transform="rotate(28 50 50)">
          <rect
            class="orb-sheen"
            x="31"
            y="-20"
            width="38"
            height="140"
            :fill="'url(#' + uid + 'sheen)'"
          />
        </g>
      </g>
      <!-- 精致双层描边 -->
      <circle cx="50" cy="50" r="35" fill="none" :stroke="'url(#' + uid + 'rim)'" stroke-width="1.35" />
      <circle cx="50" cy="50" r="32.2" fill="none" stroke="var(--orb-pearl)" stroke-opacity="0.58" stroke-width="0.75" />
    </g>

    <!-- 8. 核心：折面星芒（45° 伴星 + 主体四棱切面星 + 珠光内核） -->
    <g class="orb-core-wrap">
      <!-- 伴星：悬停/聚焦时舒展为八芒星罗盘 -->
      <g class="orb-star-secondary">
        <path
          d="M50 30C51.6 42.6 57.4 48.4 70 50C57.4 51.6 51.6 57.4 50 70C48.4 57.4 42.6 51.6 30 50C42.6 48.4 48.4 42.6 50 30Z"
          :fill="'url(#' + uid + 'facetHarm)'"
          transform="rotate(45 50 50)"
        />
      </g>

      <!-- 主星：折纸/水晶切面四芒星（亮暗交错形成立体质感） -->
      <g class="orb-star-primary">
        <path
          d="M50 21.5C52 39.6 60.4 48 78.5 50C60.4 52 52 60.4 50 78.5C48 60.4 39.6 52 21.5 50C39.6 48 48 39.6 50 21.5Z"
          :fill="'url(#' + uid + 'facetLight)'"
        />
        <!-- 四象限明暗切面：雕琢出纸艺/宝石折痕 -->
        <path d="M50 21.5C52 39.6 60.4 48 78.5 50L50 50Z" :fill="'url(#' + uid + 'facetDeep)'" opacity="0.28" />
        <path d="M78.5 50C60.4 52 52 60.4 50 78.5L50 50Z" :fill="'url(#' + uid + 'facetDeep)'" opacity="0.72" />
        <path d="M50 78.5C48 60.4 39.6 52 21.5 50L50 50Z" :fill="'url(#' + uid + 'facetDeep)'" opacity="0.38" />
        <path d="M21.5 50C39.6 48 48 39.6 50 21.5L50 50Z" fill="var(--orb-pearl)" opacity="0.46" />
        <!-- 纤细高光脊线 -->
        <path d="M50 24.5V75.5M24.5 50H75.5" stroke="var(--orb-pearl)" stroke-width="0.6" stroke-opacity="0.7" />
        <!-- 中心星核菱辉 -->
        <path
          class="orb-heart"
          d="M50 43.2Q51.4 48.6 56.8 50Q51.4 51.4 50 56.8Q48.6 51.4 43.2 50Q48.6 48.6 50 43.2Z"
          fill="var(--orb-pearl)"
        />
        <circle cx="50" cy="50" r="2.2" fill="#fff" opacity="0.95" />
      </g>
    </g>

    <!-- 9. 前层流光彗弧 -->
    <g class="orb-orbit orb-orbit--front" fill="none" stroke-linecap="round">
      <g transform="rotate(-30 50 50)">
        <ellipse
          class="orbit-comet orbit-comet--a"
          cx="50"
          cy="50"
          rx="43"
          ry="15.5"
          :stroke="'url(#' + uid + 'arcA)'"
          stroke-width="2"
          pathLength="100"
          stroke-dasharray="34 66"
        />
      </g>
      <g transform="rotate(28 50 50)">
        <ellipse
          class="orbit-comet orbit-comet--b"
          cx="50"
          cy="50"
          rx="41"
          ry="14"
          :stroke="'url(#' + uid + 'arcB)'"
          stroke-width="1.6"
          pathLength="100"
          stroke-dasharray="28 72"
        />
      </g>
    </g>

    <!-- 10. 伴星微芒与灵尘 -->
    <g class="orb-satellites" fill="var(--spark-primary)">
      <g transform="translate(79 23)">
        <use class="sat sat--a" :href="'#' + uid + 'miniStar'" />
      </g>
      <g transform="translate(21 75) scale(0.8)">
        <use class="sat sat--b" :href="'#' + uid + 'miniStar'" />
      </g>
      <circle class="spark-mote mote--1" cx="76" cy="70" r="1.4" fill="var(--orb-harm-a)" />
      <circle class="spark-mote mote--2" cx="25" cy="24" r="1.25" fill="var(--orb-harm-b)" />
      <circle class="spark-mote mote--3" cx="85" cy="52" r="1" />
    </g>
  </svg>
</template>

<style scoped>
.spark-orb {
  --orb-ink: color-mix(in oklab, var(--spark-primary) 54%, var(--ink, var(--spark-text)));
  --orb-paper: var(--paper, var(--spark-bg));
  --orb-pearl: color-mix(in oklab, var(--spark-primary) 14%, #fff);
  /* 默认暗色模式：深色通透星盘玻璃，让高光折面星芒从底面真正亮起来。 */
  --orb-disc-core: color-mix(in oklab, var(--spark-primary) 26%, var(--orb-paper));
  --orb-disc-mid: color-mix(in oklab, var(--spark-primary) 12%, var(--orb-paper));
  --orb-tint: color-mix(in oklab, var(--spark-primary) 20%, var(--orb-paper));
  --orb-rim-wash: color-mix(in oklab, var(--spark-primary) 34%, var(--orb-paper));
  --orb-star-light: color-mix(in oklab, var(--spark-primary) 64%, #fff);
  --orb-glow: color-mix(in oklab, var(--spark-primary) 62%, #fff);
  --orb-harm-a: var(--spark-harmonious-a, color-mix(in oklab, var(--spark-primary) 78%, var(--spark-accent, #a0c7ff)));
  --orb-harm-b: var(--spark-harmonious-b, color-mix(in oklab, var(--spark-primary) 72%, var(--orb-ink)));

  width: 100%;
  height: 100%;
  pointer-events: none;
  overflow: visible;
  filter: drop-shadow(0 5px 12px color-mix(in oklab, var(--orb-ink) 20%, transparent));
  transition: filter 0.42s var(--ease-paper);
}
:global(body.light-mode) .spark-orb {
  --orb-disc-core: var(--orb-pearl);
  --orb-disc-mid: var(--orb-paper);
  --orb-tint: color-mix(in oklab, var(--spark-primary) 12%, var(--orb-paper));
  --orb-rim-wash: color-mix(in oklab, var(--spark-primary) 24%, var(--orb-paper));
}

.orb-aura {
  transform-origin: 50px 50px;
  animation: orbBreath 4.2s ease-in-out infinite alternate;
}

.orb-wash-arc {
  transform-origin: 50px 50px;
  animation: orbSpinSlow 62s linear infinite reverse;
}

.orb-dial {
  transform-origin: 50px 50px;
  animation: orbSpinSlow 46s linear infinite;
  transition: transform 0.68s var(--ease-paper), opacity 0.35s ease;
}

.orb-reticle {
  transform-origin: 50px 50px;
  opacity: 0.4;
  transition: opacity 0.35s var(--ease-paper), transform 0.56s var(--ease-paper);
}

.reticle-seg {
  transition: transform 0.48s var(--ease-paper);
}

.orb-orbit {
  transform-origin: 50px 50px;
  transition: transform 0.52s var(--ease-paper), opacity 0.35s ease;
}

.orbit-comet--a {
  animation: orbComet 7.5s linear infinite;
}

.orbit-comet--b {
  animation: orbCometRev 10.5s linear infinite;
}

.orb-core-wrap {
  transform-origin: 50px 50px;
  transition: transform 0.52s cubic-bezier(0.22, 1.32, 0.36, 1);
}

.orb-star-secondary {
  transform-origin: 50px 50px;
  opacity: 0.72;
  animation: orbSpinSlow 28s linear infinite reverse;
  transition: transform 0.64s var(--ease-paper), opacity 0.36s ease;
}

.orb-star-primary {
  transform-origin: 50px 50px;
  animation: orbStarIdle 4.8s ease-in-out infinite alternate;
  transition: transform 0.56s cubic-bezier(0.22, 1.35, 0.38, 1);
}

.orb-heart {
  transform-origin: 50px 50px;
  animation: orbHeartPulse 2.9s ease-in-out infinite alternate;
}

.orb-sheen {
  transform: translateX(-86px);
  opacity: 0;
}

.orb-ripple {
  transform-origin: 50px 50px;
  opacity: 0;
  transform: scale(0.9);
}

.sat {
  transform-box: fill-box;
  transform-origin: center;
  transition: transform 0.52s var(--ease-paper), opacity 0.32s ease;
}

.sat--a {
  animation: orbTwinkle 3.8s ease-in-out infinite;
}

.sat--b {
  animation: orbTwinkle 5.1s ease-in-out -1.9s infinite;
}

.spark-mote {
  transform-box: fill-box;
  transform-origin: center;
  animation: orbDrift 5.6s ease-in-out infinite alternate;
}

.mote--2 {
  animation-delay: -2.1s;
  animation-duration: 6.7s;
}

.mote--3 {
  animation-delay: -3.5s;
  animation-duration: 4.9s;
}

/* 悬停与键盘聚焦：焦点锁定 + 涟漪扩散 + 掠光 + 折面八芒绽放 */
.chat-float-launch:is(:hover, :focus-visible) .spark-orb {
  filter: drop-shadow(0 8px 18px color-mix(in oklab, var(--spark-primary) 34%, transparent));
}

.chat-float-launch:is(:hover, :focus-visible) .orb-ripple--a {
  animation: orbRipple 1.1s var(--ease-paper) 1 forwards;
}

.chat-float-launch:is(:hover, :focus-visible) .orb-ripple--b {
  animation: orbRipple 1.25s var(--ease-paper) 0.14s 1 forwards;
}

.chat-float-launch:is(:hover, :focus-visible) .orb-reticle {
  opacity: 0.96;
  transform: scale(0.93) rotate(45deg);
}

.chat-float-launch:is(:hover, :focus-visible) .orb-dial {
  opacity: 0.95;
  animation-duration: 14s;
}

.chat-float-launch:is(:hover, :focus-visible) .orb-orbit {
  transform: scale(1.07);
}

.chat-float-launch:is(:hover, :focus-visible) .orbit-comet--a {
  animation-duration: 2.8s;
}

.chat-float-launch:is(:hover, :focus-visible) .orbit-comet--b {
  animation-duration: 3.6s;
}

.chat-float-launch:is(:hover, :focus-visible) .orb-core-wrap {
  transform: scale(1.14);
}

.chat-float-launch:is(:hover, :focus-visible) .orb-star-secondary {
  opacity: 1;
  transform: scale(1.18) rotate(90deg);
}

.chat-float-launch:is(:hover, :focus-visible) .orb-star-primary {
  transform: rotate(90deg);
}

.chat-float-launch:is(:hover, :focus-visible) .orb-sheen {
  animation: orbSheenSweep 0.85s var(--ease-paper) 1 forwards;
}

.chat-float-launch:is(:hover, :focus-visible) .sat--a {
  transform: translate(3px, -3px) scale(1.3) rotate(22deg);
}

.chat-float-launch:is(:hover, :focus-visible) .sat--b {
  transform: translate(-3px, 3px) scale(1.22) rotate(-22deg);
}

/* 忙碌态（生成 / 工具调用中）：持续共振星盘与加速流光 */
.busy .orb-aura {
  animation-duration: 1.05s;
}

.busy .orb-ripple--a {
  animation: orbRipple 1.8s var(--ease-paper) infinite;
}

.busy .orb-ripple--b {
  animation: orbRipple 1.8s var(--ease-paper) 0.9s infinite;
}

.busy .orb-reticle {
  opacity: 0.9;
  animation: orbReticlePulse 1.6s ease-in-out infinite alternate;
}

.busy .orb-dial {
  animation-duration: 9s;
}

.busy .orbit-comet--a {
  stroke-dasharray: 38 62;
  animation-duration: 2.1s;
}

.busy .orbit-comet--b {
  stroke-dasharray: 32 68;
  animation-duration: 2.7s;
}

.busy .orb-star-primary {
  animation: orbStarBusy 1.3s ease-in-out infinite alternate;
}

.busy .orb-star-secondary {
  opacity: 1;
  animation-duration: 6s;
}

@keyframes orbBreath {
  from {
    transform: scale(0.92);
    opacity: 0.68;
  }
  to {
    transform: scale(1.06);
    opacity: 1;
  }
}

@keyframes orbSpinSlow {
  from {
    transform: rotate(0deg);
  }
  to {
    transform: rotate(360deg);
  }
}

@keyframes orbComet {
  from {
    stroke-dashoffset: 0;
  }
  to {
    stroke-dashoffset: -100;
  }
}

@keyframes orbCometRev {
  from {
    stroke-dashoffset: 0;
  }
  to {
    stroke-dashoffset: 100;
  }
}

@keyframes orbStarIdle {
  from {
    transform: scale(0.97) rotate(-2deg);
  }
  to {
    transform: scale(1.03) rotate(2deg);
  }
}

@keyframes orbStarBusy {
  from {
    transform: scale(0.94) rotate(-6deg);
  }
  to {
    transform: scale(1.1) rotate(6deg);
  }
}

@keyframes orbHeartPulse {
  from {
    transform: scale(0.92);
    opacity: 0.85;
  }
  to {
    transform: scale(1.14);
    opacity: 1;
  }
}

@keyframes orbTwinkle {
  0%,
  100% {
    opacity: 0.42;
    transform: scale(0.76);
  }
  50% {
    opacity: 1;
    transform: scale(1.15) rotate(16deg);
  }
}

@keyframes orbDrift {
  from {
    opacity: 0.3;
    transform: translate(-1.5px, 2px);
  }
  to {
    opacity: 0.92;
    transform: translate(2.5px, -3px);
  }
}

@keyframes orbRipple {
  0% {
    opacity: 0.72;
    transform: scale(0.94);
  }
  100% {
    opacity: 0;
    transform: scale(1.38);
  }
}

@keyframes orbSheenSweep {
  0% {
    opacity: 0;
    transform: translateX(-82px);
  }
  20% {
    opacity: 1;
  }
  100% {
    opacity: 0;
    transform: translateX(96px);
  }
}

@keyframes orbReticlePulse {
  from {
    transform: scale(0.98) rotate(0deg);
  }
  to {
    transform: scale(0.91) rotate(45deg);
  }
}

@media (prefers-reduced-motion: reduce) {
  .spark-orb,
  .spark-orb * {
    animation: none !important;
    transition: none !important;
  }
  .orb-ripple,
  .orb-sheen {
    opacity: 0;
  }
}
</style>
