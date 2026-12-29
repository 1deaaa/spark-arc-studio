<template>
  <details v-if="samples" class="paths">
    <summary>{{ t(samples.length ? 'gameHost.sampleTitle' : 'gameHost.noSample') }}</summary>
    <small>{{ t('gameHost.sampleScope') }}</small>
    <div v-for="point in samples" :key="point.route">
      <b>{{ t('gameExport.routeNumber',{n:point.route+1}) }}</b>
      <span>{{ point.path || t('gameHost.beforeChoice') }}</span>
      <small v-if="point.signals">{{ t('gameHost.received',{signals:point.signals}) }}</small>
      <button v-if="canJump" type="button" @click="jump(point)">
        <Play :size="14" /> {{ t('gameHost.tryStep',{n:point.step+1}) }}
      </button>
    </div>
  </details>
</template>

<script setup lang="ts">
import { computed } from 'vue';
import { useI18n } from 'vue-i18n';
import { Play } from '@lucide/vue';
import type { GameReport, HostSample, ReplayPoint } from '@/services/gameReport';
import type { ReviewLabels, ReviewRoute } from '@/services/gameTrial';

const props=defineProps<{
  line:number; host:GameReport['host']; routes:readonly unknown[]; canJump?:boolean; labels?:ReviewLabels;
}>();
const emit=defineEmits<{jump:[ReplayPoint & HostSample]}>();
const { t }=useI18n();

// 样例来自同版交接单。两份报告若给出互相矛盾的位置，不推测该跳到哪条路线。
const samples=computed(()=>{
  const records=Object.values(props.host ?? {}).flat().filter(row=>row.line===props.line && row.samples);
  const first=records[0]?.samples;
  if (!first || records.some(({samples})=>samples?.length!==first.length ||
      samples.some((p,i)=>p.route!==first[i].route || p.step!==first[i].step ||
        p.choices!==first[i].choices || p.events!==first[i].events))) return;
  return first.map(({route,step,choices,events})=>{
    const local=props.routes[route] as ReviewRoute;
    return {route,step,choices,events,
      path:local.choices.slice(0,choices).join(' › '),
      signals:local.events?.slice(0,events).map(name=>props.labels?.events?.[name] ?? name).join(' › ')};
  });
});
function jump({route,step,choices,events}:HostSample){
  emit('jump',{route,step,choices,events,line:props.line,kind:'line'});
}
</script>

<style scoped>
.paths { margin:.25rem 0 .6rem; overflow-wrap:anywhere; }
summary,button { color:var(--spark-revision-mark); cursor:pointer; padding:.4rem 0; }
small { display:block; color:var(--spark-text-muted); }
.paths div { padding:.4em .65em; border-inline-start:1px solid var(--spark-revision-rule); }
b { margin-inline-end:.6em; }
button { display:flex; gap:.35em; align-items:center; }
</style>
