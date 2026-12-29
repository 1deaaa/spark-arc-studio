<template>
  <section v-if="scope">
    <h4>{{ t('three.decision',{n:replies.length}) }}</h4>
    <label v-if="routes.length > 1"><input type="checkbox" v-model="shared"/> {{ t(sequence?'routeReview.shared':'three.shared') }}</label>
    <ol>
      <li v-for="route in scope.active" :key="route.id">{{ route.choices.join(' → ') || t('excerpt.opening') }}</li>
    </ol>
    <template v-if="sequence">
      <small>{{ t('routeReview.private') }}</small>
      <label v-if="points.length">{{ t('routeReview.focus') }}
        <select v-model="anchor">
          <option value="">{{ t('routeReview.noFocus') }}</option>
          <option v-for="item in points" :value="item.id" :key="item.id">{{ item.label }} · {{ item.text }}</option>
        </select>
      </label>
      <blockquote v-if="picked">
        <small>{{ picked.label }}</small>
        {{ picked.text }}
      </blockquote>
      <label><input type="checkbox" v-model="includeWords"/> {{ t('routeReview.words') }}</label>
      <details v-if="includeWords">
        <summary>{{ t('routeReview.check') }}</summary>
        <article v-for="(note,i) in scope.decision.evidence" :key="i">
          <b>{{ note.question }}</b>
          <p>{{ note.expectation }}</p>
          <p>{{ note.reaction }}</p>
        </article>
      </details>
    </template>
    <small v-else>{{ t('three.private') }}</small>
    <GameHandoff v-model:intent="intent" :arc="arc" :routes="scope.active" :branches="branches" :compile-candidate="compileCandidate"
      :decision="handoff" @update:branches="emit('update:branches',$event)" />
  </section>
</template>
<script setup lang="ts">
import { computed, ref, watch } from 'vue';
import { useI18n } from 'vue-i18n';
import { decisionFor, type ReadingPositions,type LetterRoute } from '@/services/readingDecision';
import {readingPath,type ReaderCopy,type ReaderReply} from '@/services/readingLetter';
import type { BranchCompiler } from '@/services/gameProposal';
import type { StageBranch } from '@/services/excerptScene';
import GameHandoff from './GameHandoff.vue';
const props = defineProps<{ routes: readonly LetterRoute[]; copy:ReaderCopy; positions?:ReadingPositions; arc:string; version:string; replies:ReaderReply[]; compileCandidate?:BranchCompiler; branches?:StageBranch[] }>();
const emit = defineEmits<{ 'update:branches':[items:StageBranch[]] }>();
const { t } = useI18n();
const shared = ref(false);
const sequence=computed(()=>!!props.copy.branches[0]?.turns);
const anchor=ref('');
const points=computed(()=>{
  const seen=new Set<string>();
  return props.replies.flatMap(note=>{
    if (note.branch===null || !note.margins?.length) return [];
    const route=props.routes[note.branch];
    const positions=props.positions?.get(route?.id);
    if (!positions) return [];
    const path=readingPath(props.copy,note.branch);
    return note.margins.flatMap(({at})=>{
      const point=positions[at];
      if (!point || !path[at]) return [];
      const id=JSON.stringify([point.route,point.step]);
      if (seen.has(id)) return [];
      seen.add(id);
      return [{id,point,label:route.choices.join(' → '),text:path[at]}];
    });
  });
});
const picked=computed(()=>points.value.find(item=>item.id===anchor.value));
const intent = ref('');
const includeWords=ref(false);
// 换一组回信后重新征求是否附上原话，不沿用上次的选择。
watch(()=>JSON.stringify(props.replies.map(r=>[r.version,r.id])),()=>{includeWords.value=false;anchor.value='';},{flush:'sync'});
const scope = computed(() => decisionFor(props.routes,props.replies,props.version,shared.value));
const handoff=computed(()=>{
  const decision=scope.value?.decision;
  if (!sequence.value || !decision) return decision;
  return {...decision,evidence:includeWords.value ? decision.evidence : [],focus:picked.value?.point};
});
</script>
<style scoped>
section { min-width:0; padding:14px; background:linear-gradient(115deg,var(--spark-revision-wash),transparent); border-left:2px solid var(--spark-revision-mark); }
label,summary {display:block;cursor:pointer;margin-block:6px}
select {display:block;width:100%;min-width:0;text-overflow:ellipsis;color:inherit;font:inherit;background:var(--spark-revision-paper);border:1px solid var(--spark-revision-rule);padding:6px}
blockquote {margin:6px 0;border-inline-start:2px solid var(--spark-revision-mark);padding-inline-start:10px}
blockquote small {display:block}
article {border-inline-start:2px solid var(--spark-revision-rule);padding-inline-start:10px;white-space:pre-wrap}
ol { margin:6px 0; padding-left:24px; }
small { color:var(--spark-text-muted); }
</style>
