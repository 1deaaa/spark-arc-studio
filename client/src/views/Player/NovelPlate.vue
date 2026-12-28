<template>
  <template v-if="parts">{{ parts.before }}<button class="ink" type="button"
    :aria-label="t('plates.open')+' · '+plate.quote" aria-haspopup="dialog" @click.stop="show">{{ plate.quote }}<ImageIcon aria-hidden="true" /></button>{{ parts.after }}</template>
  <template v-else>{{ text }}</template>
  <dialog ref="dialog" :aria-label="t('plates.open')" @click.stop="close" @pointerdown.stop @keydown.stop
    @close="opened=false">
    <figure v-if="opened" @click.stop>
      <button class="fold" type="button" autofocus @click="close"><X :size="17" />{{ t('plates.back') }}</button>
      <p v-if="failed" role="alert">{{ t('plates.missing') }}</p>
      <img v-else :src="src" :alt="plate.alt" @error="failed=true" />
      <figcaption>{{ plate.quote }}<small v-if="plate.alt">{{ plate.alt }}</small></figcaption>
    </figure>
  </dialog>
</template>
<script setup lang="ts">
import { computed, nextTick, ref } from 'vue';
import { useI18n } from 'vue-i18n';
import { Image as ImageIcon, X } from '@lucide/vue';
import { presentationAssetUrl } from '@/utils/playerPresentation';

export type ReaderPlate = {paragraph:number;offset:number;quote:string;alt:string;path:string};
const props = defineProps<{text:string;plate:ReaderPlate;base:string}>();
const { t } = useI18n();
const dialog = ref<HTMLDialogElement>();
const opened = ref(false);
const failed = ref(false);
const src = computed(()=>presentationAssetUrl({id:'plate',type:'scene_illustration',path:props.plate.path},props.base));
const parts = computed(()=>{
  const chars = Array.from(props.text);
  const {offset,quote} = props.plate;
  const end = offset + Array.from(quote).length;
  if (chars.slice(offset,end).join('') !== quote) return;
  return {before:chars.slice(0,offset).join(''),after:chars.slice(end).join('')};
});
async function show() {
  failed.value = false;
  opened.value = true;
  await nextTick();
  dialog.value?.showModal();
}
function close() { dialog.value?.close(); }
</script>
<style scoped>
.ink,.fold { border:0; padding:0; margin:0; font:inherit; letter-spacing:inherit; cursor:pointer; color:inherit; }
.ink { display:inline; text-indent:0; text-align:inherit; overflow-wrap:anywhere; max-width:100%;
  background:linear-gradient(175deg,transparent 58%,color-mix(in srgb,var(--accent-color) 23%,transparent) 88%,transparent);
  text-decoration:underline dotted var(--accent-color); text-underline-offset:.24em; }
.ink svg { display:inline; height:.85em; width:.85em; margin-inline:.15em; color:var(--accent-color); vertical-align:baseline; }
.ink:hover,.ink:focus-visible { color:var(--accent-color); }
dialog { padding:0; border:0; text-indent:0; margin:auto; background:none; color:var(--text-color); font:inherit; }
dialog::backdrop { background:rgb(6 10 20 / .91); }
figure { max-width:min(90vw,1000px); margin:0; display:grid; justify-items:center; gap:12px; text-align:center; }
.fold { display:flex; align-items:center; justify-self:end; gap:6px; padding:6px; font-size:15px; background:transparent; }
img { max-height:62dvh; max-width:100%; min-width:0; object-fit:contain; border-radius:2px;
  clip-path:polygon(0 1%,17% .3%,29% 1%,43% .4%,55% 1%,71% .2%,84% 1%,99.6% .5%,100% 36%,99.3% 64%,100% 99.4%,84% 100%,70% 99%,45% 99.8%,21% 99%,1% 100%,.3% 74%,.8% 46%); }
figcaption { max-width:42em; line-height:1.6; white-space:normal; overflow-wrap:anywhere; }
small { display:block; margin-top:.35em; color:var(--accent-color); }
@media(prefers-reduced-motion:no-preference) {
  dialog[open] figure { animation:lift .32s cubic-bezier(.22,1,.36,1); }
  dialog[open]::backdrop { animation:veil .2s; }
}
@keyframes lift { from { opacity:0; transform:translateY(12px) rotate(-.65deg) scale(.978); } }
@keyframes veil { from { opacity:0; } }
</style>
