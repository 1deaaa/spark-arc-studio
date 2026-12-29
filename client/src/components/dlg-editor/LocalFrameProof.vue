<template>
  <section class="local-proof">
    <input ref="picker" hidden type="file" multiple accept="image/png,image/jpeg,image/webp" @change="choose" />
    <div class="tools">
      <button type="button" :disabled="busy" @click="picker?.click()">
        <Images :size="16" /> {{ t('frameBoard.localPick') }}
      </button>
      <button v-if="items.length" type="button" :disabled="busy" @click="clear">{{ t('frameBoard.localClear') }}</button>
    </div>
    <p v-if="invalid" role="alert">{{ t('frameBoard.localError') }}</p>
    <template v-if="active">
      <small>{{ t('frameBoard.localHint') }}</small>
      <div v-if="items.length > 1" class="roll">
        <button v-for="(item,i) in items" :key="item.src" type="button" :aria-pressed="item === active"
          :title="item.file.name" @click="index=i">
          <img :src="item.src" alt="" loading="lazy" decoding="async" />
          <span>{{ i+1 }} · {{ item.file.name }}</span>
        </button>
      </div>
      <slot v-if="!broken" :src="active.src" :focus="focuses.get(active.src)" />
      <div :key="active.src" class="paper">
        <img :src="active.src" :alt="active.file.name" @load="measure" @error="fail" />
        <p v-if="broken" role="alert">{{ t('frameBoard.localError') }}</p>
        <template v-else-if="size">
          <small>{{ active.file.name }} · {{ size }} · {{ (active.file.size / 1048576).toFixed(2) }} MiB</small>
          <FrameCrop :src="active.src" :name="active.file.name" editable :focus="focuses.get(active.src)"
            @focus-change="setFocus" />
          <button type="button" :disabled="busy" @click="emit('upload', active.file, focuses.get(active.src))">
            <Upload :size="15" /> {{ t('frameBoard.upload') }}
          </button>
        </template>
      </div>
    </template>
  </section>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, ref, shallowRef, watch } from 'vue';
import { useI18n } from 'vue-i18n';
import { Images, Upload } from '@lucide/vue';
import type { FrameFocus } from '@/services/presentationService';
import FrameCrop from './FrameCrop.vue';

defineProps<{busy:boolean}>();
const emit = defineEmits<{upload:[file:File, focus?:FrameFocus]}>();
const {t} = useI18n();
const picker = ref<HTMLInputElement>();
const items = shallowRef<{file:File;src:string}[]>([]);
const focuses = ref(new Map<string, FrameFocus>());
function setFocus(point?:FrameFocus) {
  if (!active.value) return;
  if (point) focuses.value.set(active.value.src,point);
  else focuses.value.delete(active.value.src);
}
const index = ref(0);
const active = computed(() => items.value[index.value]);
const size = ref('');
const broken = ref(false);
const invalid = ref(false);
watch(active, () => { size.value=''; broken.value=false; }, {flush:'sync'});

function clear() {
  for (const item of items.value) URL.revokeObjectURL(item.src);
  focuses.value.clear();
  items.value=[];
  index.value=0;
  invalid.value=false;
}
onBeforeUnmount(clear);
function choose() {
  const input = picker.value;
  if (!input?.files?.length) return;
  const files = Array.from(input.files);
  input.value='';
  // 选错一批时保留上一次的本地对照，不截断、不偷偷上传。
  if (files.length > 6 || files.some(file => !file.size || file.size > 25*1024*1024 ||
    !['image/png','image/jpeg','image/webp'].includes(file.type))) {
    invalid.value=true;
    return;
  }
  clear();
  items.value=files.map(file => ({file,src:URL.createObjectURL(file)}));
}
function measure(event:Event) {
  const image=event.currentTarget as HTMLImageElement;
  if (image.src !== active.value?.src) return;
  if (image.naturalWidth && image.naturalHeight) size.value=image.naturalWidth+' × '+image.naturalHeight;
  else fail(event);
}
function fail(event:Event) {
  if ((event.currentTarget as HTMLImageElement).src === active.value?.src) broken.value=true;
}
</script>

<style scoped>
.local-proof { min-width:0; line-height:1.65; overflow-wrap:anywhere; }
.tools,.roll {display:flex; gap:12px; align-items:center;}
.tools {flex-wrap:wrap;}
button {color:var(--spark-revision-mark); cursor:pointer; font:inherit; padding:6px 0;}
button:disabled {opacity:.5; cursor:default;}
button svg {display:inline; vertical-align:middle;}
.roll {overflow:auto; padding:6px 2px; margin-block:6px;}
.roll button {flex:0 0 100px; min-width:0; text-align:start;}
.roll img {width:100%; aspect-ratio:3/2; object-fit:cover; border-radius:4px;}
.roll span {display:block; font-size:13px; overflow:hidden; white-space:nowrap; text-overflow:ellipsis;}
.roll [aria-pressed=true] {box-shadow:inset 0 -2px currentColor;}
.paper {padding:10px; background:linear-gradient(115deg,var(--spark-revision-wash),transparent);}
.paper>img {width:100%;max-height:34dvh;object-fit:contain;}
small {color:var(--spark-text-muted);}
@media (prefers-reduced-motion:no-preference) {
  .paper>img { animation:develop .26s ease-out; }
  @keyframes develop {from {opacity:.35}}
}
</style>
