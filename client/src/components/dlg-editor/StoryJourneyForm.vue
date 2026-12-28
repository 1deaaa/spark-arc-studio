<template>
  <fieldset :disabled="disabled">
    <label class="line"><input type="checkbox" :checked="!!value" @change="toggle" />{{ t('journey.include') }}</label>
    <template v-if="value">
      <input v-model.trim="value.place" maxlength="80" :placeholder="t('journey.place')" :aria-label="t('journey.place')" />
      <select :value="precision" :aria-label="t('journey.precision')" @change="setTime(($event.target as HTMLSelectElement).value)">
        <option v-for="key in ['none','fixed','range']" :key="key" :value="key">{{ t('journey.'+key) }}</option>
      </select>
      <template v-for="key in bounds" :key="key">
        <div v-if="value[key]" class="clock">
          <label>{{ t('journey.'+key) }}
            <input v-model.number="value[key].day" type="number" min="1" max="1000000" inputmode="numeric" />
          </label>
          <input v-model="value[key].clock" type="time" :aria-label="t('journey.'+key)" />
        </div>
      </template>
      <select :value="value.from_note || ''" :aria-label="t('journey.from')" @change="setFrom(($event.target as HTMLSelectElement).value)">
        <option value="">{{ t('journey.independent') }}</option>
        <option v-if="value.from_note && !events.some(n => n.id === value?.from_note)" :value="value.from_note">{{ t('journey.missing') }}</option>
        <option v-for="item in events" :key="item.id" :value="item.id">
          {{ t('journey.from') }} · {{ item.moment?.journey?.place }} {{ item.text.slice(0,30) }} · {{ item.hit.display_path }}
        </option>
      </select>
      <label v-if="value.from_note" class="line">{{ t('journey.duration') }}
        <input v-model.number="value.minutes" inputmode="numeric" type="number" min="0" max="1000000000" />
      </label>
      <small v-else-if="!events.length">{{ t('journey.hint') }}</small>
      <label class="line"><input v-model="value.reported" type="checkbox" />{{ t('journey.reported') }}</label>
      <small v-if="invalidJourney(value)" role="alert">{{ t('journey.invalid') }}</small>
      <small v-else-if="trial" aria-live="polite">
        <strong v-if="trial.current.short">{{ t('journey.short',{n:trial.current.short}) }}</strong>
        <strong v-else-if="trial.blocked">{{ trial.blocked.note.hit.display_path }} · {{ trial.blocked.route.place }}
          {{ t('journey.short',{n:trial.blocked.short}) }}</strong>
        <span v-else-if="trial.current.reason && value.from_note">{{ t('journey.'+trial.current.reason) }}</span>
        <span v-else-if="trial.current.arrival != null && value.at">{{ t('journey.feasible') }}</span>
      </small>
    </template>
  </fieldset>
</template>
<script setup lang="ts">
import { computed } from 'vue';
import { useI18n } from 'vue-i18n';
import type { NovelNote, StoryJourney } from '@/services/novelSearch';
import { invalidJourney, itinerary } from '@/utils/storyJourney';

const props = defineProps<{ notes:NovelNote[]; note:NovelNote; disabled:boolean }>();
const value = defineModel<StoryJourney|null>();
const { t } = useI18n();
const bounds = ['at','until'] as const;
const events = computed(() => props.notes.filter(n => n.id !== props.note.id && n.moment?.journey));
const precision = computed(() => value.value?.until ? 'range' : value.value?.at ? 'fixed' : 'none');

// 试算只替换草稿，取消后原始时间和其它事件都不受影响。
const trial = computed(() => {
  if (!value.value || invalidJourney(value.value) || !props.note.moment) return;
  const current = { ...props.note, moment:{...props.note.moment, journey:value.value} };
  const siblings = props.notes.filter(n => n.id !== current.id);
  const { narrative, sources } = itinerary([current, ...siblings]);
  const blocked = narrative.slice(1).find(s => s.short && sources(s).includes(narrative[0]));
  return { current:narrative[0], blocked };
});

function toggle() {
  value.value = value.value ? null : { at:null, until:null, place:'', from_note:null, minutes:0, reported:false };
}
function setTime(mode:string) {
  const j = value.value!;
  j.at = mode === 'none' ? null : j.at ?? { day:1, clock:'' };
  j.until = mode === 'range' ? { day:j.at!.day, clock:'' } : null;
}
function setFrom(id:string) {
  const j = value.value!;
  j.from_note = id || null;
  if (!id) j.minutes = 0;
}
</script>
<style scoped>
fieldset { display:grid; gap:10px; min-width:0; margin:0; padding:8px 0; border:none; }
label,.line,.clock { display:flex; gap:8px; align-items:center; min-width:0; }
.clock > * { flex:1; }
input,select { min-width:0; max-width:100%; font:inherit; color:inherit; accent-color:var(--spark-revision-mark); }
select,input:not([type=checkbox]) { box-sizing:border-box; border:1px solid var(--spark-border); border-radius:6px;
  background:var(--spark-revision-paper,var(--spark-bg)); padding:7px 5px; }
input[type=number] { width:5em; flex:1; }
label { cursor:pointer; }
small { line-height:1.6; }
small[role=alert] { color:var(--spark-revision-mark); }
</style>
