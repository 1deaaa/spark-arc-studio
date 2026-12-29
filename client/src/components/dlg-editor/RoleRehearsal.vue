<template>
  <section class="rehearsal">
    <header><Drama :size="18"/>{{ t('rolePlay.open') }}</header>
    <p v-if="names.length<2">{{ t('rolePlay.need') }}</p>
    <template v-else>
      <p>{{ t('rolePlay.tip') }}</p>
      <div class="pair">
        <fieldset v-for="(seat,i) in seats" :key="i">
          <legend>{{ t(i?'rolePlay.answer':'rolePlay.first') }}</legend>
          <select :aria-label="t('rolePlay.role')" :value="seat.card.name" @change="choose(i,$event)">
            <option v-for="name in names" :key="name" :disabled="name===seats[1-i].card.name">{{ name }}</option>
          </select>
          <select :aria-label="t('rolePlay.belief')" v-model="seat.card">
            <option v-for="card in cards.filter(item=>item.name===seat.card.name)" :key="card.fact" :value="card">{{ card.fact }}</option>
          </select>
          <p>{{ seat.card.fact }}</p>
          <button type="button" @click="emit('seek',seat.card.step)">{{ t('rolePlay.source',{n:seat.card.step+1}) }}</button>
          <select :aria-label="t('rolePlay.goal')" v-model="seat.tactic">
            <option v-for="key in tactics" :key="key" :value="key">{{ t('rolePlay.'+key) }}</option>
          </select>
        </fieldset>
      </div>
      <button type="button" @click="seats.reverse()"><ArrowLeftRight :size="14"/>{{ t('rolePlay.swap') }}</button>
      <div aria-live="polite">
        <label v-for="(turn,i) in turns" :key="i">
          <input type="checkbox" v-model="picked" :value="i" />
          <span><b>{{ turn.speaker }}</b>　{{ turn.text }}</span>
        </label>
      </div>
      <button type="button" :disabled="!brief" @click="copy"><Copy :size="14"/>{{ t(copied?'components.mcpConnectCard.copied':'rolePlay.copy') }}</button>
      <textarea v-if="manual" readonly :value="brief" @focus="selectText" :aria-label="t('rolePlay.copy')" rows="4"/>
    </template>
  </section>
</template>

<script setup lang="ts">
import {computed,ref,watch} from 'vue';
import {useI18n} from 'vue-i18n';
import {Drama,Copy,ArrowLeftRight} from '@lucide/vue';
import {negotiate,tactics,type Role,type RoleCard} from '@/services/roleRehearsal';
import {useBriefCopy} from '@/composables/useBriefCopy';

const props=defineProps<{cards:RoleCard[]}>();
const emit=defineEmits<{seek:[step:number]}>();
const {t}=useI18n();
const names=computed(()=>[...new Set(props.cards.map(item=>item.name))]);
const seats=ref<Role[]>([]);
const picked=ref<number[]>([]);
watch(()=>props.cards,()=>{
  seats.value=names.value.slice(0,2).map((name,i)=>({
    card:props.cards.find(item=>item.name===name)!,tactic:i?'wait':'offer',
  }));
},{immediate:true});
function choose(i:number,event:Event) {
  const name=(event.target as HTMLSelectElement).value;
  const card=props.cards.find(item=>item.name===name);
  if (card && name!==seats.value[1-i].card.name) seats.value[i].card=card;
}
const turns=computed(()=>seats.value.length<2?[]:negotiate(seats.value[0],seats.value[1]).map(turn=>({
  speaker:turn.speaker,text:t('rolePlay.'+turn.move,{fact:turn.fact??''}),
})));
watch(turns,()=>{ picked.value=[]; });
const brief=computed(()=>turns.value.filter((_,i)=>picked.value.includes(i))
  .map(turn=>'['+turn.speaker+']\n'+turn.text).join('\n'));
const {copy,copied,manual,selectText}=useBriefCopy(brief);
</script>

<style scoped>
.rehearsal { padding:.8em; background:linear-gradient(135deg,var(--spark-revision-wash),transparent); line-height:1.7; overflow-wrap:anywhere; }
header,button,b { color:var(--spark-revision-mark); }
header,button { display:flex; align-items:center; gap:.45em; }
button { padding:.35em 0; cursor:pointer; background:none; font:inherit; border:0; }
button:disabled { opacity:.5; cursor:default; }
.pair { display:grid; grid-template-columns:repeat(auto-fit,minmax(min(100%,13em),1fr)); gap:.7em; }
fieldset { min-width:0; border:1px dashed var(--spark-revision-rule); }
select,textarea { display:block; width:100%; font:inherit; color:inherit; background:var(--spark-revision-wash); padding:.3em; border:1px solid var(--spark-revision-rule); }
option { background:Canvas; color:CanvasText; }
label { display:flex; gap:.6em; align-items:baseline; padding:.55em 0; border-bottom:1px dashed var(--spark-revision-rule); cursor:pointer; }
p { margin:.4em 0; }
</style>
