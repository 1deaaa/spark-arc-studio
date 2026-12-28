<script lang="ts">
const illustrations = ['quill', 'crane', 'sail'] as const;
type Illustration = typeof illustrations[number];
let remaining: Illustration[] = [];
let last: Illustration | undefined;

// 每轮都能看到三幅画，换轮时也不连抽同一幅。
function drawIllustration() {
  if (!remaining.length) remaining = [...illustrations];
  const candidates = remaining.filter(item => item !== last);
  const choice = candidates[Math.floor(Math.random() * candidates.length)];
  remaining.splice(remaining.indexOf(choice), 1);
  last = choice;
  return choice;
}
</script>

<script setup lang="ts">
import { useId } from 'vue';

const uid = 'leaf-' + useId();
const scene = drawIllustration();
const wash = 'url(#' + uid + '-wash)';
const pigment = 'url(#' + uid + '-pigment)';
const leaf = 'url(#' + uid + '-leaf)';
const rhythm = (4.6 + Math.random() * 1.1).toFixed(2) + 's';
const grain = Math.floor(Math.random() * 127);
const tilt = Math.random() * 10 - 5;
// 墨点避开画心，沿两翼聚散。随机只在装裱时取一次。
const spatters = Array.from({ length: 22 }, (_, i) => {
  const angle = (Math.random() - .6) * 1.65;
  const r = 63 + Math.random() * 34;
  const x = 110 + (i % 2 ? -1 : 1) * r * Math.cos(angle);
  const y = 93 + r * Math.sin(angle);
  return {
    transform: 'translate(' + x + ' ' + y + ') rotate(' + Math.random()*180 + ') scale(' + (.35 + Math.random()**3 * 1.65) + ')',
    opacity: .25 + Math.random() * .55,
  };
});
</script>

<template>
  <div class="spark-loader-wrapper" aria-hidden="true" :style="{ '--verse': rhythm }">
    <svg viewBox="0 0 220 190" fill="none" stroke-linejoin="round" stroke-linecap="round"
      focusable="false" :data-illustration="scene">
      <defs>
        <linearGradient :id="uid+'-wash'" x1="0" y1="0" x2=".88" y2="1">
          <stop stop-color="var(--mist)" stop-opacity=".1"/>
          <stop offset=".43" stop-color="var(--mist)" stop-opacity=".34"/>
          <stop offset=".74" stop-color="var(--dye)" stop-opacity=".31"/>
          <stop offset="1" stop-color="var(--violet)" stop-opacity="0"/>
        </linearGradient>
        <linearGradient :id="uid+'-pigment'" x1=".12" y1=".12" x2=".74" y2=".96">
          <stop stop-color="var(--mist)"/>
          <stop offset=".43" stop-color="var(--dye)"/>
          <stop offset=".8" stop-color="var(--violet)"/>
          <stop offset="1" stop-color="currentColor"/>
        </linearGradient>
        <linearGradient :id="uid+'-leaf'" x1=".28" y1=".1" x2=".35" y2="1">
          <stop stop-color="var(--sheet)"/>
          <stop offset=".58" stop-color="var(--tint)"/>
          <stop offset="1" stop-color="var(--dye)" stop-opacity=".69"/>
        </linearGradient>
        <!-- 只在静止的底色上造纸纹。活动的纸页和笔尖不重算噪声。 -->
        <filter :id="uid+'-paper'" x="-15%" y="-20%" width="130%" height="140%" color-interpolation-filters="sRGB">
          <feTurbulence type="fractalNoise" baseFrequency=".052 .072" numOctaves="3" :seed="grain" result="fibres"/>
          <feDisplacementMap in="SourceGraphic" in2="fibres" scale="17" xChannelSelector="R" yChannelSelector="B" result="edge"/>
          <feColorMatrix in="fibres" values="0 0 0 0 0  0 0 0 0 0  0 0 0 0 0  1.5 1 0 0 -0.54" />
          <feComposite in="edge" operator="in"/>
        </filter>
        <path :id="uid+'-star'" d="M0-11C1 -3 2 -1 8 0C2 1 1 3 0 11C-1 3-2 1-8 0C-2-1-1-3 0-11Z"/>
      </defs>

      <g :transform="'rotate('+tilt+' 110 95)'">
        <g :filter="'url(#'+uid+'-paper)'">
          <path :fill="wash" fill-rule="evenodd" d="M27 120Q7 93 40 89T48 66Q30 53 66 51C73 22 101 41 117 29S167 30 161 58Q191 54 182 79C218 88 171 105 196 127Q163 160 116 147L48 151Z M53 93Q90 33 139 56L165 74Q104 61 98 104Z"/>
          <path :fill="wash" d="M16 110C57 107 44 64 76 75C100 81 139 49 171 59L146 74Q130 98 202 96L181 125L49 147Z"/>
          <path fill="var(--violet)" opacity=".34" d="M11 151Q66 139 81 147L189 136L173 145L200 147L113 166L39 156L59 152Z"/>
          <path fill="var(--mist)" opacity=".27" d="M29 96Q60 52 96 66L146 49Q126 64 83 78L44 111Z"/>
        </g>
        <g :fill="pigment">
          <path v-for="(s,i) in spatters" :key="i" v-bind="s" d="M-1 .4Q-1.7-1.5 .1-1Q1.6-1 1 .6Q0 1.8-1 .4Z"/>
        </g>
      </g>
      <g stroke="var(--dye)">
        <path opacity=".42" stroke-width=".9" d="M47 88Q51 54 89 36M41 83L44 76M166 58Q175 67 178 80"/>
        <path class="trace" stroke-width="1.5" stroke-dasharray="42 58" pathLength="100" d="M26 115C13 80 104 6 165 43Q199 63 153 104"/>
        <path opacity=".47" stroke-width=".8" stroke-dasharray="1 5" d="M35 101C27 68 110-3 165 44"/>
      </g>

      <g stroke="var(--dye)" stroke-width=".95">
        <path opacity=".47" d="M14 132L24 133M9 137L43 139M183 144L207 141M179 148L191 147M75 164L130 166M98 170H121"/>
        <path opacity=".62" d="M22 92Q25 95 31 93L57 91M168 72Q178 76 195 71M189 75L202 74"/>
        <path stroke-width=".7" d="M56 155L90 161M129 160L145 156M141 162L147 160"/>
      </g>
      <g fill="var(--dye)">
        <path class="fleck" d="M25 119Q19 117 21 114Q26 111 25 119ZM30 112Q29 110 31 109L32 111Z"/>
        <path class="fleck late" d="M196 111Q191 108 195 106Q199 106 196 111ZM201 116L203 112L205 114Z"/>
      </g>
      <!-- 暗衬、书脊、层叠页口与藏在纸页间的丝带。 -->
      <g stroke="currentColor" stroke-width="1.65">
        <path :fill="pigment" d="M25 134L49 110Q91 108 110 133Q139 105 171 111L197 134L120 158Q111 167 101 158Z"/>
        <path :fill="leaf" d="M33 122L30 133Q69 139 104 155Q110 161 116 155Q149 140 190 132L187 120Z"/>
        <path stroke-width=".95" opacity=".72" d="M34 129Q75 135 101 150M44 133Q79 142 97 150M119 151Q142 138 180 132M140 141L187 127"/>
        <path :fill="pigment" stroke-width="1.2" d="M145 135Q161 147 162 162L154 158L151 167Q151 149 137 139Z"/>
        <path :fill="leaf" d="M110 149C95 132 43 126 29 125Q39 113 43 102Q83 100 110 128Q133 102 177 103L191 124C165 127 134 131 110 149Z"/>
        <path fill="var(--sheet)" d="M110 148Q78 124 35 121Q49 105 51 96Q88 98 110 126Q133 100 170 96L185 120Q139 123 110 148Z"/>
        <path fill="var(--tint)" stroke="none" d="M48 118L57 102Q97 112 110 143Q123 116 165 103L178 118Q139 120 110 147Q81 122 48 118Z"/>
        <path stroke-width="1.12" d="M110 126L110 147M58 106Q73 108 83 115M54 111Q68 113 77 117M50 115L62 117M138 117Q151 110 161 108M144 119L165 113M156 119L169 116"/>
        <path stroke="var(--sheet)" stroke-width=".95" d="M51 143L93 154M127 153L144 148M164 142L183 136M152 147L156 155"/>
      </g>
      <g v-if="scene==='quill'" stroke="currentColor">
        <path class="writing" pathLength="100" stroke-width="1.7" d="M90 133C68 130 99 106 94 121S79 133 88 123Q97 111 100 120L111 114"/>
        <g class="pen" stroke-width="1.8">
          <path :fill="pigment" d="M102 108Q95 92 106 72L106 82Q109 58 132 46L128 54Q145 36 178 21Q166 36 164 52L153 63L163 58Q157 80 135 89L142 88Q132 98 111 100Z"/>
          <path fill="var(--tint)" stroke="none" opacity=".78" d="M104 101Q117 67 171 27Q148 52 144 67L124 81L136 77Q120 93 104 101Z"/>
          <path stroke="var(--sheet)" stroke-width="1.4" d="M111 90Q122 67 160 41M113 83L118 65M124 69L129 57M129 74L151 65M121 84L133 81"/>
          <path fill="currentColor" stroke-width=".5" d="M95 124C108 90 132 61 162 38Q119 76 98 123L94 127Z"/>
          <path fill="var(--sheet)" stroke-width="1.3" d="M95 124L96 114L102 106L106 108L104 116Z"/>
          <path stroke-width="1.2" d="M96 123L100 115M99 110L104 112"/>
        </g>
      </g>
      <g v-else-if="scene==='crane'" class="bird" stroke="currentColor" stroke-width="1.9">
        <path :fill="pigment" d="M95 84L70 31L126 75L171 60L118 106Z"/>
        <path :fill="leaf" d="M38 85L61 65L74 65L105 83L170 61L113 110L83 93L68 72L62 76Z"/>
        <path fill="var(--dye)" d="M38 85L61 65L65 75Z"/>
        <path fill="var(--sheet)" stroke-width="1.3" d="M68 72L74 65L93 79L85 92Z"/>
        <path :fill="pigment" d="M84 93L104 81L113 109Z"/>
        <g class="wing">
          <path :fill="leaf" d="M93 90L115 53L158 19L137 80L113 109Z"/>
          <path :fill="pigment" d="M93 90L158 19L116 87L113 109Z"/>
          <path stroke="var(--sheet)" stroke-width="1.1" d="M104 82L141 41M110 97L114 88"/>
        </g>
        <path stroke-width="1" d="M77 96L88 103M144 84L154 77M69 96L74 100"/>
      </g>
      <g v-else>
        <path :fill="pigment" d="M87 32A29 29 0 1 0 109 76C79 89 63 54 87 32Z"/>
        <path stroke="currentColor" stroke-width="1.5" d="M132 41Q138 38 141 43Q143 36 151 36M152 53Q156 50 159 53Q160 49 166 48"/>
        <g class="ship" stroke="currentColor" stroke-width="1.8">
          <path :fill="pigment" d="M64 96Q112 105 157 94L138 112Q116 116 84 112Z"/>
          <path :fill="leaf" d="M111 39Q92 76 76 91L109 94Z"/>
          <path :fill="pigment" d="M116 46Q143 65 151 88L115 94Q125 74 116 46Z"/>
          <path fill="var(--sheet)" stroke="none" opacity=".74" d="M119 51Q143 79 146 86L137 87Q134 71 119 51"/>
          <path stroke="var(--sheet)" stroke-width="1.2" d="M79 102Q111 107 143 101M126 65Q132 80 129 86"/>
          <path fill="var(--dye)" d="M112 100L114 30L92 36L113 41"/>
        </g>
        <path fill="var(--tint)" stroke="currentColor" stroke-width="1.6" d="M58 111Q74 104 93 113T128 112T165 108Q151 106 134 118L111 133Q88 113 58 111Z"/>
        <path class="writing" stroke="var(--dye)" stroke-width="1.7" pathLength="100" d="M73 116C95 109 100 134 131 118Q143 111 158 112"/>
      </g>

      <g :fill="pigment">
        <g transform="translate(51 57)"><use class="flare" :href="'#'+uid+'-star'"/></g>
        <g transform="translate(180 89) scale(.68)"><use class="flare late" :href="'#'+uid+'-star'"/></g>
        <g transform="translate(94 19) scale(.45)"><use class="flare" :href="'#'+uid+'-star'"/></g>
        <g transform="translate(110 129)">
          <use class="ember" :href="'#'+uid+'-star'" stroke="var(--sheet)" stroke-width="1" paint-order="stroke"/>
        </g>
      </g>
    </svg>
  </div>
</template>

<style scoped>
.spark-loader-wrapper {
  --sheet: var(--paper, var(--spark-bg, Canvas));
  --dye: var(--spark-primary, currentColor);
  --tint: color-mix(in oklab, var(--dye) 23%, var(--sheet));
  --violet: var(--spark-harmonious-a, var(--dye));
  --mist: var(--spark-harmonious-b, var(--dye));
  color: color-mix(in oklab, var(--spark-primary, currentColor) 40%, var(--ink, var(--spark-text, CanvasText)));
  width: 204px;
  aspect-ratio: 220 / 190;
  max-width: 100%;
  flex: none;
  pointer-events: none;
}
svg { display: block; width: 100%; height: 100%; }
.pen { transform-origin: 96px 123px; animation: dip var(--verse) ease-in-out infinite; }
.bird { transform-origin: 110px 74px; animation: glide var(--verse) ease-in-out infinite; }
.wing { transform-origin: 102px 96px; animation: fold calc(var(--verse) / 2) ease-in-out infinite; }
.ship { transform-origin: 111px 107px; animation: tide var(--verse) ease-in-out infinite; }
.writing { stroke-dasharray: 100; animation: write var(--verse) ease-in-out infinite; }
.trace { opacity: .63; animation: trail var(--verse) ease-in-out infinite; }
.flare { animation: glint calc(var(--verse) / 2) ease-in-out infinite; }
.fleck { animation: drift var(--verse) ease-in-out infinite; }
.late { animation-delay: -1.3s; }
@keyframes drift {
  0%, 100% { transform: translateY(1px); opacity: .15; }
  44% { opacity: .84; }
  85% { transform: translateY(-14px); opacity: 0; }
}
.ember { animation: kindling var(--verse) ease-in-out infinite; }

@keyframes dip {
  0%, 100% { transform: translate(-8px, 7px) rotate(-4deg); }
  14% { transform: translate(-4px, -6px) rotate(3deg); }
  25% { transform: translate(-8px, 3px) rotate(-2deg); }
  42% { transform: translate(4px, -4px) rotate(4deg); }
  54% { transform: translate(14px, -9px) rotate(8deg); }
  73% { transform: translate(7px, -14px) rotate(1deg); }
}
@keyframes glide {
  0%, 100% { transform: translate(2px, 4px) rotate(-3deg); }
  45% { transform: translate(-5px, -5px) rotate(3deg); }
  73% { transform: translate(-1px, 1px) rotate(-1deg); }
}
@keyframes fold {
  0%, 100% { transform: scaleY(.99); }
  54% { transform: rotate(45deg) scaleY(.65) rotate(-45deg); }
}
@keyframes tide {
  0%, 100% { transform: translate(-5px, 1px) rotate(-4deg); }
  28% { transform: translate(0, -4px) rotate(1deg); }
  55% { transform: translate(6px, 2px) rotate(5deg); }
  78% { transform: translate(1px, -2px) rotate(-1deg); }
}
@keyframes write {
  0% { stroke-dashoffset: 100; opacity: 1; }
  54%, 76% { stroke-dashoffset: 0; opacity: 1; }
  100% { stroke-dashoffset: 0; opacity: 0; }
}
@keyframes trail {
  0% { stroke-dashoffset: 42; opacity: 0; }
  30% { opacity: .68; }
  84%, 100% { stroke-dashoffset: -58; opacity: 0; }
}
@keyframes glint {
  0%, 100% { opacity: .52; transform: scale(.68); }
  45% { opacity: 1; transform: scale(1.1); }
}
@keyframes kindling {
  0%, 42%, 100% { opacity: 0; transform: scale(.2); }
  55% { opacity: 1; transform: translate(-2px, -6px) scale(1); }
  75% { opacity: .84; transform: translate(-11px, -19px) scale(.7); }
  94% { opacity: 0; transform: translate(-8px, -32px) scale(.25); }
}
@media (prefers-reduced-motion: reduce) {
  .spark-loader-wrapper svg * { animation: none; }
  .trace { opacity: 0; }
}
</style>
