<template>
  <details v-if="available" class="link" @toggle="toggled">
    <summary>{{ t('lineLink.title') }}</summary>
    <template v-if="!connected">
      <p>{{ t('lineLink.hint') }}</p>
      <button type="button" @click="copy">{{ t(copied?'components.mcpConnectCard.copied':'lineLink.help') }}</button>
      <textarea v-if="manual" readonly rows="3" :value="instructions" @focus="selectText" />
      <div class="tools">
        <input type="password" autocomplete="off" maxlength="38" spellcheck="false" v-model.trim="code"
          :placeholder="t('lineLink.code')" :aria-label="t('lineLink.code')" @keydown.enter.prevent="pair" />
        <button type="button" :disabled="!linkPort(code) || pairing" @click="pair">{{ t('lineLink.pair') }}</button>
      </div>
    </template>
    <template v-else>
      <p>{{ t('lineLink.charge',{n:remaining}) }}</p>
      <div class="tools">
        <button v-if="!running" type="button" :disabled="disabled || !remaining" @click="send">{{ t(thread?'lineLink.threadRun':'lineLink.run') }}</button>
        <button v-else type="button" :disabled="stopping" @click="cancel">{{ t('lineLink.stop') }}</button>
        <button type="button" @click="disconnect()">{{ t('lineLink.leave') }}</button>
      </div>
    </template>
    <small v-if="notice" role="status">{{ t('lineLink.'+notice) }}</small>
  </details>
</template>
<script setup lang="ts">
import {computed,onBeforeUnmount,ref,watch} from 'vue';
import {useI18n} from 'vue-i18n';
import {useBriefCopy} from '@/composables/useBriefCopy';
import {linkPort,linkProof} from '@/services/localLineLink';
import {lineCandidate} from '@/services/roleRehearsal';

const props=defineProps<{request:string;disabled:boolean;purpose?:'thread'}>();
const emit=defineEmits<{candidate:[text:string];running:[busy:boolean]}>();
const {t}=useI18n();
const origin=window.location.origin;
const available=/^http:\/\/(localhost|127\.0\.0\.1):\d+$/.test(origin) && !!globalThis.crypto?.subtle;
const thread=props.purpose==='thread';
const instructions=computed(()=>t(thread?'lineLink.threadInstruction':'lineLink.instruction',{origin}));
const {copy,copied,manual,selectText}=useBriefCopy(instructions);
const code=ref('');
const notice=ref('');
const pairing=ref(false);
const connected=ref(false);
const running=ref(false);
const stopping=ref(false);
const remaining=ref(0);
let socket:WebSocket|undefined;
let timeout:ReturnType<typeof setTimeout>|undefined;
function disconnect(reason=''){
  clearTimeout(timeout);
  const old=socket;
  socket=undefined;
  old?.close();
  code.value='';
  notice.value=reason;
  pairing.value=connected.value=running.value=stopping.value=false;
}
function toggled(e:Event){
  if (!(e.target as HTMLDetailsElement).open) disconnect();
}
function pair(){
  const port=linkPort(code.value);
  if (!port || socket || !available) return;
  let key=code.value;
  code.value='';
  pairing.value=true;
  notice.value='waiting';
  let ws:WebSocket;
  try {ws=new WebSocket('ws://127.0.0.1:'+port+(thread?'/thread':'/line'));}
  catch {disconnect('lost');return;}
  socket=ws;
  timeout=setTimeout(()=>disconnect('lost'),8000);
  let proof:Awaited<ReturnType<typeof linkProof>>|undefined;
  let verified=false;
  async function receive(raw:string){
    if (ws!==socket) return;
    if (typeof raw!=='string' || raw.length>131072) throw Error();
    if (!proof){
      proof=await linkProof(key,raw);
      key='';
      if (ws===socket) ws.send(proof.answer);
    } else if (!verified){
      verified=await proof.verify(raw);
      if (!verified) throw Error();
    } else if (!connected.value){
      if (!/^[1-9]$/.test(raw)) throw Error();
      clearTimeout(timeout);
      remaining.value=Number(raw);
      connected.value=true;
      pairing.value=false;
      notice.value='';
    } else if (running.value && raw!=='started'){
      clearTimeout(timeout);
      const report=JSON.parse(raw);
      running.value=false;
      if (stopping.value || report.status==='cancelled'){
        notice.value=report.cancellation==='acknowledged'?'stopped':'uncertain';
      } else {
        const text=thread ? (report.status==='completed' && report.request?.request===JSON.parse(props.request).request &&
          typeof report.candidate==='string' ? report.candidate : null) : lineCandidate(raw,props.request);
        if (text && !props.disabled) {
          emit('candidate',text);
          notice.value=thread?'threadDone':'done';
        } else notice.value=report.status==='denied'?'denied':report.status==='auth_required'?'login':thread?'threadFailed':'failed';
      }
      stopping.value=false;
      if (!remaining.value) disconnect(notice.value);
    }
  }
  // 浏览器收包与 WebCrypto 异步完成的顺序不同，逐帧验证后才开放发送。
  let queue=Promise.resolve();
  ws.onmessage=e=>{queue=queue.then(()=>receive(e.data)).catch(()=>{if(ws===socket) disconnect('lost');});};
  ws.onclose=()=>{void queue.then(()=>{if(ws===socket) disconnect(running.value?'uncertain':'lost');});};
}
function send(){
  if (!connected.value || running.value || props.disabled || !remaining.value || socket?.readyState!==1) return;
  socket.send(props.request);
  remaining.value--;
  running.value=true;
  notice.value='working';
  timeout=setTimeout(()=>disconnect('uncertain'),150000);
}
function cancel(){
  if (!running.value || stopping.value) return;
  stopping.value=true;
  notice.value='stopping';
  if (socket?.readyState===1) socket.send('cancel');
}
watch(running,value=>emit('running',value),{flush:'sync'});
watch(()=>props.request,cancel,{flush:'sync'});
onBeforeUnmount(()=>disconnect());
</script>
<style scoped>
.link { margin:.7em 0; padding:.5em .75em; background:linear-gradient(105deg,var(--spark-revision-wash),transparent); }
summary,button { cursor:pointer; color:var(--spark-revision-mark); }
button,input,textarea { color:inherit; font:inherit; border:1px solid var(--spark-revision-rule); padding:.35em .55em; border-radius:6px; background:var(--action-paper); }
button:disabled { opacity:.55; cursor:default; }
input { min-width:0; flex:1 1 9em; }
textarea { width:100%; box-sizing:border-box; }
.tools { display:flex; flex-wrap:wrap; gap:.5em; margin:.5em 0; }
small,p { display:block; color:var(--spark-text-muted); }
</style>
