<template>
  <section :aria-label="t('imageTrial.format')" class="proof">
    <div class="screen" :class="format" :style="{ '--preview-scale':scale/100 }" ref="screen">
      <img v-if="art.background" class="back" :src="art.background" :style="{objectPosition:art.position}"
        alt="" @error="emit('broken',art.background)" />
      <img v-if="art.sprite" class="actor" :class="art.actorPosition" :src="art.sprite"
        alt="" @error="emit('broken',art.sprite)" />
      <div ref="plate" class="plate">
        <strong v-if="speaker">{{ speaker }}</strong>
        <div class="copy" ref="copy" :tabindex="scrolls ? 0 : undefined">
          <div>{{ text }}</div>
          <div class="translation" v-if="translation">{{ translation }}</div>
        </div>
      </div>
      <i v-if="art.background && art.focus && showPoint" aria-hidden="true"
        :style="{left:art.focus.x*100+'%',top:art.focus.y*100+'%'}" />
    </div>
    <div class="notes">
      <span>{{ t('imageTrial.sample',{ ratio:format==='wide' ? '16∶9' : '9∶16',scale }) }}</span>
      <button v-if="art.focus && art.background" type="button" :aria-pressed="showPoint" @click="showPoint=!showPoint">
        <Crosshair :size="14" />{{ t('imageTrial.point') }}
      </button>
    </div>
    <div role="status">
      <div v-if="art.missing">{{ t('shots.missing') }} · {{ art.missing }}</div>
      <div v-if="covered">{{ t('imageTrial.covered') }}</div>
      <div v-if="scrolls">{{ t('imageTrial.scroll') }}</div>
    </div>
    <details class="transcript">
      <summary>{{ t('imageTrial.read') }}</summary>
      <b>{{ speaker }}</b> {{ text }}
      <div v-if="translation">{{ translation }}</div>
    </details>
  </section>
</template>

<script setup lang="ts">
import { onMounted, onBeforeUnmount, ref, watch } from 'vue';
import { useI18n } from 'vue-i18n';
import { Crosshair } from '@lucide/vue';
import type { FrameFocus } from '@/services/presentationService';

const props = defineProps<{
  format:'portrait'|'wide'; scale:number; speaker?:string; text:string; translation?:string;
  art:{background:string; position:string; sprite:string; actorPosition:string; missing:string; focus?:FrameFocus};
}>();
const emit = defineEmits<{broken:[url:string]}>();
const { t } = useI18n();
const showPoint = ref(false);
const covered = ref(false);
const scrolls = ref(false);
const screen = ref<HTMLElement>();
const plate = ref<HTMLElement>();
const copy = ref<HTMLElement>();
let observer:ResizeObserver | undefined;

function measure() {
  if (!screen.value || !plate.value || !copy.value) return;
  const frame = screen.value.getBoundingClientRect();
  const box = plate.value.getBoundingClientRect();
  const point = props.art.focus;
  // 与 object-position 同一锚点，缩放后仍在画幅内相同的相对位置。
  const x = frame.left + (point?.x ?? 0) * frame.width;
  const y = frame.top + (point?.y ?? 0) * frame.height;
  covered.value = !!(props.art.background && point && frame.width && x >= box.left && x <= box.right &&
    y >= box.top && y <= box.bottom);
  scrolls.value = copy.value.scrollHeight > copy.value.clientHeight + 1;
}
onMounted(() => {
  measure();
  if (typeof ResizeObserver !== 'undefined') {
    observer = new ResizeObserver(measure);
    for (const element of [screen.value,plate.value,copy.value]) if (element) observer.observe(element);
  }
});
watch([() => props.text,() => props.translation], () => {
  if (copy.value) copy.value.scrollTop = 0;
}, {flush:'post'});
watch(() => [props.art,props.format,props.scale,props.text,props.translation,props.speaker],measure,{flush:'post'});
onBeforeUnmount(() => observer?.disconnect());
</script>

<style scoped>
.proof { min-width:0; font:14px/1.65 var(--spark-font); color:var(--spark-text-muted); }
.screen {
  container-type:size; position:relative; margin-inline:auto; isolation:isolate; overflow:hidden;
  background:radial-gradient(ellipse at 30% 5%,color-mix(in srgb,var(--spark-stage-blue) 30%,transparent),transparent 65%),var(--spark-stage-bg);
  border-radius:9px; color:var(--spark-stage-text);
}
/* 横竖构图均按 720 单位高缩放，避免编辑面板宽度改变对白的换行位置。 */
.wide { aspect-ratio:16/9; width:min(100%,106.66dvh); }
.portrait { aspect-ratio:9/16; width:min(100%,33.75dvh); }
img { position:absolute; display:block; inset:0; width:100%; height:100%; object-fit:cover; }
.actor { inset:auto 4% 12%; margin-inline:auto; height:76%; width:62%; object-fit:contain; object-position:center bottom; }
.portrait .actor { inset:auto 2% 22%; height:62%; width:88%; }
.actor.left { margin-left:0; object-position:left bottom; }
.actor.right { margin-right:0; object-position:right bottom; }
.plate {
  box-sizing:border-box; position:absolute; inset:auto 0 6.11% 0; margin:auto;
  width:min(92%,127.78cqh); padding:4.44cqh 5.56cqh; text-align:start;
  border:1px solid color-mix(in srgb,var(--spark-stage-text) 24%,transparent);
  border-radius:.7cqh 3cqh 1cqh 2.2cqh;
  background:linear-gradient(110deg,color-mix(in srgb,var(--spark-stage-blue) 12%,transparent),transparent 62%),
    color-mix(in srgb,var(--spark-stage-bg) 89%,transparent);
}
.portrait .plate { padding:2.22cqh 2.5cqh; }
.plate::before { content:""; position:absolute; top:-1px; left:4%; width:36%; height:2px;
  background:linear-gradient(90deg,var(--spark-stage-blue),var(--spark-stage-lilac),transparent); }
strong { display:block; font:600 2.22cqh/1.4 var(--spark-font); color:var(--spark-stage-blue);
  white-space:nowrap; text-overflow:ellipsis; overflow:hidden; margin-bottom:.45em; }
.copy { overflow:auto; overscroll-behavior:contain; scrollbar-width:thin; padding-right:2.78cqh;
  min-height:3.56em; max-height:54cqh; white-space:pre-wrap; overflow-wrap:anywhere; font:calc(2.667cqh * var(--preview-scale))/1.78 var(--spark-font); }
.translation { border-top:1px dashed currentColor; margin-top:.5em; }
i { position:absolute; width:14px; height:14px; border:2px solid white; border-radius:100%; transform:translate(-50%,-50%);
  box-shadow:0 0 0 2px var(--spark-stage-bg),inset 0 0 0 2px var(--spark-stage-bg); pointer-events:none; }
.notes { display:flex; align-items:center; justify-content:space-between; flex-wrap:wrap; gap:.3em; margin-top:.4em; }
button,summary { cursor:pointer; font:inherit; color:var(--spark-revision-mark); }
button { background:none; border:0; display:inline-flex; align-items:center; gap:.35em; padding:.4em; }
button[aria-pressed=true] { background:var(--spark-revision-wash); }
[role=status],.transcript { color:var(--spark-text); overflow-wrap:anywhere; }
.transcript { white-space:pre-wrap; }
</style>
