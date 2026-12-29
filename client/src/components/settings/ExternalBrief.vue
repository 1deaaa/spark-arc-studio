<template>
  <section class="brief">
    <p>{{ t('handoffDesk.boundary') }}</p>
    <div class="topics" :aria-label="t('handoffDesk.chore')">
      <button v-for="topic in topics" :key="topic" :aria-pressed="task===topic" @click="task=topic">
        <component :is="icons[topic]" :size="17" />{{ t('handoffDesk.'+topic) }}
      </button>
    </div>
    <p v-if="!offline && !project">{{ t('handoffDesk.project') }}</p>
    <template v-else>
      <div class="paper">
        <small>{{ offline ? t('handoffDesk.file') : project }}</small>
        <p>{{ t('handoffDesk.'+task+'Lead') }}</p>
        <label v-if="task==='art'" class="art-kind">
          {{ t('handoffDesk.artType') }}
          <select v-model="artKind">
            <option v-for="kind in artKinds" :key="kind" :value="kind">{{ t('handoffDesk.kinds.'+kind) }}</option>
          </select>
        </label>
        <label>
          <textarea v-model="requests[task]" rows="2" maxlength="1800" :placeholder="t('handoffDesk.ask')" :aria-label="t('handoffDesk.ask')" />
        </label>
        <ReadingCard v-if="task==='edit' || task==='novel'" :key="project+'-'+task" v-model="requests[task]" :limit="1800"/>
      </div>
      <div class="actions">
        <UiButton type="primary" :disabled="!requests[task].trim()" @click="copy">
          <Copy :size="15"/> {{ t(copied ? 'components.mcpConnectCard.copied' : 'handoffDesk.copy') }}
        </UiButton>
        <button :aria-expanded="expanded" @click="expanded=!expanded">{{ t('handoffDesk.preview') }}</button>
      </div>
      <textarea v-if="expanded" readonly rows="6" :value="brief" :aria-label="t('handoffDesk.preview')" @focus="selectText" />
      <small v-if="manual" role="alert">{{ t('handoffDesk.manual') }}</small>
      <p v-if="!offline && project && task!=='art'" class="access">
        <span v-if="task==='edit'">{{ t('reviewActivity.access') }} · {{ grant }}</span>
        <button @click="review?.openAccess()">{{ t('handoffDesk.review') }} ↗</button>
      </p>
    </template>
    <ChangeReview v-if="project" dialog-only :key="project" ref="review" :project="project" />
  </section>
</template>

<script setup lang="ts">
import { computed,ref,reactive,watch } from 'vue';
import { useI18n } from 'vue-i18n';
import { BookOpen,Copy,Gamepad2,GitFork,Palette,PenLine } from '@lucide/vue';
import { UiButton } from '@/components/controls';
import { useProjectStore } from '@/components/stores/projectStore';
import { getReviewActivity, type ReviewActivity } from '@/services/changes';
import { artKinds, artRequest, useArtBrief } from '@/composables/useArtBrief';
import {useBriefCopy} from '@/composables/useBriefCopy';
import ReadingCard from '@/components/share/ReadingCard.vue';
import ChangeReview from '@/components/dlg-editor/ChangeReview.vue';

const {t}=useI18n();
const projects=useProjectStore();
const project=computed(()=>projects.currentProject);
const topics=['novel','interactive','edit','art','game'] as const;
type Task = typeof topics[number];
const icons = {novel:BookOpen,interactive:GitFork,edit:PenLine,art:Palette,game:Gamepad2};
const task=ref<Task>(project.value ? 'novel' : 'game');
const offline=computed(()=>task.value==='game');
const requests=reactive<Record<Task,string>>({novel:'',interactive:'',edit:'',art:'',game:''});
const prepareArt = useArtBrief();
const artKind=ref<typeof artKinds[number]>('background');
const review=ref<InstanceType<typeof ChangeReview>>();
const activity=ref<ReviewActivity>();
const grant=computed(()=>{
  const access=activity.value;
  if (!access) return t('handoffDesk.unknown');
  return [access.enabled && 'CLI',access.mcp_enabled && 'MCP'].filter(Boolean).join(' · ') || t('handoffDesk.closed');
});

watch(project,()=>{
  for (const key of topics) requests[key]='';
  artKind.value='background';
  expanded.value=false;
});
const refreshCount=ref(0);
watch([project,task,()=>review.value?.visible,refreshCount],async ([name,topic,open],_,cleanup)=>{
  activity.value=undefined;
  if (!name || topic!=='edit' || open) return;
  const controller=new AbortController();
  // 离开较久后权限可能已到期，重新聚焦时按服务端状态再读一次。
  const refresh=()=>{ if (!controller.signal.aborted) refreshCount.value++; };
  let timer:number|undefined;
  window.addEventListener('focus',refresh);
  cleanup(()=>{
    controller.abort();
    window.clearTimeout(timer);
    window.removeEventListener('focus',refresh);
  });
  try {
    const state=await getReviewActivity(name,controller.signal);
    if (!controller.signal.aborted) {
      activity.value=state;
      const expiry=Math.min(...Object.values(state.grant_ends ?? {}));
      if (Number.isFinite(expiry)) timer=window.setTimeout(refresh,Math.max(20000,expiry*1000-Date.now()+500));
    }
  } catch { /* 权限未核实时仅显示未知，提交时由服务端再次校验。 */ }
},{immediate:true});
const brief=computed(()=>{
  if (task.value==='art') {
    return prepareArt(project.value || '',artRequest(artKind.value,requests.art));
  }
  const topic=task.value==='edit'?'workflow':task.value;
  const access=offline.value ? t('handoffDesk.localOnly') :
    t('handoffDesk.setup',{project:JSON.stringify(project.value),topic});
  return [access,t('handoffDesk.'+task+'Task'),t('handoffDesk.request'),requests[task.value].trim()].join('\n\n');
});
const {expanded,copied,manual,selectText,copy}=useBriefCopy(brief);
</script>

<style scoped>
.brief { font-size:15px; line-height:1.65; overflow-wrap:anywhere; }
p { margin:8px 0; }
.topics,.actions,.access { display:flex; align-items:center; gap:6px; flex-wrap:wrap; }
.access { justify-content:space-between; }
.topics { margin-block:12px; gap:10px; }
button:not([type=submit]) { cursor:pointer; }
.topics button,.actions>button:last-child,.access button {
  display:inline-flex; align-items:center; gap:6px; color:var(--spark-revision-mark); background:none; border:none; font:inherit; padding:6px 0;
}
.topics button { position:relative; color:var(--spark-text-muted); }
.topics [aria-pressed=true] { color:var(--spark-revision-mark); }
.topics [aria-pressed=true]::after {
  content:''; position:absolute; inset:auto 0 0; height:3px; border-radius:80% 10% 70% 20%; background:currentColor; transform-origin:left;
}
.paper { padding:12px; background:linear-gradient(118deg,var(--spark-revision-wash),transparent); margin-block:12px; }
small,.access { color:var(--spark-text-muted); }
.art-kind { display:flex; align-items:center; flex-wrap:wrap; gap:8px; margin-bottom:10px; }
.art-kind select { max-width:100%; width:auto; cursor:pointer; }
select,textarea { display:block; width:100%; box-sizing:border-box; background:var(--spark-revision-paper); color:inherit;
  font:inherit; resize:vertical; padding:8px 10px; border:1px solid var(--spark-revision-rule); border-radius:6px; }
textarea[readonly] { margin-top:10px; font-size:14px; }
@media(prefers-reduced-motion:no-preference) {
  .topics [aria-pressed=true]::after { animation:underline .23s ease-out; }
  @keyframes underline { from {transform:scaleX(0)} }
}
</style>
