<template>
  <details class="storyboard" @toggle="opened=($event.currentTarget as HTMLDetailsElement).open">
    <summary>{{ t('shotStrip.title') }}</summary>
    <template v-if="opened && active">
      <small>{{ t('shotStrip.count',{n:groups.length,lines:lines.length}) }}</small>
      <button v-if="issues.length" type="button" class="next" @click="nextIssue">
        {{ t('shotStrip.next',{n:issues.length}) }} <ChevronRight :size="14"/>
      </button>
      <div class="strip">
        <button v-for="group in groups" :key="group.start" type="button"
          :aria-pressed="current>=group.start && current<=group.end" @click="emit('seek',group.start)">
          <span class="picture">
            <img v-if="group.art.background" :src="group.art.background" loading="lazy" alt=""
              :style="{objectPosition:group.art.position}" @error="broken.add(group.art.background)" />
            <img v-if="group.art.sprite" :src="group.art.sprite" loading="lazy" alt="" class="sprite"
              :class="group.art.actorPosition" @error="broken.add(group.art.sprite)" />
            <ImageOff v-if="!group.art.background && !group.art.sprite" :size="19"/>
          </span>
          <small>{{ group.start+1 }}<template v-if="group.end>group.start"> – {{ group.end+1 }}</template>
            <span v-if="group.review"> · {{ t('shots.review') }}</span>
            <span v-if="group.art.missing"> · {{ t('shots.missing') }}</span>
          </small>
          <span class="quote">{{ rows[group.start].text }}</span>
        </button>
      </div>
      <small>{{ t('shotStrip.scope') }}</small>
    </template>
  </details>
</template>

<script setup lang="ts">
import {computed,ref,watch} from 'vue';
import {useI18n} from 'vue-i18n';
import {ChevronRight,ImageOff} from '@lucide/vue';
import {storyboard} from '@/services/excerptArt';
import type {ExcerptShot} from '@/services/excerptScene';
import type {ArcDialogueNode} from '@/services/arcParser';
import type {PresentationPayload} from '@/services/presentationService';

const props=defineProps<{active:boolean;current:number;lines:ArcDialogueNode[];rows:{id:number;text:string}[];
  shots:ExcerptShot[];payload:PresentationPayload}>();
const emit=defineEmits<{seek:[index:number]}>();
const {t}=useI18n();
const opened=ref(false);
const broken=ref(new Set<string>());
watch(()=>props.payload,()=>broken.value.clear());
const groups=computed(()=>storyboard(props.lines,props.rows,props.shots,props.payload,broken.value));
const issues=computed(()=>groups.value.filter(group=>group.art.missing || group.review));
function nextIssue() {
  const next=issues.value.find(group=>group.start>props.current)??issues.value[0];
  if (next) emit('seek',next.start);
}
</script>

<style scoped>
.storyboard { min-width:0; }
summary,button { cursor:pointer; color:var(--spark-revision-mark); }
button { border:0; font:inherit; background:none; }
small { line-height:1.6; }
.next { display:inline-flex; align-items:center; padding:.3em .6em; }
.strip { display:flex; gap:.75em; overflow-x:auto; padding:.6em .15em; scroll-snap-type:x proximity; }
.strip button { flex:0 0 min(10.5rem,72%); display:flex; flex-direction:column; text-align:start;
  min-width:0; gap:.3em; padding:.4em; scroll-snap-align:start; border-bottom:2px solid transparent; }
.strip button[aria-pressed=true] { border-color:currentColor; background:linear-gradient(0deg,var(--spark-revision-wash),transparent); }
.picture { position:relative; overflow:hidden; display:grid; place-items:center; width:100%; aspect-ratio:16/9;
  background:linear-gradient(145deg,var(--spark-revision-wash),transparent); }
img { position:absolute; inset:0; width:100%; height:100%; object-fit:cover; }
.sprite { object-fit:contain; object-position:center bottom; }
.left { object-position:left bottom; }
.right { object-position:right bottom; }
.quote { display:-webkit-box; -webkit-line-clamp:2; -webkit-box-orient:vertical; overflow:hidden; overflow-wrap:anywhere; color:var(--spark-text); }
@media (prefers-reduced-motion:no-preference) {
  .picture { transition:transform .24s ease-out; }
  .strip button:hover .picture { transform:translateY(-2px) rotate(-.4deg); }
}
</style>
