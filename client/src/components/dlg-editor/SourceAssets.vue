<template>
  <details class="assets" @toggle="opened=($event.target as HTMLDetailsElement).open">
    <summary>{{ t('sourceAssets.title') }}</summary>
    <template v-if="opened">
      <p>{{ t('sourceAssets.scope') }}</p>
      <p v-if="!payload?.manifest">{{ t('sourceAssets.unknown') }}</p>
      <div v-for="row in linked.slice(0,limit)" :key="row.id" class="line">
        <button type="button" :disabled="busy" @click="emit('visit',row.index)">
          <strong>{{ row.index+1 }} · {{ row.text }}</strong>
          <small v-if="row.locked">{{ t('imageUse.locked') }}</small>
          <span v-for="image in row.images" :key="image.track">
            {{ t('shots.'+image.track) }} · {{ image.name }}
            <small v-if="image.inherited"> · {{ t('imageUse.inherited') }}</small>
            <small v-if="image.kind!=='visible'"> · {{ t('imageUse.'+image.kind) }}</small>
            <small v-if="image.missing && payload?.manifest"> · {{ t('shots.missing') }}</small>
            <small v-if="image.branches.length">{{ t('imageUse.branches') }} · {{ image.branches.join(' / ') }}</small>
          </span>
        </button>
        <button v-for="lang in row.languages" :key="lang" type="button" :disabled="busy"
          @click="emit('visit',row.index,lang)">{{ t('recording.title') }} · {{ lang }}</button>
      </div>
      <button v-if="linked.length>limit" type="button" @click="limit+=12">{{ t('terms.show') }}</button>
      <p v-if="!linked.length && lines.size">{{ t('sourceAssets.none') }}</p>
      <section v-if="looseShots.length || looseCues.length">
        <strong>{{ t('sourceAssets.separate') }}</strong>
        <p>{{ t('sourceAssets.separateHint') }}</p>
        <button v-for="{shot,index} in looseShots" :key="index" type="button" :disabled="busy"
          @click="emit('detached',index)">
          {{ shot.caption }} · {{ describeShot(shot,resolve) }}
        </button>
        <details v-if="looseCues.length">
          <summary>{{ t('recording.orphan',{n:looseCues.length}) }}</summary>
          <div v-for="cue in looseCues" :key="cue.key" class="line">
            <p v-for="(take,lang) in cue.takes" :key="lang">
              {{ lang }} · {{ take.source }} <small>{{ take.actor }} {{ take.translation }}</small>
            </p>
          </div>
        </details>
      </section>
    </template>
  </details>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue';
import { useI18n } from 'vue-i18n';
import type { SavedExcerpt } from '@/services/excerptDrafts';
import { describeShot, excerptRows, shotTracks } from '@/services/excerptScene';
import { imageUses, type ImageUse } from '@/services/imageUse';
import type { PresentationPayload } from '@/services/presentationService';
import { indexPresentationAssets } from '@/utils/playerPresentation';

const props=defineProps<{item:SavedExcerpt;lines:ReadonlySet<number>;payload?:PresentationPayload;busy:boolean}>();
const emit=defineEmits<{visit:[index:number,language?:string];detached:[index:number]}>();
const {t}=useI18n();
const opened=ref(false);
const limit=ref(12);
const resolve=computed(()=>indexPresentationAssets(props.payload?.manifest?.assets ?? {}));
const looseShots=computed(()=>(props.item.shots ?? []).flatMap((shot,index)=>shot.line===null?[{shot,index}]:[]));
const looseCues=computed(()=>(props.item.cues ?? []).filter(cue=>cue.line===null && Object.keys(cue.takes).length));

const linked=computed(()=>{
  const {item,lines}=props;
  const direct=new Map(item.shots?.map(shot=>[shot.line,shot]));
  const locked=new Set(item.locked_frames);
  const cues=new Map(item.cues?.filter(c=>(c.track ?? 'main')==='main').map(c=>[c.line,c.takes]));
  const rows=excerptRows(item.text);
  const images=rows.map(()=>[] as ImageUse[]);
  // 对照版有自己的行号。区间末尾的分支与继承状态不能算到整个区间的每一句。
  for(const use of imageUses([{...item,reference:undefined}],props.payload ?? {})){
    if(use.kind==='orphan') continue;
    for(let i=use.start;i<=use.end;i++) images[i].push(use);
  }
  return rows.flatMap(({id,text},index)=>{
    if(!lines.has(id)) return [];
    const languages=Object.keys(cues.get(id) ?? {});
    if(!languages.length && !images[index].length && !locked.has(id)) return [];
    return [{id,index,text,locked:locked.has(id),languages,images:images[index].map(use=>({
      track:use.track, kind:use.kind, missing:use.missing,
      name:resolve.value(use.id,shotTracks[use.track])?.title || use.id,
      inherited:use.inherited && !direct.get(id)?.[use.track],
      branches:index===use.end ? use.branches : [],
    }))}];
  });
});
</script>

<style scoped>
.assets { min-width:0; padding:.45rem .65rem; background:linear-gradient(103deg,var(--spark-revision-wash),transparent); overflow-wrap:anywhere; }
summary,button { color:var(--spark-revision-mark); cursor:pointer; padding:.35rem 0; }
p { line-height:1.7; margin:.4rem 0; }
.line,section { padding:.5rem 0; border-top:1px solid var(--spark-revision-rule); }
button { display:block; text-align:start; font:inherit; background:none; border:0; line-height:1.6; }
button:disabled { opacity:.55; }
button:hover { text-decoration:underline; text-underline-offset:3px; }
strong,span { display:block; color:var(--spark-revision-ink); }
small { color:var(--spark-text-muted); }
</style>
