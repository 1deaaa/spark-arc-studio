<template>
  <div class="impact">
    <div v-for="side in sides" :key="side">
      <b>{{ side === 'baseline' ? 'A' : 'B' }}</b>
      {{ routes[side]?.choices.join(' → ') || '—' }}
    </div>
    <p v-if="!items.length">{{ t('routeKnowledge.none') }}</p>
    <details v-for="{ group, cards } in groups" :key="group" :open="group !== 'unchanged'">
      <summary>{{ t(`routeFacts.${group}`) }} · {{ cards.length }}</summary>
      <article v-for="item in cards" :key="JSON.stringify([item.perspective, item.character, item.fact])">
        <strong>{{ item.character }} · {{ item.fact }}</strong>
        <div>{{ t(`routeFacts.${item.perspective}`) }} <span v-if="item.shared">· {{ t('routeFacts.shared') }}</span></div>
        <div class="pair">
          <div v-for="side in sides" :key="side" class="trail">
            <b>{{ side === 'baseline' ? 'A' : 'B' }}</b>
            <template v-if="item[side]">
              {{ t(item[side].known === null ? 'routeFacts.unsure' : item[side].known ? 'routeFacts.yes' : 'routeFacts.no') }}
              <div>{{ item[side].basis }}</div>
              <div v-for="link in links(item, side)" :key="link.label">
                <ui-button v-if="side === 'current'" text type="primary" @click="emit('seek', link.step)">
                  {{ t(link.label) }} #{{ link.step + 1 }}
                </ui-button>
                <span v-else>{{ t(link.label) }} #{{ link.step + 1 }}</span>
                <div class="quote">{{ routes[side]?.history[link.step]?.position.node.txt }}</div>
              </div>
              <small>{{ t('routeFacts.uses', { n: item[side].uses }) }}</small>
            </template>
            <span v-else>{{ t('routeFacts.absent') }}</span>
          </div>
        </div>
        <div v-if="item.affected_count || item.removed_uses" class="links">
          <small>{{ t('routeFacts.changes', { n: item.affected_count, lost: item.removed_uses }) }}</small>
          <ui-button v-for="step in item.affected_steps" :key="step" size="tiny" secondary @click="emit('seek', step)">
            #{{ step + 1 }}
          </ui-button>
          <small v-if="item.affected_count > item.affected_steps.length">…</small>
        </div>
      </article>
    </details>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue';
import { UiButton } from '@/components/controls';
import { useI18n } from 'vue-i18n';
import { inspectReplay, type ReplayStep } from '@/services/arcReplay';
import type { Impact, RouteSample } from '@/services/routeKnowledge';
import { useSceneStore } from '../stores/sceneStore';

const props = defineProps<{ items: Impact[]; baseline: RouteSample; steps: ReplayStep[] }>();
const emit = defineEmits<{ seek: [step: number] }>();
const { t } = useI18n();
const store = useSceneStore();
const sides = ['baseline', 'current'] as const;
const scenes = computed(() => Array.isArray(store.scriptData) ? store.scriptData : []);
const routes = computed(() => ({
  baseline: inspectReplay(scenes.value, props.baseline.steps),
  current: inspectReplay(scenes.value, props.steps),
}));
const groups = computed(() => ['conflict', 'review', 'unknown', 'unchanged']
  .map(group => ({ group, cards: props.items.filter(item => item.group === group) }))
  .filter(row => row.cards.length));

function links(item: Impact, side: typeof sides[number]) {
  const trail = item[side];
  if (!trail) return [];
  const entries: { label: string; step: number }[] = [];
  if (trail.first_step !== null) entries.push({ label: 'routeFacts.first', step: trail.first_step });
  if (trail.evidence_step !== null && trail.evidence_step !== trail.first_step) {
    entries.push({ label: 'routeKnowledge.source', step: trail.evidence_step });
  }
  const target = side === 'baseline' ? item.baseline_step : item.current_step;
  if (target !== null) entries.push({ label: 'routeFacts.affected', step: target });
  return entries;
}
</script>

<style scoped>
.impact { overflow-wrap: anywhere; }
summary { cursor: pointer; padding-block: 8px; font-weight: 600; }
article { border-block-start: 1px solid #8884; padding-block: 10px; }
.pair { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(190px, 100%), 1fr)); gap: 8px; margin-top: 6px; }
.trail { padding: 10px; background: #8881; border-radius: 8px; }
.links { display: flex; flex-wrap: wrap; align-items: center; gap: 6px; padding-top: 6px; }
.quote { display: -webkit-box; -webkit-line-clamp: 3; -webkit-box-orient: vertical; overflow: hidden; opacity: .8; }
</style>
