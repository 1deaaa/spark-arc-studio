<template>
  <section class="board">
    <div class="actions">
      <button type="button" :aria-expanded="opened" @click="opened = !opened">
        <Images :size="16" /> {{ t('frameBoard.title') }} · {{ assets.length }}
      </button>
      <button v-if="canUndo" :disabled="busy" @click="undo"><Undo2 :size="15" />{{ t('frameBoard.undo') }}</button>
    </div>
    <template v-if="opened">
      <div class="actions filter" v-if="types.length>1">
        <button v-for="key in types" :key="key" type="button" :aria-pressed="track===key"
          @click="selectType(key)">{{ t('shots.'+key) }}</button>
      </div>
      <div class="strip">
        <button v-for="asset in matching" :key="asset.id" :aria-pressed="candidate === asset"
          :title="asset.title || asset.id" @click="selected = asset.id">
          <img :src="url(asset)" alt="" loading="lazy" @error="broken.add(asset.id)" />
          <span>{{ asset.title || asset.id }}</span>
        </button>
      </div>
      <template v-if="candidate && plan">
        <small>{{ t(`shots.${track}`) }} · {{ candidate.title || candidate.id }}</small>
        <details class="usage">
          <summary>{{ t('frameLock.usage',{n:used.length}) }}
            <span v-if="dimensions[candidate.id]"> · {{ dimensions[candidate.id] }}</span>
          </summary>
          <p>{{ t(candidate.source==='ai' ? 'frameLock.generated' : candidate.source==='upload' ? 'frameLock.upload' : 'frameLock.unknown') }}
            · {{ t('frameLock.rights') }}</p>
          <ProjectImageUse v-if="project" :project="project" :query="{track,id:candidate.id}"/>
          <button v-for="range in used" :key="range.start" @click="emit('seek',range.start)">
            {{ t(range.start===range.end ? 'frameBoard.single':'frameBoard.scope',
              {line:range.start+1,first:range.start+1,last:range.end+1}) }}
          </button>
        </details>
        <p v-if="broken.has(candidate.id)" role="alert">{{ t('shots.missing') }}</p>
        <template v-else>
          <div class="wipe" :class="{portrait:track==='sprite'}">
            <img v-if="original" :src="original" :style="{objectPosition:track==='sprite'?undefined:framePosition(priorAsset?.focus)}" alt="" @error="failedOriginal = original" />
            <img :src="url(candidate)" :style="{ objectPosition:track==='sprite'?undefined:framePosition(candidate.focus), clipPath: 'inset(0 0 0 ' + split + '%)' }"
              :alt="candidate.title || candidate.id" :key="candidate.id" @load="measure(candidate.id,$event)" @error="broken.add(candidate.id)" />
            <i v-if="original" :style="{ left: split + '%' }"><ChevronsLeftRight :size="18" /></i>
            <span v-show="original">{{ t('frameBoard.before') }}</span><span>{{ t('frameBoard.after') }}</span>
            <input v-if="original" type="range" v-model.number="split" :aria-label="t('frameBoard.compare')" />
          </div>
          <p v-if="missingOriginal">{{ t('shots.missing') }} · {{ missingOriginal }}</p>
          <FrameCrop v-if="track!=='sprite'" :key="url(candidate)" :src="url(candidate)" :name="candidate.title||candidate.id" :focus="candidate.focus"/>
          <p v-else>{{ t('shotSeries.sprite') }}</p>
          <details class="series" v-if="runs.length && priorId" :key="candidate.id+'-'+priorId">
            <summary>{{ t('shotSeries.title',{n:runs.length}) }}</summary>
            <p>{{ t('shotSeries.hint') }}</p>
            <ProjectImageUse v-if="project" :project="project" :query="{track,id:priorId}"/>
            <div class="film" aria-hidden="true">
              <i v-for="(span,i) in film" :key="i" :class="span.kind" :style="{flexGrow:span.length}"/>
            </div>
            <div class="actions">
              <button type="button" @click="allFrom(current)">{{ t('shotSeries.here') }}</button>
              <button type="button" @click="allFrom(0)">{{ t('shotSeries.all') }}</button>
              <button type="button" @click="selectedLines=[]">{{ t('shotSeries.none') }}</button>
            </div>
            <div class="ranges">
              <div class="range" v-for="run in runs" :key="run.start">
                <label>
                  <LockKeyhole v-if="run.locked" :size="14" :aria-label="t('shotSeries.protected')"/>
                  <input v-else type="checkbox" :checked="marked(run)===run.end-run.start+1"
                    :indeterminate="marked(run)>0 && marked(run)<run.end-run.start+1" @change="toggleRun(run)"/>
                  <span>{{ run.start+1 }}{{ run.end===run.start ? '' : '–'+(run.end+1) }}　{{ rows[run.start].text }}</span>
                </label>
                <button type="button" :aria-label="t('shotSeries.seek',{n:run.start+1})" @click="emit('seek',run.start)">
                  <ScanEye :size="16"/>
                </button>
              </div>
            </div>
            <p v-if="fork && track!=='sprite' && batch.changed.has(rows.length-1)">{{ t('frameBoard.fork') }}</p>
            <ImageTrial v-if="rehearsal && batch.changed.size" :rehearsal="rehearsal" :rows="rows"
              :original="frames" :proposed="batch.shots" :locks="locks" :track="track" :current="current"/>
            <p v-if="batchFull">{{ t('frameBoard.full') }}</p>
            <button class="apply" type="button" :disabled="busy || !batch.changed.size || batchFull" @click="adopt(batch.shots)">
              {{ t('shotSeries.apply',{n:batch.changed.size}) }}
            </button>
          </details>
          <ImageTrial v-if="rehearsal && frames[current]?.[track]!==candidate.id" :rehearsal="rehearsal" :rows="rows"
            :original="frames" :proposed="plan.shots" :locks="locks" :track="track" :current="current"/>
          <button v-if="blocked>=0" @click="emit('seek',blocked)">{{ t('frameLock.blocked',{n:blocked+1}) }}</button>
          <p v-else-if="hidden">{{ t('frameBoard.hidden') }}</p>
          <p v-else-if="overBudget">{{ t('frameBoard.full') }}</p>
          <template v-else>
            <p>{{ current === plan.end ? t('frameBoard.single', { line: current + 1 })
                : t('frameBoard.scope', { first: current + 1, last: plan.end + 1 }) }}
              {{ plan.restores && plan.end===current ? t('frameBoard.restore') : '' }}
              {{ fork && track!=='sprite' && plan.end === rows.length - 1 ? t('frameBoard.fork') : '' }}</p>
            <button class="apply" :disabled="busy || frames[current]?.[track] === candidate.id" @click="apply">
              {{ t('frameBoard.apply') }}
            </button>
          </template>
        </template>
      </template>
    </template>
    <div v-show="opened"><slot /></div>
  </section>
</template>

<script setup lang="ts">
import FrameCrop from './FrameCrop.vue';
import ImageTrial, {type ImageRehearsal} from './ImageTrial.vue';
import ProjectImageUse from './ProjectImageUse.vue';
import { computed, ref, shallowRef, toRaw, watch } from 'vue';
import { ChevronsLeftRight, Images, Undo2, LockKeyhole, ScanEye } from '@lucide/vue';
import { useI18n } from 'vue-i18n';
import { shotTracks, type ShotKey, affectedLock, excerptFrames, planExcerptImage, pictureRuns, replacePictures, exceedsShotBudget, type ExcerptShot } from '@/services/excerptScene';
import type { PresentationAsset } from '@/services/presentationService';
import { framePosition, presentationAssetUrl } from '@/utils/playerPresentation';

const props = defineProps<{
  project?:string;
  rehearsal?:ImageRehearsal;
  rows: { id: number; text: string }[]; current: number; shots: ExcerptShot[];
  locks:number[]; assets: PresentationAsset[]; base?: string; busy: boolean; fork: boolean;
}>();
const emit = defineEmits<{ seek:[index:number]; change: [shots: ExcerptShot[]] }>();
const { t } = useI18n();
const opened = ref(false);
const selected = ref('');
const split = ref(40);
const broken = ref(new Set<string>());
const failedOriginal = ref('');
const url = (asset: PresentationAsset) => presentationAssetUrl(asset, props.base);
const candidate = computed(() => props.assets.find(asset=>asset.id===selected.value) ?? props.assets[0]);
const keys=Object.keys(shotTracks) as ShotKey[];
const types=computed(()=>keys.filter(key=>props.assets.some(asset=>asset.type===shotTracks[key])));
const track=computed(()=>keys.find(key=>shotTracks[key]===candidate.value?.type) ?? types.value[0] ?? 'bg');
const matching=computed(()=>props.assets.filter(asset=>asset.type===shotTracks[track.value]));
function selectType(key:ShotKey) {
  if (track.value!==key) selected.value=props.assets.find(asset=>asset.type===shotTracks[key])?.id ?? '';
}
const plan = computed(() => opened.value && candidate.value
  ? planExcerptImage(props.rows, props.shots, props.current, track.value, candidate.value.id) : undefined);
const blocked = computed(()=>plan.value ? affectedLock(props.rows,props.shots,plan.value.shots,props.locks) : -1);
const dimensions = ref<Record<string,string>>({});
function measure(key:string,event:Event) {
  const img = event.target as HTMLImageElement;
  dimensions.value[key] = img.naturalWidth + ' × ' + img.naturalHeight;
}
const frames = computed(()=>excerptFrames(props.rows,props.shots));
const used = computed(()=>{
  return candidate.value ? pictureRuns(props.rows,frames.value,track.value,candidate.value.id,[]) : [];
});
const overBudget = computed(() => exceedsShotBudget(plan.value?.shots ?? []));
const hidden = computed(() => track.value !== 'illustration' && !!plan.value?.after.illustration);
const priorId = computed(() => track.value==='sprite' ? frames.value[props.current]?.sprite
  : plan.value?.before.illustration ?? plan.value?.before.bg);
const selectedLines = ref<number[]>([]);
const protectedIds = computed(()=>new Set(props.locks));
const runs = computed(()=>{
  const id=priorId.value;
  if (!opened.value || !id || id===candidate.value?.id || hidden.value || frames.value[props.current]?.[track.value]!==id) return [];
  return pictureRuns(props.rows,frames.value,track.value,id,props.locks);
});
const linked = computed(()=>new Set(runs.value.flatMap(run=>props.rows.slice(run.start,run.end+1).map(row=>row.id))));
const batch = computed(()=>replacePictures(props.rows,props.shots,track.value,priorId.value ?? '',
  candidate.value?.id ?? '',new Set(selectedLines.value),props.locks));
const film = computed(()=>{
  const spans:{kind:string;length:number}[]=[];
  props.rows.forEach((row,i)=>{
    const kind=protectedIds.value.has(row.id) ? 'protected' : batch.value.changed.has(i) ? 'painted'
      : linked.value.has(row.id) ? 'linked' : '';
    const last=spans.at(-1);
    if (last?.kind===kind) last.length++;
    else spans.push({kind,length:1});
  });
  return spans;
});
const batchFull = computed(()=>exceedsShotBudget(batch.value.shots));
watch([priorId,selected,()=>props.shots,()=>props.locks.join(',')],()=>{selectedLines.value=[];});
type Run = {start:number; end:number};
function marked(run:Run) {
  let count=0;
  for (let i=run.start;i<=run.end;i++) if (batch.value.changed.has(i)) count++;
  return count;
}
function toggleRun(run:Run) {
  const next=new Set(selectedLines.value);
  const clear=marked(run)===run.end-run.start+1;
  for (let i=run.start;i<=run.end;i++) {
    const id=props.rows[i].id;
    if (clear) next.delete(id);
    else next.add(id);
  }
  selectedLines.value=[...next];
}
function allFrom(start:number) {
  selectedLines.value=props.rows.slice(start).filter(row=>linked.value.has(row.id) &&
    !protectedIds.value.has(row.id)).map(row=>row.id);
}
const priorAsset = computed(() => props.assets.find(a => a.id === priorId.value));
const original = computed(() => presentationAssetUrl(priorAsset.value, props.base));
const missingOriginal = computed(() => (!original.value || failedOriginal.value === original.value) && priorId.value);
watch(original, value => { split.value = value ? 40 : 0; }, { immediate: true });
watch(() => props.assets, () => { dimensions.value={}; broken.value.clear(); failedOriginal.value = ''; });

const last = shallowRef<{ previous: ExcerptShot[]; applied: ExcerptShot[] }>();
const canUndo = computed(() => last.value && toRaw(props.shots) === last.value.applied
  && affectedLock(props.rows,props.shots,last.value.previous,props.locks)<0);
function apply() {
  if (!plan.value || props.busy || overBudget.value || hidden.value || blocked.value >= 0) return;
  adopt(plan.value.shots);
}
function adopt(shots:ExcerptShot[]) {
  if (props.busy || exceedsShotBudget(shots) || affectedLock(props.rows,props.shots,shots,props.locks)>=0) return;
  last.value = { previous:props.shots, applied:shots };
  emit('change',shots);
}
function undo() {
  if (!canUndo.value || !last.value || props.busy) return;
  emit('change', last.value.previous);
  last.value = undefined;
}
defineExpose({ select(id: string) { selected.value = id; opened.value = true; } });
</script>

<style scoped>
.series {padding:10px 0;margin-block:12px;border-block:1px dashed var(--spark-revision-rule)}
.series summary {cursor:pointer;color:var(--spark-revision-mark)}
.film {display:flex;overflow:hidden;height:12px;margin-block:10px}
.film i {flex:1;background:var(--spark-revision-wash)}
.film i.linked {background:var(--spark-revision-rule)}
.film i.painted {background:var(--spark-revision-mark)}
.film i.protected {background:repeating-linear-gradient(125deg,var(--spark-text-muted) 0 1px,transparent 1px 4px)}
.series .actions {font-size:14px}
.ranges {max-height:28dvh;overflow:auto;margin-block:10px}
.range,.range label {display:flex;align-items:center;gap:8px}
.range label {flex:1;min-width:0;cursor:pointer;padding:8px 0}
.range span {white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.range input {accent-color:var(--spark-revision-mark)}
.range button {border:0;background:none;color:var(--spark-revision-mark)}
.board { margin:14px 0; min-width:0; }
.usage { margin:8px 0; font-size:.92em; }
.usage summary { cursor:pointer; color:var(--spark-revision-mark); }
.usage button { padding:5px; margin:3px; }
.actions, .strip { display: flex; gap: 6px; }
.actions { flex-wrap: wrap; }
button { display: inline-flex; align-items: center; gap: 6px; padding: 7px; background: var(--spark-revision-paper);
  color: inherit; font: inherit; border: 1px solid var(--spark-revision-rule); border-radius: 6px; cursor: pointer; }
button:disabled { opacity: .5; cursor: default; }
button:enabled:hover, button:focus-visible, .wipe:focus-within { outline: 2px solid var(--spark-revision-mark); }
.strip { overflow: auto; padding: 8px 2px; }
.strip button { display: block; flex: 0 0 86px; min-width: 0; padding: 3px; }
.strip span { display: block; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.strip img { height: 46px; }
button[aria-pressed=true], .apply { background: var(--action-paper); color: var(--action-ink); border: 1px solid var(--action-edge); }
img { display: block; width: 100%; height: 100%; object-fit: cover; }
.wipe { position: relative; overflow: hidden; border-radius: 6px; background: var(--spark-stage-bg); }
.filter button {padding:5px 10px;background:none;border:none}
.filter button[aria-pressed=true] {background:linear-gradient(100deg,var(--spark-revision-wash),transparent);color:var(--spark-revision-mark)}
.wipe.portrait {aspect-ratio:4/3;background:linear-gradient(120deg,var(--spark-revision-wash),transparent)}
.wipe.portrait img {object-fit:contain;object-position:center bottom}
.wipe { aspect-ratio: 16/9; margin: 6px 0; }
.wipe img, .wipe input { position: absolute; inset: 0; }
.wipe input { width: 100%; height: 100%; opacity: 0; margin: 0; cursor: ew-resize; }
.wipe i { position: absolute; top: 0; bottom: 0; border-left: 2px solid var(--spark-stage-text); }
.wipe i svg { position: absolute; top: 50%; left: -1px; transform: translate(-50%, -50%); border-radius: 50%;
  padding: 4px; background: var(--spark-stage-text); color: var(--spark-stage-bg); }
.wipe span { position: absolute; top: 6px; padding: 3px 7px; background: var(--spark-stage-bg); color: var(--spark-stage-text); font-size: 11px; }
.wipe span + span { right: 0; }
.apply { margin-inline-end: 6px; }
p { margin: 6px 0; }
</style>
