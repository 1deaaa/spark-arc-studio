<template>
  <TrialViewport v-if="still?.format && still.format !== 'read' && line"
    :format="still.format" :scale="still.scale ?? 100" :art="art" :speaker="line.chr === -1 ? t('excerpt.narrator') : line.speaker"
    :text="spoken" :translation="caption?.translation" @broken="broken.add($event)" />
  <section v-else ref="stage" class="stage" :data-route="route" :class="{ split: comparing, illuminated, compact: !still && !expanded && line }">
    <button v-if="line && !still" class="peek" type="button" :aria-expanded="expanded" @click="togglePreview">
      <img v-if="!expanded && art.background" :src="art.background" :style="{objectPosition:art.position}" alt="" @error="broken.add(art.background)" />
      <HarborLight v-else-if="!expanded && lighting" :on="illuminated" />
      <Play v-else-if="!expanded" :size="17" />
      <span v-if="!expanded">{{ line.txt }}</span>
      <b>{{ t(expanded ? 'studioTask.fold' : 'studioTask.watch') }}</b>
      <ChevronDown :size="15"/>
    </button>
    <div v-if="line && !still" class="toolbar">
      <button :aria-label="t('excerpt.replay')" :title="t('excerpt.replay')" @click="go(-1, 0)">
        <RotateCcw :size="16" />
      </button>
      <span v-if="!comparing">{{ route < 0 ? t('excerpt.opening') : letter(route) }}　{{ index + 1 }} / {{ track.length }}</span>
      <small v-if="rehearsal?.plan">{{ rehearsal.plan.label }}</small>
      <button v-if="!comparing && (track.length > 1 || playing)" class="play" :aria-pressed="playing"
        :disabled="!playing && (index + 1 >= track.length || !!waiting)" @click="playing ? pause() : playing=true">
        <Pause v-if="playing" :size="14" /><Play v-else :size="14" />
        {{ t(playing ? 'excerpt.pause' : 'excerpt.autoplay') }}
      </button>
      <button v-if="forks.length" class="compare" :aria-pressed="comparing" @click="comparing = !comparing">
        <Columns2 :size="15" /> {{ t(comparing ? 'excerpt.resumePlay' : 'excerpt.compareEndings') }}
      </button>
    </div>
    <div v-if="art.background || art.sprite" class="art" aria-hidden="true">
      <img v-if="art.background" :key="art.background" :src="art.background" :style="{objectPosition:art.position}" alt="" @error="broken.add(art.background)" />
      <img v-if="art.sprite" class="actor" :class="art.actorPosition" :key="art.sprite" :src="art.sprite" alt="" @error="broken.add(art.sprite)" />
    </div>
    <HarborLight v-else-if="lighting && !comparing" class="wide" :on="illuminated" />
    <svg v-else-if="!lighting" class="horizon" viewBox="0 0 500 142" aria-hidden="true">
      <circle cx="250" cy="61" r="36" fill="var(--light)" />
      <path fill="var(--haze)" d="M0 40Q42 43 80 64T164 71L196 80Q241 89 306 67T411 62L500 21V120H0Z" />
      <path fill="color-mix(in srgb, var(--ink) 71%, var(--route-a))" d="M0 52L63 60 124 87 207 97 291 94 367 73 425 75 500 45V122H0Z" />
      <path fill="var(--spark-stage-bg)" d="M0 68Q68 78 92 91T221 106Q309 111 408 83L500 71V142H0Z" />
      <path d="M218 96h68m-81 4h41m17 0h32m-70 4h48" stroke="var(--light)" opacity=".62" />
      <g v-if="forks.length" fill="none" stroke-width="2">
        <path v-for="(fork, i) in forks" :key="i" class="trail" :class="{ lit: comparing || i === route }"
          :stroke="i ? 'var(--route-b)' : 'var(--route-a)'" :d="i ? 'M250 102 C288 92 334 111 422 52' : 'M250 102 C212 92 166 111 78 52'" />
        <circle cx="250" cy="102" r="3" fill="var(--light)" />
        <circle v-for="(_, i) in forks" :key="'end' + i" :cx="i ? 422 : 78" cy="52"
          :r="comparing || i === route ? 4 : 2.5" :fill="i ? 'var(--route-b)' : 'var(--route-a)'" />
      </g>
    </svg>
    <small v-if="illuminated" role="status">{{ t('ideaStage.lit') }}</small>
    <small v-if="art.missing" role="status">{{ t('shots.missing') }} · {{ art.missing }}</small>
    <template v-if="line">
      <div v-if="comparing && lighting" class="columns lights">
        <div v-for="(at, i) in cues" :key="i">
          <HarborLight :on="at >= 0" />
          <small>{{ t(at >= 0 ? 'ideaStage.lit' : 'ideaStage.unlit') }}</small>
        </div>
      </div>
      <nav v-if="forks.length && !still" :aria-label="t('excerpt.choice')">
        <button v-for="(fork, i) in forks" :key="i" :aria-pressed="route === i && !comparing" @click="go(i, 0)">
          <b>{{ letter(i) }}</b> {{ fork.optn }}
        </button>
      </nav>
      <template v-if="comparing">
        <small>{{ t('excerpt.playFrom') }}</small>
        <div class="columns">
          <div v-for="(fork, i) in forks" :key="i">
            <button v-for="(node, j) in fork.dia" :key="j" @click="go(i, j)">
              <code v-if="j === fork.start && fork.event">{{ t('consequence.when', { event: fork.event }) }}</code>
              <code v-if="j === cues[i]">{{ t('ideaStage.lit') }}</code>{{ node.txt }}
            </button>
            <ItemExchange v-if="fork.changes.length" :changes="fork.changes" />
          </div>
        </div>
      </template>
      <template v-else>
        <div class="dialogue" aria-live="polite" aria-atomic="true">
          <small v-if="held">{{ t('listen.wait') }}</small>
          <small v-else-if="take && playing">{{ t('listen.voiced') }}</small>
          <small v-else-if="audioFailed" role="alert">{{ t('listen.playError') }}</small>
          <div v-else-if="playing" :key="index" class="pace" aria-hidden="true" :style="{ animationDuration: delay + 'ms' }"></div>
          <strong>{{ line.chr === -1 ? t('excerpt.narrator') : line.speaker }}</strong>
          <p :key="route + ':' + index">{{ spoken }}</p>
          <div v-if="caption?.translation" class="subtitle" :key="'caption:'+route+':'+index">{{ caption.translation }}</div>
          <ItemExchange v-if="settled && forks[route]" :changes="forks[route].changes" />
        </div>
        <div v-if="!still" class="controls">
          <button v-if="route >= 0" @click="go(-1, trunk.length - 1)"><GitFork :size="16" />{{ t('excerpt.toChoice') }}</button>
          <button v-if="index" :aria-label="t('excerpt.previousLine')" @click="go(route, index - 1)"><ChevronLeft :size="18" /></button>
          <button v-if="waiting" class="next" :disabled="!!rehearsal?.plan && !held" @click="continueEvent">
            {{ t('consequence.simulate', { event: waiting }) }}<ChevronRight :size="17" />
          </button>
          <button v-else-if="index + 1 < track.length" class="next" @click="go(route, index + 1)">
            {{ t('excerpt.next') }}<ChevronRight :size="17" />
          </button>
          <button v-else-if="forks[route]?.changes.length && !settled" class="next" @click="settled = true">
            {{ t('consequence.settle') }}
          </button>
          <button v-else-if="route < 0 && !forks.length && index" @click="go(-1, 0)">{{ t('excerpt.replay') }}</button>
        </div>
      </template>
    </template>
    <p v-else role="status">{{ t('excerpt.error') }}</p>
  </section>
</template>

<script setup lang="ts">
import { playLocalTake, type VoiceRoute } from '@/services/clipTimes';
import { computed, ref, shallowRef, watch, onMounted, onBeforeUnmount } from 'vue';
import { useI18n } from 'vue-i18n';
import { excerptForks } from '@/services/excerptScene';
import { readingDuration, type Captions } from '@/services/recordingSheet';
import TrialViewport from './TrialViewport.vue';
import HarborLight from './HarborLight.vue';
import ItemExchange from './ItemExchange.vue';
import { ChevronDown, ChevronLeft, ChevronRight, Columns2, GitFork, RotateCcw, Play, Pause } from '@lucide/vue';
import {artResolver,mainFrames} from '@/services/excerptArt';
import type { PresentationPayload } from '@/services/presentationService';
import type { ArcScene } from '@/services/arcParser';

// 仅展开选段编译器生成的一次后续跳转。每次换路线都从同一份开场物品重新预演。
const props = defineProps<{ scenes?: ArcScene[]; payload?: PresentationPayload; captions?:Captions; still?:{route:number;index:number;format?:'read'|'wide'|'portrait';scale?:number;replacement?:{quote:string;text:string}} }>();
const emit = defineEmits<{ rehearsed:[]; focusLine: [index: number]; focusDialogue:[index:number,branch:number|null] }>();
const { t } = useI18n();
const trunk = computed(() => props.scenes?.[0]?.dia ?? []);
const forks = computed(() => excerptForks(props.scenes ?? []));
const comparing = ref(false);
const route = ref(-1);
const index = ref(0);
const settled = ref(false);
const waiting = computed(() => {
  const fork = forks.value[route.value];
  return fork && index.value + 1 === fork.start ? fork.event : undefined;
});
const track = computed(() => forks.value[route.value]?.dia ?? trunk.value);
const line = computed(() => track.value[index.value]);
// 试读建议仅替换这一句的显示文字，绝不交给 ARC 解析器或写入演出稿。
const spoken = computed(() => {
  const quote = line.value?.txt ?? '';
  const replacement = props.still?.replacement;
  return replacement && replacement.quote === quote ? replacement.text : quote;
});
const cues = computed(() => forks.value.map(fork => fork.dia.findIndex(node => node.act?.light === 'main')));
const lighting = computed(() => cues.value.some(at => at >= 0));
const illuminated = computed(() => {
  const at = cues.value[route.value] ?? -1;
  return !comparing.value && at >= 0 && index.value >= at;
});
const frames=computed(()=>mainFrames(trunk.value));
const renderArt=computed(()=>artResolver(props.payload));
const broken = ref(new Set<string>());
watch(() => props.payload, () => broken.value.clear());
const mainIndex = computed(() => route.value < 0 ? index.value : trunk.value.length - 1);
watch([route,index],([branch,line])=>emit('focusDialogue',line,branch<0?null:branch));
watch(mainIndex, at => { if (at >= 0) emit('focusLine', at); }, { immediate: true });
const art=computed(()=>renderArt.value(frames.value[mainIndex.value]??{},line.value,broken.value));
const letter = (i: number) => String.fromCharCode(65 + i);

const stage = ref<HTMLElement>();
const playing = ref(false);
const expanded = ref(false);
function togglePreview() {
  expanded.value = !expanded.value;
  if (!expanded.value) pause();
}
// 仅为本地默读预演估算停留时间，不改写演出文件或配音时长。
const caption = computed(()=>route.value<0 ? props.captions?.main[index.value] : props.captions?.branches[route.value]?.[index.value]);
const delay = computed(()=>caption.value?.duration_ms ?? readingDuration(line.value?.txt ?? ''));
const rehearsal=shallowRef<{start:number;end:number;takes?:(File|undefined)[];plan?:VoiceRoute}>();
const held=ref(false);
function continueEvent() {
  if (!held.value) return go(route.value, index.value+1);
  held.value=false;
  index.value++;
}
const audioFailed=ref(false);
const take=computed(()=>{
  const run=rehearsal.value;
  return run?.takes?.[index.value-run.start];
});
function pause() {
  held.value=false;
  playing.value=false;
  if (rehearsal.value) {
    rehearsal.value=undefined;
    emit('rehearsed');
  }
}
onMounted(() => {
  document.addEventListener('visibilitychange', pause);
  stage.value?.closest('dialog')?.addEventListener('close', pause);
});
onBeforeUnmount(() => {
  document.removeEventListener('visibilitychange', pause);
  stage.value?.closest('dialog')?.removeEventListener('close', pause);
});
watch(comparing, active => { if (active) pause(); });
watch(() => props.scenes, pause);
watch([playing, index, delay, rehearsal], ([active], _, cleanup) => {
  if (!active || held.value) return;
  audioFailed.value=false;
  if (!line.value || (!rehearsal.value && (waiting.value || index.value + 1 >= track.value.length))) return pause();
  const advance = () => {
    const plan=rehearsal.value?.plan;
    if (plan && route.value < 0 && index.value+1 === trunk.value.length) {
      route.value=plan.branch;
      index.value=0;
      rehearsal.value={start:0,end:plan.fork.length-1,takes:plan.fork,plan};
      return;
    }
    if (plan && waiting.value) {
      held.value=true;
      return;
    }
    if (waiting.value || index.value >= (rehearsal.value?.end ?? track.value.length-1)) pause();
    else index.value++;
  };
  if (take.value) {
    cleanup(playLocalTake(take.value, advance, () => {
      pause();
      audioFailed.value=true;
    }));
    return;
  }
  const timer = window.setTimeout(advance, delay.value);
  cleanup(() => window.clearTimeout(timer));
});

function go(branch: number, at: number) {
  pause();
  audioFailed.value=false;
  settled.value = false;
  comparing.value = false;
  route.value = branch;
  index.value = at;
}

defineExpose({
  rehearseRoute(plan:VoiceRoute) {
    const fork=forks.value[plan.branch];
    if (!fork || fork.optn !== plan.label || !plan.main.length || !plan.fork.length ||
        plan.main.length !== trunk.value.length || plan.fork.length !== fork.dia.length) {
      pause();
      emit('rehearsed');
      return;
    }
    expanded.value=true;
    rehearsal.value=undefined;
    go(-1,0);
    rehearsal.value={start:0,end:plan.main.length-1,takes:plan.main,plan};
    playing.value=true;
    stage.value?.scrollIntoView?.({block:'nearest'});
  },
  rehearse(start:number,end:number,branch:number|null,takes?:(File|undefined)[]) {
    const lines=branch===null?trunk.value:forks.value[branch]?.dia;
    if (!lines?.[start] || !lines[end] || end<start) return;
    expanded.value=true;
    // 从同一句切换版本时，旧预演的停止事件不能清掉新节奏。
    rehearsal.value=undefined;
    go(branch??-1,start);
    rehearsal.value={start,end,takes};
    playing.value=true;
    stage.value?.scrollIntoView?.({block:'nearest'});
  },
  stopPace() { if (rehearsal.value) pause(); },
  followReply(line: number, branch: number | null) {
    if (branch == null ? !trunk.value[line] : !forks.value[branch]?.dia[line]) return;
    expanded.value = true;
    go(branch ?? -1, line);
    stage.value?.scrollIntoView?.({ block:'nearest' });
  },
  showLine(at: number) {
    if (!trunk.value[at]) return;
    expanded.value = true;
    go(-1, at);
    if (stage.value?.querySelector<HTMLElement>('.peek')?.offsetHeight) {
      stage.value.scrollIntoView?.({ block:'nearest' });
    }
  },
});

watch(() => props.scenes, scenes => {
  settled.value = false;
  // 编辑中的空字段会暂时无法编译，等内容恢复后再校准位置。
  if (!scenes) return;
  if (!forks.value.length) comparing.value = false;
  if (route.value >= forks.value.length) go(-1, trunk.value.length - 1);
  index.value = Math.max(0, Math.min(index.value, track.value.length - 1));
});
watch(()=>props.still,at=>{ if (at) go(at.route,at.index); },{immediate:true});
</script>

<style scoped>
.stage {
  --ink: var(--spark-stage-bg);
  --route-a: color-mix(in srgb, var(--spark-stage-blue) 70%, var(--spark-stage-text));
  --route-b: var(--spark-stage-lilac);
  --light: var(--spark-stage-text);
  --tone: var(--route-a);
  --haze: color-mix(in srgb, var(--ink) 58%, var(--spark-stage-blue));
  font-family: var(--spark-font);
  --gutter: clamp(16px, 3vw, 32px);
  background: radial-gradient(ellipse 65% 135px at 50% 65px, var(--haze), transparent 100%), var(--ink);
  color: var(--light); padding: 16px 0 22px; display: flex; flex-direction: column;
  min-width: 0; min-height: 360px; max-height: 72dvh; overflow: auto; box-sizing: border-box;
  overflow-wrap: anywhere; text-align: center;
}
.stage.illuminated {
  --haze: color-mix(in srgb, var(--spark-stage-blue) 48%, var(--spark-stage-lilac));
  --tone: var(--spark-stage-text);
}
.illuminated .horizon > circle { filter: drop-shadow(0 0 10px var(--spark-stage-text)); animation: light-up .5s ease-out; }
@keyframes light-up { from { opacity: .45; } }
.stage > :not(svg) { margin-inline: var(--gutter); }
.stage[data-route="1"] { --tone: var(--route-b); }
button {
  color: inherit; font: inherit; background: transparent; border: 1px solid transparent;
  display: inline-flex; align-items: center; justify-content: center; gap: 7px; cursor: pointer;
  padding: 7px 10px; border-radius: 7px; min-height: 36px; overflow-wrap: anywhere;
}
button:hover { background: color-mix(in srgb, var(--light) 9%, transparent); }
button:focus-visible { outline: 2px solid var(--light); outline-offset: 2px; }
.toolbar, .controls { display: flex; align-items: center; gap: 8px; font-size: 13px; flex-wrap: wrap; }
.compare { margin-inline-start: auto; border-color: color-mix(in srgb, var(--light) 25%, transparent); }
.horizon { width: 100%; align-self: center; flex: none; margin: -5px 0 -12px; pointer-events: none; }
.art { position: relative; flex: none; height: clamp(140px, 26dvh, 270px); overflow: hidden; margin-block: 10px; border-radius: 8px; }
.art img { width: 100%; height: 100%; object-fit: cover; animation: reveal .26s ease-out; }
.art .actor { position: absolute; inset: 0; object-fit: contain; object-position: 50% bottom; }
.art .actor.left { object-position:left bottom; }
.art .actor.right { object-position:right bottom; }
.trail { opacity: .32; stroke-dasharray: 3 6; }
.lit { opacity: 1; stroke-dasharray: 200; animation: trace .45s ease-out; }
nav, .columns { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px; }
nav button { justify-content: flex-start; text-align: left; border-color: color-mix(in srgb, var(--light) 25%, transparent); font-size: 14px; --accent: var(--route-a); }
nav button + button { --accent: var(--route-b); }
nav b { color: var(--accent); }
nav button[aria-pressed=true], .split nav button { border-color: var(--accent); }
small { margin: 15px 0 6px; color: var(--route-a); }
.wide { flex: none; max-height: 28dvh; margin-block: 10px; }
.columns.lights { flex: none; margin-block: 12px; text-align: center; }
.lights small { display: block; margin: 6px 0; }
.columns code { display: block; font: 12px var(--spark-mono); color: var(--route-b); }
.columns { overflow: auto; text-align: left; }
.columns button { display: block; width: 100%; font: 16px/1.8 var(--spark-font); text-align: left; }
.play { color: var(--tone); }
.play:disabled { opacity: .45; cursor: default; }
.pace { position: absolute; inset: 10px 0 auto; height: 2px; background: var(--tone); transform-origin: left;
  animation: elapsed linear both; }
@keyframes elapsed { from { transform: scaleX(0); } }
.subtitle { white-space:pre-wrap; overflow-wrap:anywhere; font-size:1.05em; line-height:1.65;
  padding-block:8px; border-top:1px dashed currentColor; opacity:.92; }
.dialogue { position: relative; margin: auto 0; padding: 24px 0 12px; }
strong { color: var(--tone); font-size: 14px; }
p { font: 21px/1.8 var(--spark-font); margin: 8px 0; white-space: pre-wrap; animation: reveal .22s ease-out; }
.controls { justify-content: center; }
.next { color: var(--light); border-color: color-mix(in srgb, var(--tone) 55%, transparent);
  background: linear-gradient(115deg, transparent, color-mix(in srgb, var(--tone) 14%, transparent)); }
.next:hover { border-color: var(--light); }
@keyframes trace { from { stroke-dashoffset: 200; } }
@keyframes reveal { from { opacity: .35; transform: translateY(4px); } }
@media (prefers-reduced-motion: reduce) { .pace { display: none; } .lit, p, .art img, .illuminated .horizon > circle { animation: none; } }
.peek { display:none; }
@media (max-width: 680px) {
  .stage.compact { min-height:0; padding-block:3px; }
  .compact > :not(.peek) { display:none; }
  .peek { display:flex; flex:none; gap:10px; padding:6px 0; align-items:center; }
  .peek[aria-expanded=true] { justify-content:flex-end; min-height:30px; }
  .peek[aria-expanded=true] svg:last-child { transform:rotate(180deg); }
  .peek span { font-size:15px; flex:1; text-align:start; text-overflow:ellipsis; white-space:nowrap; min-width:0; overflow:hidden; }
  .peek .harbor, .peek img { width:70px; height:43px; object-fit:cover; border-radius:4px; }
  .peek b { font-size:13px; color:var(--tone); }
  .peek svg { flex-shrink:0; }
  .stage {
    min-height: 290px; max-height: 62dvh; padding-block: 10px;
    background-image: radial-gradient(ellipse 65% 83px at 50% 52px, var(--haze), transparent 100%);
  }
  .dialogue { padding: 12px 0; }
  .horizon { margin-bottom: -4px; }
  p { font-size: 18px; }
  nav, .columns { gap: 6px; }
}
</style>
