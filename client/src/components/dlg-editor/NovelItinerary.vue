<template>
  <details v-if="count" class="itinerary" @toggle="open = ($event.target as HTMLDetailsElement).open">
    <summary>{{ t('journey.title') }} · {{ count }}
      <strong v-if="conflicts.length">{{ t('journey.count',{n:conflicts.length}) }}</strong>
    </summary>
    <template v-if="open">
      <p>{{ t('journey.scope') }}</p>
      <select v-model="order" :aria-label="t('journey.title')">
        <option value="narrative">{{ t('journey.narrative') }}</option>
        <option value="clock">{{ t('journey.chronological') }}</option>
        <option v-if="conflicts.length" value="conflicts">{{ t('journey.only') }}</option>
      </select>
      <article v-for="(stop,i) in visible.slice(0,limit)" :key="stop.note.id">
        <h4 v-if="order === 'clock' && i === plan.timed.length">{{ t('journey.undated') }}</h4>
        <button class="stop" :aria-expanded="focus === stop.note.id" @click="focus = focus === stop.note.id ? '' : stop.note.id">
          <small>{{ stop.note.hit.display_path }} · {{ stop.note.moment?.subject || stop.note.moment?.strand }}</small>
          <span>{{ stop.route.place }} {{ describe(stop.route) }}</span>
          <b>{{ stop.note.text }}</b>
          <strong v-if="stop.short">{{ t('journey.short',{n:stop.short}) }}</strong>
          <small v-else-if="stop.reason">{{ t('journey.'+stop.reason) }}</small>
          <small v-if="stop.arrival != null">{{ t('journey.earliest',{time:stamp(clockAt(stop.arrival))}) }}</small>
          <ChevronDown :size="16" aria-hidden="true" />
        </button>
        <section v-if="focus === stop.note.id" class="evidence">
          <div v-for="source in plan.sources(stop)" :key="source.note.id">
            <small v-if="source.route.from_note">↳ {{ t('journey.minutes',{n:source.route.minutes}) }}</small>
            <button :disabled="disabled" @click="emit('open',source.note.hit)">
              <small>{{ source.route.place }} {{ describe(source.route) }} · {{ source.note.hit.display_path }}</small>
              <span>{{ source.note.hit.before }}<mark>{{ source.note.hit.matched }}</mark>{{ source.note.hit.after }}</span>
            </button>
            <button v-if="canEdit" class="edit" :disabled="disabled" @click="emit('edit',source.note)">{{ t('journey.edit') }}</button>
          </div>
        </section>
      </article>
      <button v-if="limit < visible.length" @click="limit += 24">{{ t('novelSearch.more') }}</button>
    </template>
  </details>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue';
import { ChevronDown } from '@lucide/vue';
import { useI18n } from 'vue-i18n';
import type { StoryClock, StoryJourney, NovelHit, NovelNote } from '@/services/novelSearch';
import { clockAt, itinerary } from '@/utils/storyJourney';

const props = defineProps<{notes:NovelNote[]; disabled:boolean; canEdit:boolean}>();
const emit = defineEmits<{open:[hit:NovelHit]; edit:[note:NovelNote]}>();
const { t } = useI18n();
const plan = computed(() => itinerary(props.notes));
const count = computed(() => plan.value.narrative.length);
const conflicts = computed(() => plan.value.narrative.filter(s => s.short));
const open = ref(false);
const order = ref('narrative');
const focus = ref('');
const limit = ref(24);
const visible = computed(() => {
  const { narrative, timed, gaps } = plan.value;
  if (order.value === 'conflicts') return conflicts.value;
  return order.value === 'clock' ? [...timed,...gaps] : narrative;
});
watch(order, () => { limit.value = 24; focus.value = ''; });
function stamp(value:StoryClock) { return t('journey.stamp',{...value}); }
function describe({at,until}:StoryJourney) {
  if (!at) return t('journey.undated');
  return stamp(at) + (until ? ' – ' + (until.day === at.day ? until.clock : stamp(until)) : '');
}
</script>
<style scoped>
.itinerary { margin:10px 0; padding:10px 0; border-block:1px solid var(--spark-revision-rule); }
summary,button,select { color:var(--spark-revision-mark); cursor:pointer; font:inherit; }
summary { display:list-item; }
summary strong { margin-left:.65em; }
p,small { font-size:.85em; line-height:1.6; }
p { margin:6px 0; }
select { width:100%; padding:7px; border:1px solid var(--spark-revision-rule); border-radius:6px; background:var(--spark-revision-paper); }
button { display:grid; position:relative; gap:3px; width:100%; text-align:start; line-height:1.6; border:none;
  background:transparent; color:inherit; padding:8px 0; }
.stop { padding:14px 24px 12px 24px; }
.stop::before { content:''; position:absolute; left:7px; top:0; bottom:0; width:2px;
  background:linear-gradient(transparent,var(--spark-revision-mark) 20%,var(--spark-revision-rule)); transform:rotate(.6deg); }
.stop::after { position:absolute; content:''; top:20px; left:3px; width:10px; height:10px;
  border-radius:47% 53% 60% 38%; background:var(--spark-revision-mark); box-shadow:0 0 0 4px var(--spark-revision-wash); }
.stop svg { position:absolute; right:3px; top:20px; }
.stop[aria-expanded=true] svg { transform:rotate(180deg); }
.stop[aria-expanded=true],button:hover { background:linear-gradient(105deg,var(--spark-revision-wash),transparent); }
b { font-weight:500; }
strong { width:fit-content; border-bottom:2px dotted currentColor; }
.stop span,mark,.edit,strong { color:var(--spark-revision-mark); }
.evidence { padding:6px 0 8px 20px; }
.evidence > div { padding:8px 0; border-bottom:1px dashed var(--spark-revision-rule); }
.edit { width:fit-content; font-size:.9em; padding:4px 8px; }
mark { background:var(--spark-revision-wash); }
@media(prefers-reduced-motion:no-preference) { .stop svg { transition:transform .18s; } }
</style>
