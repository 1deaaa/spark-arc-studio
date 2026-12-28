<template>
  <section v-if="stops.length" class="trail">
    <header>
      <b>{{ t('trialTrail.title') }}</b>
      <button v-if="stops.length>3" type="button" :aria-expanded="expanded" @click="expanded=!expanded">
        {{ t(expanded?'trialTrail.less':'trialTrail.all',{n:stops.length}) }}
      </button>
    </header>
    <div class="track">
      <button type="button" v-for="stop in visible" :key="stop.position" :disabled="disabled" @click="rewind(stop.position)">
        <small>{{ stop.position+1 }} · {{ stop.scene }}</small>
        <span>{{ stop.label }}</span>
      </button>
    </div>
  </section>
  <button type="button" v-if="returnAt!==null && returnAt>index" :disabled="disabled" @click="goBack">
    <CornerUpLeft :size="15" />{{ t('trialTrail.back') }}
  </button>
</template>

<script setup lang="ts">
import {computed, ref, watch} from 'vue';
import {useI18n} from 'vue-i18n';
import {CornerUpLeft} from '@lucide/vue';
import {trialChoice, type GameTrial, type TrialPath} from '@/services/gameTrial';

const props=defineProps<{trial:GameTrial;path:TrialPath;index:number;disabled:boolean;displayScene:(name:string)=>string|undefined}>();
const emit=defineEmits<{seek:[index:number]}>();
const {t}=useI18n();
const expanded=ref(false);
const returnAt=ref<number|null>(null);
const stops=computed(()=>{
  const items:{position:number;scene:string;label:string}[]=[];
  let previous:string|undefined;
  for (let i=0;i<props.index;i++) {
    const line=props.trial.package.lines[props.trial.visits[i].at];
    const choice=trialChoice(props.trial,props.path,i);
    if (choice || previous!==line.scene) {
      items.push({position:i,scene:props.displayScene(line.scene) || t('gameTrial.title'),
        label:choice ? '→ '+choice.label : line.text});
    }
    previous=line.scene;
  }
  return items;
});
const visible=computed(()=>expanded.value ? stops.value : stops.value.slice(-3));
function rewind(at:number) {
  returnAt.value ??=props.index;
  emit('seek',at);
}
function goBack() {
  if (returnAt.value!==null) emit('seek',returnAt.value);
  returnAt.value=null;
}
watch(()=>props.trial,()=>{returnAt.value=null;expanded.value=false;});
watch(()=>props.index,at=>{if (returnAt.value!==null && at>=returnAt.value) returnAt.value=null;});
</script>

<style scoped>
.trail {padding-block:6px 12px}
header {display:flex;flex-wrap:wrap;justify-content:space-between;align-items:center;gap:4px}
button {display:flex;align-items:center;gap:6px;cursor:pointer;background:none;color:var(--spark-revision-mark);
  border:0;font:inherit;padding:6px 8px;text-align:start;max-width:100%;overflow-wrap:anywhere}
button:disabled {cursor:default;opacity:.55}
button:enabled:hover {background:linear-gradient(98deg,var(--spark-revision-wash),transparent)}
.track {max-height:34dvh;overflow:auto;padding:6px 0 0 13px;
  background:linear-gradient(transparent,var(--spark-revision-rule) 14%,var(--spark-revision-rule) 82%,transparent) 6px 0 / 1px 100% no-repeat}
.track button {position:relative;display:grid;grid-template-columns:minmax(0,1fr);width:100%;gap:0;color:inherit}
.track button::before {content:'';position:absolute;top:13px;left:-10px;width:7px;height:7px;transform:rotate(28deg);
  background:var(--spark-revision-mark);opacity:.65;border-radius:70% 35% 65% 32%}
small {color:var(--spark-revision-mark)}
span {display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
</style>
