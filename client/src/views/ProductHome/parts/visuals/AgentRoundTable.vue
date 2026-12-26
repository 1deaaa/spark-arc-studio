<!--
  AgentRoundTable · 六位 Agent 圆桌
  size='mini'  → 小尺寸微缩预览（用于 Hero）
  size='full'  → 大尺寸完整交互（用于 ActEnsemble）
-->
<template>
  <div class="round-table" :class="[`is-${size}`]">
    <svg
      class="table-svg"
      :viewBox="viewBox"
      width="100%"
      height="100%"
      xmlns="http://www.w3.org/2000/svg"
    >
      <defs>
        <!-- 桌面纹理渐变 -->
        <radialGradient id="tbl-grad" cx="50%" cy="50%" r="55%">
          <stop offset="0%" stop-color="var(--paper)" />
          <stop offset="60%" stop-color="var(--paper-deep, var(--soft))" />
          <stop offset="100%" stop-color="var(--paper-deep, var(--soft))" />
        </radialGradient>

      </defs>

      <!-- 圆桌 -->
      <circle :cx="cx" :cy="cy" :r="tableR" fill="url(#tbl-grad)" stroke="var(--ink-ghost, var(--rule))" stroke-width="1.2" />
      <circle :cx="cx" :cy="cy" :r="tableR - 8" fill="none" stroke="var(--ink-ghost, var(--rule))" stroke-width="0.8" stroke-dasharray="2 3" />

      <!-- 中心徽记 -->
      <g :transform="`translate(${cx},${cy})`" class="table-crest" v-if="size === 'full'">
        <text
          text-anchor="middle"
          dy="0.35em"
          class="crest-text"
          :style="{ fontSize: `${tableR * 0.18}px` }"
        >
          编剧部
        </text>
        <text
          text-anchor="middle"
          :y="tableR * 0.22"
          dy="0.35em"
          class="crest-sub"
          :style="{ fontSize: `${tableR * 0.085}px` }"
        >
          SparkArc Writers' Room
        </text>
      </g>

      <!-- 六把椅子 + Agent 独特图标 -->
      <g
        v-for="seat in seats"
        :key="seat.agent.key"
        class="seat"
        role="button"
        tabindex="0"
        :aria-label="seat.agent.zh"
        :aria-pressed="activeKey === seat.agent.key"
        @keydown.enter.prevent="onClick(seat.agent.key)"
        @keydown.space.prevent="onClick(seat.agent.key)"
        @keydown.esc="onLeave"
        :transform="`translate(${seat.x},${seat.y})`"
        @mouseenter="onHover(seat.agent.key)"
        @mouseleave="onLeave"
        @click="onClick(seat.agent.key)"
      >
        <circle :r="seatR" fill="var(--paper)" />
        <g :transform="`translate(${-seatR * 0.83},${-seatR * 0.83})`">
          <AgentAvatar
            as="g"
            :agent-id="'agent_' + seat.agent.key"
            :size="seatR * 1.66"
            :active="activeKey === seat.agent.key"
          />
        </g>

        <!-- 名字（full 尺寸才显示完整） -->
        <text
          v-if="size === 'full'"
          text-anchor="middle"
          :y="seatR + 22"
          class="seat-name"
        >{{ seat.agent.name }}</text>
        <text
          v-if="size === 'full'"
          text-anchor="middle"
          :y="seatR + 38"
          class="seat-zh"
        >{{ seat.agent.zh }}</text>
      </g>
    </svg>

    <!-- 悬停显示的职责卡片（仅 full 尺寸） -->
    <div v-if="size === 'full'" class="info-card" :class="{ 'is-visible': !!currentAgent }">
      <template v-if="currentAgent">
        <div class="info-head">
          <span class="info-name">{{ currentAgent.name }}</span>
          <span class="info-zh">{{ currentAgent.zh }}</span>
        </div>
        <p class="info-role">"{{ currentAgent.role }}"</p>
        <p class="info-work">{{ currentAgent.work }}</p>
        <code class="info-sig">{{ currentAgent.signature }}</code>
      </template>
      <template v-else>
        <p class="info-hint">悬停圆桌上的任意一位——他会告诉你他是谁。</p>
      </template>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue';
import AgentAvatar from '@/components/share/AgentAvatar.vue';
import { ensemble } from '../../homeContent';

const props = withDefaults(defineProps<{ size?: 'mini' | 'full' }>(), {
  size: 'full',
});

const activeKey = ref<string>('');

/** 圆桌几何参数（统一 viewBox 420×420） */
const cx = 210;
const cy = 210;
const tableR = computed(() => (props.size === 'mini' ? 140 : 160));
const seatR = computed(() => (props.size === 'mini' ? 22 : 34));
const orbitR = computed(() => (props.size === 'mini' ? 165 : 192));
const viewBox = computed(() => props.size === 'mini' ? '0 0 420 420' : '-46 -24 512 512');

/** 6 位 Agent 环形排布：Director 在顶部，其他五位环绕 */
const seats = computed(() => {
  const order = ['director', 'muse', 'lorebook', 'showrunner', 'scriptwriter', 'critic'];
  const ordered = order
    .map((k) => ensemble.agents.find((a) => a.key === k))
    .filter((a): a is NonNullable<typeof a> => !!a);

  return ordered.map((agent, i) => {
    // 顶部起算，顺时针
    const angle = -Math.PI / 2 + (i * Math.PI * 2) / ordered.length;
    return {
      agent,
      x: cx + Math.cos(angle) * orbitR.value,
      y: cy + Math.sin(angle) * orbitR.value,
    };
  });
});

const currentAgent = computed(() =>
  ensemble.agents.find((a) => a.key === activeKey.value) ?? null
);

function onHover(key: string) {
  activeKey.value = key;
}
function onLeave() {
  activeKey.value = '';
}
function onClick(key: string) {
  activeKey.value = activeKey.value === key ? '' : key;
}
</script>

<style scoped>
.round-table {
  position: relative;
  width: 100%;
  height: 100%;
}
.table-svg {
  width: 100%;
  height: 100%;
  display: block;
}

.seat {
  cursor: pointer;
}

.crest-text {
  font-family: var(--font-display);
  fill: var(--ink);
  letter-spacing: 0.1em;
}
.crest-sub {
  font-family: var(--font-mono);
  fill: var(--ink-soft, var(--ink));
  letter-spacing: 0.2em;
}

.seat-name {
  font-family: var(--font-display);
  font-size: 14px;
  fill: var(--ink);
  letter-spacing: 0.08em;
}
.seat-zh {
  font-family: var(--font-hand);
  font-size: 13px;
  fill: var(--ink-soft, var(--ink));
}

.seat:focus-visible {
  outline: none;
}
.seat:focus-visible > circle {
  stroke: var(--spark-primary);
}

/* 悬停信息卡 */
.info-card {
  position: absolute;
  left: 50%;
  top: 50%;
  transform: translate(-50%, -50%);
  width: 260px;
  min-height: 110px;
  padding: 1rem 1.2rem;
  background: var(--paper);
  border: 1px solid var(--ink-ghost, var(--rule));
  border-radius: 10px;
  pointer-events: none;
  opacity: 0;
  transition: opacity 180ms ease;
  text-align: center;
}
.info-card.is-visible { opacity: 1; }
.info-head {
  display: flex;
  align-items: baseline;
  justify-content: center;
  gap: 0.6rem;
  margin-bottom: 0.6rem;
  border-bottom: 1px dashed var(--ink-ghost, var(--rule));
  padding-bottom: 0.5rem;
}
.info-name {
  font-family: var(--font-display);
  font-size: 1.15rem;
  color: var(--ink);
  letter-spacing: 0.08em;
}
.info-zh {
  font-family: var(--font-hand);
  font-size: 1rem;
  color: var(--ember-deep);
}
.info-role {
  font-family: var(--font-hand);
  font-size: 1rem;
  color: var(--ink);
  margin: 0 0 0.35rem;
}
.info-work {
  font-size: 0.85rem;
  color: var(--ink-soft, var(--ink));
  margin: 0 0 0.5rem;
  line-height: 1.6;
}
.info-sig {
  display: inline-block;
  font-family: var(--font-mono);
  font-size: 0.72rem;
  color: var(--moss);
  background: var(--paper-deep, var(--soft));
  padding: 2px 8px;
  border-radius: 2px;
  letter-spacing: 0.05em;
}
.info-hint {
  font-family: var(--font-hand);
  font-size: 0.95rem;
  color: var(--ink-soft, var(--ink));
  margin: 0;
  opacity: 0.8;
}
</style>
