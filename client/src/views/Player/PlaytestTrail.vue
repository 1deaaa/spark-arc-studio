<template>
  <div v-if="at && line" class="trail">
    <div class="caption">
      <small>{{ t('choiceTrail.frame', { n: index + 1, total: history.length }) }}</small>
      <small v-if="at.visit > 1">{{ t('choiceTrail.visit', { n: at.visit }) }}</small>
    </div>
    <div v-if="changes?.length" class="turns edits">
      <button v-for="change in changes" :key="change.index" :aria-pressed="index === change.index" @click="index = change.index">
        {{ t('revisit.change', { n: change.index + 1 }) }}
      </button>
    </div>
    <div class="sheet" :key="index">
      <small>{{ line.scene }}</small>
      <template v-if="changed">
        <small>{{ t('revisit.before') }}</small><p class="old">{{ changed.before || '…' }}</p>
        <small>{{ t('revisit.after') }}</small><p>{{ changed.after || '…' }}</p>
      </template>
      <p v-else>{{ line.quote || '…' }}</p>
      <strong v-if="at.choice">↳ {{ at.choice }}</strong>
    </div>
    <div class="track">
      <button :disabled="!index" :aria-label="t('choiceTrail.previous')" @click="index--"><ChevronLeft :size="18" /></button>
      <input type="range" v-model.number="index" :min="0" :max="history.length - 1" :aria-label="t('choiceTrail.seek')" />
      <button :disabled="index >= history.length - 1" :aria-label="t('choiceTrail.next')" @click="index++"><ChevronRight :size="18" /></button>
    </div>
    <div v-if="turns.length" class="turns">
      <button v-for="turn in turns" :key="turn.i" :aria-pressed="index === turn.i" @click="index = turn.i">
        <small>{{ turn.i + 1 }}</small>{{ turn.choice }}
      </button>
    </div>
    <small v-if="canJump">{{ t(destination.choices ? 'choiceTrail.sceneComplete':'choiceTrail.scenePartial') }}</small>
    <button v-if="canJump && index !== history.length - 1" class="resume" @click="emit('jump', destination)">
      <LocateFixed :size="15" />{{ t('choiceTrail.here') }}
    </button>
  </div>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue';
import { useI18n } from 'vue-i18n';
import { ChevronLeft, ChevronRight, LocateFixed } from '@lucide/vue';
import { describePoint, jumpFromHistory, type PlaytestJump, type replayTrail } from '@/services/playtestCard';
import type { StoryScene } from '@/utils/scriptProgress';

const props = defineProps<{
  stories: StoryScene[];
  history: NonNullable<ReturnType<typeof replayTrail>>;
  canJump: boolean;
  changes?: { index: number; before: string; after: string }[];
}>();
const emit = defineEmits<{ jump: [point: PlaytestJump] }>();
const { t } = useI18n();
const index = ref(props.changes?.[0]?.index ?? 0);
const destination = computed(()=>jumpFromHistory(props.history,index.value));
watch(() => props.history, () => { index.value = props.changes?.[0]?.index ?? 0; });
const changed = computed(() => props.changes?.find(row => row.index === index.value));
const at = computed(() => props.history[index.value]);
const line = computed(() => at.value && describePoint(props.stories, at.value.point));
const turns = computed(() => props.history.flatMap(({ choice }, i) => choice ? [{ choice, i }] : []));
</script>

<style scoped>
.trail { margin: 10px 0; border-block: 1px solid var(--rule); padding-block: 10px; }
.caption, .track, button { display: flex; gap: 8px; align-items: center; justify-content: space-between; }
small { color: var(--muted); font-size: 13px; }
.sheet { padding: 12px 14px; margin: 8px 0 4px; background: linear-gradient(112deg,var(--accent-glow), transparent); }
p { color: var(--text-color); font-size: 17px; line-height: 1.75; margin: 4px 0; white-space: pre-wrap; }
.edits button { padding: 5px 7px; font-size: 13px; }
.sheet > small:first-child { display:block; margin-bottom: 6px; }
.sheet p { max-height: 22dvh; overflow: auto; }
.sheet .old { color: var(--muted); border-bottom: 1px solid var(--rule); padding-bottom: 8px; }
strong { font-weight: 500; color: var(--accent-secondary); }
button { font: inherit; color: inherit; cursor: pointer; padding: 8px; background: none; }
button:disabled { opacity: .35; cursor: default; }
input { flex: 1; min-width: 0; accent-color: var(--accent-color); cursor: pointer; }
.turns { display: flex; flex-wrap: wrap; gap: 4px; overflow-y: auto; max-height: 112px; }
.turns button { min-width: 0; text-align: left; border-bottom: 1px solid var(--rule); }
.turns button[aria-pressed=true] { color: var(--accent-secondary); border-color: currentColor; }
.resume { margin: 8px auto 0; }
@media (prefers-reduced-motion:no-preference) {
  .sheet { animation: turn .18s ease-out; }
  @keyframes turn { from { opacity: .6; transform: translateX(2px); } }
}
</style>
