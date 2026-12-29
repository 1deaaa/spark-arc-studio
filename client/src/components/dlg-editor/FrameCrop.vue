<template>
  <section>
    <details @toggle="opened=($event.currentTarget as HTMLDetailsElement).open">
      <summary>{{ t('frameBoard.checkPoint') }}</summary>
      <template v-if="opened">
        <small>{{ t(editable ? 'frameBoard.focusHint' : 'frameBoard.checkHint') }}</small>
        <button class="original" type="button" :aria-label="t('frameBoard.checkPoint')+' · '+name"
          @click="pick" @keydown="step">
          <img :src="src" :alt="name" draggable="false" @load="measure"/>
          <i :style="pointStyle(point)" aria-hidden="true"></i>
        </button>
        <button v-if="editable" type="button" class="pin" @click="emit('focusChange', point)">
          {{ t('frameBoard.pin') }}
        </button>
      </template>
    </details>
    <div v-if="focus" class="pinned">
      {{ t('frameBoard.pinned') }}
      <button v-if="editable" type="button" class="pin" @click="reset">{{ t('frameBoard.center') }}</button>
    </div>
    <div v-if="opened || !compact" class="formats" aria-live="polite">
      <figure v-for="frame in frames" :key="frame.name">
        <div class="view" :style="{aspectRatio:String(frame.ratio)}">
          <img :src="src" :style="{objectPosition:framePosition(focus)}" alt=""/>
          <span aria-hidden="true"></span>
          <i v-if="frame.status && frame.status!=='outside'" :style="pointStyle(frame)" aria-hidden="true"></i>
        </div>
        <figcaption>{{ t('frameBoard.'+frame.name) }}
          <b v-if="frame.status">{{ t('frameBoard.'+frame.status) }}</b>
        </figcaption>
      </figure>
    </div>
    <small v-if="opened || !compact">{{ t(focus ? 'frameBoard.focusCrop' : 'frameBoard.crop') }}</small>
  </section>
</template>
<script setup lang="ts">
import {computed,ref} from 'vue';
import {useI18n} from 'vue-i18n';

import { frameFocus, framePosition } from '@/utils/playerPresentation';
import type { FrameFocus } from '@/services/presentationService';

const props=defineProps<{src:string;name:string;compact?:boolean;editable?:boolean;focus?:FrameFocus}>();
const emit=defineEmits<{focusChange:[point?:FrameFocus]}>();
const {t}=useI18n();
const formats=[{name:'phone',ratio:9/16},{name:'stage',ratio:16/9},{name:'item',ratio:1}];
const opened=ref(false);
const sourceRatio=ref(0);
const point=ref(frameFocus(props.focus));
function reset() {
  point.value=frameFocus();
  emit('focusChange');
}
const clamp=(n:number)=>Math.max(0,Math.min(1,n));
const pointStyle=({x,y}:{x:number;y:number})=>({left:x*100+'%',top:y*100+'%'});
function measure(event:Event) {
  const image=event.target as HTMLImageElement;
  if(image.naturalHeight) sourceRatio.value=image.naturalWidth/image.naturalHeight;
}
function pick(event:MouseEvent) {
  if(!event.detail) {point.value={x:.5,y:.5};return;}
  const rect=(event.currentTarget as HTMLElement).getBoundingClientRect();
  if(rect.width && rect.height)point.value={
    x:clamp((event.clientX-rect.left)/rect.width),y:clamp((event.clientY-rect.top)/rect.height),
  };
}
function step(event:KeyboardEvent) {
  const offset:Record<string,number[]>={ArrowLeft:[-1,0],ArrowRight:[1,0],ArrowUp:[0,-1],ArrowDown:[0,1]};
  const delta=offset[event.key];
  if(!delta)return;
  event.preventDefault();
  point.value={x:clamp(point.value.x+delta[0]/50),y:clamp(point.value.y+delta[1]/50)};
}
const frames=computed(()=>formats.map(format=>{
  // 与 CSS object-position 同步，构图点在不同画幅中保留相同的相对位置。
  const anchor=frameFocus(props.focus);
  const scale=sourceRatio.value/format.ratio || 1;
  const x=anchor.x+(point.value.x-anchor.x)*Math.max(1,scale);
  const y=anchor.y+(point.value.y-anchor.y)*Math.max(1,1/scale);
  const distance=Math.min(x,1-x,y,1-y);
  const status=!opened.value||!sourceRatio.value?'':distance<0?'outside':distance<.1?'edge':'inside';
  return {...format,x,y,status};
}));
</script>
<style scoped>
.pin {cursor:pointer; color:var(--spark-revision-mark); font:inherit; padding:6px 0;}
.pinned {display:flex; flex-wrap:wrap; gap:8px; align-items:center; font-size:.93em;}
summary {cursor:pointer;color:var(--spark-revision-mark);padding-block:8px}
small {display:block;line-height:1.65;margin-block:4px;color:var(--spark-text-muted)}
.original {display:block;position:relative;padding:0;margin:10px auto 14px;width:fit-content;
  max-width:100%;background:none;border:0;cursor:crosshair;touch-action:manipulation}
.original:focus-visible {outline:2px solid var(--spark-revision-mark);outline-offset:4px}
.original img {display:block;max-width:100%;max-height:38dvh;width:auto;height:auto}
.formats {display:grid;grid-template-columns:minmax(0,9fr) minmax(0,28.444fr) minmax(0,16fr);gap:8px}
figure {margin:0;text-align:center;font-size:12px;overflow-wrap:anywhere}
.view {position:relative;overflow:hidden;border-radius:6px;background:var(--spark-stage-bg)}
.view img {position:absolute;inset:0;width:100%;height:100%;object-fit:cover}
.view span {position:absolute;inset:10%;border:1px dashed var(--spark-stage-text);
  box-shadow:0 0 0 100px color-mix(in srgb,var(--spark-stage-bg) 32%,transparent)}
i {position:absolute;transform:translate(-50%,-50%) rotate(-15deg);width:14px;height:14px;
  border:2px solid white;box-shadow:0 0 0 1px #162334,inset 0 0 0 1px #162334;
  border-radius:50% 44% 52% 46%;pointer-events:none}
b {display:block;color:var(--spark-revision-mark);font-weight:500}
@media(prefers-reduced-motion:no-preference){i{transition:left .15s ease-out,top .15s ease-out}}
</style>
