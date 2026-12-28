<template>
  <section class="rhythm">
    <p>{{ t('bookRhythm.scope') }}</p>
    <NovelItinerary :notes="inOrder" :disabled="disabled" :can-edit="canEdit" @open="emit('open',$event)" @edit="emit('edit',$event)" />
    <select v-model="layer" :aria-label="t('bookRhythm.layer')">
      <option v-for="key in rhythmLayers" :key="key" :value="key">{{ t('bookRhythm.'+key) }}</option>
    </select>
    <details v-if="layer === 'pov' && viewpoints.unknown">
      <summary>{{ t('journey.pov',{n:viewpoints.switches.size,gaps:viewpoints.unknown}) }}</summary>
      <p>{{ viewpoints.gaps.map(g => g.start === g.end ? g.start+1 : (g.start+1)+'–'+(g.end+1)).join(' · ') }}</p>
    </details>
    <p v-else-if="layer === 'pov'">{{ t('journey.pov',{n:viewpoints.switches.size,gaps:0}) }}</p>
    <div v-if="bins.length" class="chart">
      <button v-for="(bin,i) of bins" :key="bin.start" :aria-pressed="selected === i" :aria-label="describe(i)"
        :title="describe(i)" @click="selected = i">
        <span>{{ bin.notes.length }}</span>
        <i :style="{ height:(bin.notes.length / max * 75 + 2) + 'px' }"></i>
        <small>{{ bin.start + 1 }}</small>
      </button>
    </div>
    <details v-if="subjects.length || strands.length">
      <summary>{{ t('bookRhythm.filter') }} {{ [subject,strand].filter(Boolean).join(' · ') }}</summary>
      <select v-if="subjects.length" v-model="subject" :aria-label="t('storyTime.subject')">
        <option value="">{{ t('storyTime.subject') }}</option>
        <option v-for="item in subjects" :key="item">{{ item }}</option>
      </select>
      <select v-if="strands.length" v-model="strand" :aria-label="t('storyTime.strand')">
        <option value="">{{ t('storyTime.strand') }}</option>
        <option v-for="item in strands" :key="item">{{ item }}</option>
      </select>
    </details>
    <button v-if="subject || strand" class="clear" @click="strand = subject = ''">{{ t('bookRhythm.remove') }}</button>
    <h3 v-if="bins[selected]" aria-live="polite">{{ describe(selected) }}</h3>
    <p v-if="!visible.length">{{ t('bookRhythm.empty') }}</p>
    <article v-for="note in visible.slice(0,limit)" :key="note.id">
      <button v-if="layer === 'pov' && viewpoints.switches.has(note.id)" class="cut"
        :disabled="disabled" @click="emit('open',viewpoints.switches.get(note.id)!.hit)">
        {{ t('journey.cut',{from:viewpoints.switches.get(note.id)?.moment?.subject,to:note.moment?.subject}) }}
      </button>
      <button :disabled="disabled" @click="emit('open',note.hit)">
        <small>{{ note.hit.display_path }} · {{ t(note.moment ? 'storyTime.' + note.moment.aspect : 'notes.' + note.kind) }}</small>
        <strong>{{ note.moment?.subject }} {{ note.text }}</strong>
        <span>{{ note.hit.before }}<mark>{{ note.hit.matched }}</mark>{{ note.hit.after }}</span>
      </button>
    </article>
    <button v-if="limit < visible.length" class="clear" @click="limit += 24">{{ t('novelSearch.more') }}</button>
  </section>
</template>
<script setup lang="ts">
import { computed, ref, watch } from 'vue';
import { useI18n } from 'vue-i18n';
import NovelItinerary from './NovelItinerary.vue';
import { viewpointMap, rhythmLayers, rhythmWindows, type RhythmLayer, type orderedNotes } from '@/utils/novelContinuity';
import type { NovelHit, NovelNote } from '@/services/novelSearch';

const props = defineProps<{ book: ReturnType<typeof orderedNotes>; here: number; disabled: boolean; canEdit:boolean }>();
const emit = defineEmits<{ open:[hit:NovelHit]; edit:[note:NovelNote] }>();
const { t } = useI18n();
const layer = ref<RhythmLayer>('all');
const inOrder = computed(() => props.book.ordered.map(row => row.note));
const viewpoints = computed(() => viewpointMap(props.book));
const subject = ref('');
const strand = ref('');
const limit = ref(24);
function labels(key:'subject'|'strand') {
  return [...new Set(props.book.ordered.flatMap(({note}) => note.moment?.[key] ? [note.moment[key]] : []))];
}
const subjects = computed(() => labels('subject'));
const strands = computed(() => labels('strand'));
const bins = computed(() => rhythmWindows(props.book,layer.value,subject.value,strand.value));
const max = computed(() => Math.max(1,...bins.value.map(bin => bin.notes.length)));
const selected = ref(0);
const visible = computed(() => bins.value[selected.value]?.notes ?? []);
watch(visible, () => { limit.value = 24; });
watch(() => props.book, () => {
  selected.value = Math.max(0,bins.value.findIndex(bin => bin.start <= props.here && bin.end >= props.here));
},{immediate:true});
function describe(i:number) {
  const bin = bins.value[i];
  return t(bin.start === bin.end ? 'bookRhythm.single' : 'bookRhythm.range',{start:bin.start+1,end:bin.end+1,n:bin.notes.length});
}
</script>
<style scoped>
.rhythm { min-width:0; overflow-wrap:anywhere; }
p,small { font-size: .88em; opacity:.83; line-height:1.6; }
select,button { font:inherit; color:inherit; cursor:pointer; background:none; border:0; text-align:left; }
select { display:block; border:1px solid var(--spark-revision-rule); padding:8px; width:100%; min-width:0;
  background:var(--spark-revision-paper); border-radius:6px; margin:8px 0; }
.chart { display:flex; isolation:isolate; gap:3px; padding:10px 0; }
.chart button { flex:1; display:flex; flex-direction:column; gap:4px; align-items:center; justify-content:end;
  min-width:0; padding:4px 0; color:var(--spark-revision-mark); height:148px; font-size:12px; }
.chart button[aria-pressed=true] { background:linear-gradient(170deg,transparent,var(--spark-revision-wash)); box-shadow:inset 0 -2px; }
.chart i { display:block; width:64%; max-width:25px; border-radius:35% 32% 20% 28% / 5%;
  background:linear-gradient(176deg,currentColor,color-mix(in srgb,currentColor 34%,transparent));
  clip-path:polygon(1% 0,18% 4%,39% 1%,78% 5%,97% 0,100% 65%,89% 100%,51% 96%,7% 100%,0 52%); }
.chart button:not([aria-pressed=true]) i { opacity:.5; }
button:focus-visible,select:focus-visible { outline:2px solid var(--spark-revision-mark); outline-offset:-2px; }
summary,.clear { font-size:14px; color:var(--spark-revision-mark); cursor:pointer; }
h3 { font-size:1em; font-weight:600; margin:16px 0 6px; }
article button { display:grid; gap:5px; width:100%; padding:10px 4px; line-height:1.65; border-top:1px solid var(--spark-revision-rule); }
article button.cut { font-size:.87em; color:var(--spark-revision-mark); border:0; padding:10px 0 4px; }
button:hover, mark { color:var(--spark-revision-mark); background:var(--spark-revision-wash); }
@media(prefers-reduced-motion:no-preference) { .chart i { transition:height .24s ease,opacity .2s; } }
</style>
