<template>
  <section class="intake">
    <input ref="picker" hidden type="file" multiple accept="image/png" @change="choose"/>
    <button type="button" :disabled="pending" @click="picker?.click()"><Images :size="15"/> {{ t('castArt.receive') }}</button>
    <button v-if="items.length" type="button" :disabled="pending" @click="clear">{{ t('frameBoard.localClear') }}</button>
    <small v-if="fileError" role="alert">{{ t('castArt.invalid') }}</small>
    <template v-if="items.length">
      <p>{{ t('castArt.fileHint') }}</p>
      <div class="strip">
        <button v-for="(item,i) in items" :key="item.src" type="button" :aria-pressed="current===item"
          :disabled="pending" :title="item.file.name" @click="index=i">
          <img :src="item.src" loading="lazy" decoding="async" alt=""/>
          <span>{{ item.file.name }}</span>
        </button>
      </div>
      <div class="tools">
        <button v-for="tone in tones" :key="tone" type="button" :aria-pressed="backdrop===tone"
          @click="backdrop=tone">{{ t('castArt.'+tone) }}</button>
        <button v-if="alternates.length" type="button" :aria-pressed="compare" @click="compare=!compare">
          {{ t('castArt.compare') }}
        </button>
      </div>
      <div v-if="current" :key="current.src" class="proof" :class="{paired:peer}">
        <figure :data-tone="backdrop">
          <img :src="current.src" :alt="current.file.name" @load="loaded" @error="fail"/>
          <figcaption v-if="peer">{{ t('castArt.selected') }} · {{ current.file.name }}</figcaption>
        </figure>
        <figure v-if="peer" :data-tone="backdrop">
          <img :src="peer.src" :alt="peer.file.name"/>
          <figcaption>
            <button type="button" :disabled="pending" @click="swap">{{ t('castArt.swap') }} · {{ peer.file.name }}</button>
          </figcaption>
        </figure>
        <div>
          <small>{{ current.file.name }} <span v-if="current.size">· {{ current.size }}</span></small>
          <label v-if="peer && alternates.length>1">{{ t('castArt.compareWith') }}
            <select v-model="peerUrl">
              <option v-for="item in alternates" :key="item.src" :value="item.src">{{ item.file.name }}</option>
            </select>
          </label>
          <label>{{ t('castArt.match') }}
            <select v-model="current.id" :disabled="pending">
              <option value="">{{ t('castArt.pick') }}</option>
              <option v-for="role in missing" :key="role.id" :value="role.id">{{ role.name }} · #{{ role.id }}</option>
            </select>
          </label>
          <small v-if="duplicate" role="status">{{ t('castArt.duplicateSlot',{n:slotNumber}) }}</small>
          <button v-if="slotNumber && role && current.ready && !current.error" type="button" :disabled="pending"
            :aria-pressed="!!received?.get(role.id)?.has(slotNumber)"
            @click="emit('mark',role.id,slotNumber)">
            {{ t(received?.get(role.id)?.has(slotNumber)?'castArt.unmark':'castArt.mark',{n:slotNumber}) }}
          </button>
          <p v-if="role">{{ t('castArt.default',{name:role.name}) }}</p>
          <button type="button" :disabled="pending || !role?.name.trim() || !current.ready" @click="submit">
            <Upload :size="15"/> {{ t(pending ? 'castArt.saving' : 'castArt.use') }}
          </button>
          <p v-if="current.error" role="alert">{{ t(current.error) }}</p>
        </div>
      </div>
    </template>
  </section>
</template>
<script setup lang="ts">
import {computed,onBeforeUnmount,ref,watch} from 'vue';
import {spriteIntakeLimit} from '@/composables/useArtBrief';
import {Images,Upload} from '@lucide/vue';
import {useI18n} from 'vue-i18n';
import {getPresentationErrorStatus,uploadPresentationSprite,type PresentationManifest} from '@/services/presentationService';

const props=defineProps<{copies?:number;received?:ReadonlyMap<string,ReadonlySet<number>>;aliases?:ReadonlyMap<string,string>;project:string; missing:{id:string;name:string}[]}>();
const emit=defineEmits<{mark:[id:string,n:number];accepted:[project:string,id:string,manifest:PresentationManifest]}>();
const {t}=useI18n();
type Candidate={suggested:string;slot:number;file:File;src:string;id:string;ready:boolean;error:string;size?:string};
const picker=ref<HTMLInputElement>();
const items=ref<Candidate[]>([]);
const index=ref(0);
const fileError=ref(false);
const pending=ref(false);
const current=computed(()=>items.value[index.value]);
const role=computed(()=>props.missing.find(r=>r.id===current.value?.id));
const slotNumber=computed(()=>{
  const item=current.value;
  return item && item.suggested===item.id && item.slot>0 && item.slot<=(props.copies??0) ? item.slot : 0;
});
const duplicate=computed(()=>slotNumber.value>0 && items.value.some(item=>
  item!==current.value && item.id===current.value?.id && item.suggested===item.id && item.slot===slotNumber.value));
const tones=['paper','night','grid'] as const;
const backdrop=ref<typeof tones[number]>('grid');
const compare=ref(false);
const peerUrl=ref('');
const alternates=computed(()=>role.value ? items.value.filter(item=>item!==current.value && item.id===role.value?.id && !item.error) : []);
const peer=computed(()=>compare.value ? alternates.value.find(item=>item.src===peerUrl.value) ?? alternates.value[0] : undefined);
function swap(){
  if(!current.value || !peer.value || pending.value) return;
  const next=items.value.indexOf(peer.value);
  peerUrl.value=current.value.src;
  index.value=next;
}
function clear(){
  compare.value=false;
  peerUrl.value='';
  items.value.forEach(item=>URL.revokeObjectURL(item.src));
  items.value=[];
  index.value=0;
  fileError.value=false;
}
onBeforeUnmount(clear);
watch(()=>props.project,clear);
watch(()=>props.missing,(roles,old)=>{
  for(const item of items.value) {
    const before=old.find(r=>r.id===item.id);
    if(before && !roles.some(r=>r.id===item.id && r.name===before.name)) item.id='';
  }
});
function choose(){
  const input=picker.value;
  if(!input?.files?.length || pending.value) return;
  const files=Array.from(input.files);
  input.value='';
  if(files.length>spriteIntakeLimit || files.some(f=>f.type!=='image/png'||!f.size||f.size>25*1024*1024)){
    fileError.value=true;
    return;
  }
  clear();
  items.value=files.map(file=>{
    const match=/^sprite-([0-9]{1,20}|s[a-f0-9]{12})-([0-9]+)\.png$/i.exec(file.name);
    const key=match?.[1].toLowerCase();
    const suggested=key?.startsWith('s') ? props.aliases?.get(key) : key;
    const id=props.missing.find(r=>r.id===suggested)?.id ?? '';
    return {file,src:URL.createObjectURL(file),id,suggested:id,slot:Number(match?.[2]??0),ready:false,error:''};
  });
}
function loaded(event:Event){
  const image=event.currentTarget as HTMLImageElement;
  if(current.value?.src!==image.src) return;
  if(image.naturalWidth*image.naturalHeight>24000000) fail(event);
  else {
    current.value.size=image.naturalWidth+' × '+image.naturalHeight;
    current.value.ready=true;
  }
}
function fail(event:Event){
  if(current.value?.src!==(event.currentTarget as HTMLImageElement).src) return;
  current.value.ready=false;
  current.value.error='castArt.invalid';
}
async function submit(){
  const item=current.value;
  const target=role.value;
  const project=props.project;
  if(pending.value || !item?.ready || !target || !target.name.trim()) return;
  pending.value=true;
  item.error='';
  try {
    const result=await uploadPresentationSprite(project,item.file,{characterId:target.id,expectedMissingName:target.name});
    if(!result.asset?.id || !result.manifest?.assets?.[result.asset.id]) throw new Error();
    if(project!==props.project || !items.value.includes(item)) return;
    // 其余候选仍可查看，不自动把同一人物的另一张图改交给下一人。
    URL.revokeObjectURL(item.src);
    items.value=items.value.filter(entry=>entry!==item);
    index.value=Math.max(0,items.value.findIndex(entry=>entry.id && entry.id!==target.id));
    emit('accepted',project,target.id,result.manifest);
  } catch(error){
    const code=getPresentationErrorStatus(error);
    item.error=code===409 ? 'castArt.conflict' : code===400 ? 'castArt.invalid' : 'castArt.unknown';
  } finally {
    pending.value=false;
  }
}
</script>
<style scoped>
.intake {border-top:1px dashed var(--spark-revision-rule); margin-top:8px; padding-top:5px; overflow-wrap:anywhere;}
button {font:inherit; color:var(--spark-revision-mark); cursor:pointer; padding:6px 0; margin-right:10px;}
button:disabled {cursor:default; opacity:.5;}
svg {display:inline; vertical-align:middle;}
small,p {display:block; margin-block:6px; color:var(--spark-text-muted);}
.strip {display:flex; overflow-x:auto; padding:3px; margin-bottom:8px;}
.strip button {flex:0 0 80px; min-width:0;}
.strip img {width:100%; height:82px; object-fit:contain;}
.strip span {display:block; font-size:12px; overflow:hidden; text-overflow:ellipsis; white-space:nowrap;}
.strip [aria-pressed=true] {outline:1px solid currentColor; border-radius:4px;}
.proof {display:grid; grid-template-columns:minmax(90px,38%) minmax(0,1fr);align-items:center;gap:10px;}
.tools {display:flex; flex-wrap:wrap; font-size:.9em;}
.tools button[aria-pressed=true] {text-decoration:underline; text-underline-offset:.32em;}
.paired {grid-template-columns:repeat(2,minmax(0,1fr));align-items:start;}
.paired>div {grid-column:1/-1;}
figure {min-width:0;margin:0;}
figure img {object-fit:contain;width:100%;height:clamp(140px,32dvh,420px);border-radius:6px;}
[data-tone=paper] img {background:#f7f7fa;}
[data-tone=night] img {background:#182132;}
[data-tone=grid] img {background:repeating-conic-gradient(var(--spark-revision-wash) 0 25%,transparent 0 50%) 0/18px 18px;}
figcaption {font-size:.85em;text-align:center;padding-block:6px;}
figcaption button {padding:0;margin:0;}
.intake {container-type:inline-size;}
@container (max-width:330px) {
  .proof:not(.paired) {grid-template-columns:minmax(0,1fr);}
}
select {font:inherit;display:block;max-width:100%;border:1px solid var(--spark-revision-rule);border-radius:5px;padding:6px;background:var(--spark-revision-paper);color:inherit;}
[role=alert] {color:var(--spark-text);}
</style>
