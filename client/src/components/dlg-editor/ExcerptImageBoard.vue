<template>
  <section class="board">
    <div class="actions">
      <button type="button" :aria-expanded="opened" @click="opened = !opened">
        <Images :size="16" /> {{ t('frameBoard.title') }} · {{ assets.length }}
      </button>
      <button v-if="canUndo" :disabled="busy" @click="undo"><Undo2 :size="15" />{{ t('frameBoard.undo') }}</button>
    </div>
    <template v-if="opened">
      <div class="strip">
        <button v-for="asset in assets" :key="asset.id" :aria-pressed="candidate === asset"
          :title="asset.title || asset.id" @click="selected = asset.id">
          <img :src="url(asset)" alt="" loading="lazy" @error="broken.add(asset.id)" />
          <span>{{ asset.title || asset.id }}</span>
        </button>
      </div>
      <template v-if="candidate && plan">
        <small>{{ t(`shots.${track}`) }} · {{ candidate.title || candidate.id }}</small>
        <p v-if="broken.has(candidate.id)" role="alert">{{ t('shots.missing') }}</p>
        <template v-else>
          <div class="wipe">
            <img v-if="original" :src="original" alt="" @error="failedOriginal = original" />
            <img :src="url(candidate)" :style="{ clipPath: 'inset(0 0 0 ' + split + '%)' }"
              :alt="candidate.title || candidate.id" @error="broken.add(candidate.id)" />
            <i v-if="original" :style="{ left: split + '%' }"><ChevronsLeftRight :size="18" /></i>
            <span v-show="original">{{ t('frameBoard.before') }}</span><span>{{ t('frameBoard.after') }}</span>
            <input v-if="original" type="range" v-model.number="split" :aria-label="t('frameBoard.compare')" />
          </div>
          <p v-if="missingOriginal">{{ t('shots.missing') }} · {{ missingOriginal }}</p>
          <div class="formats">
            <figure v-for="format in formats" :key="format">
              <div :class="format"><img :src="url(candidate)" alt="" /><i></i></div>
              <figcaption>{{ t(`frameBoard.${format}`) }}</figcaption>
            </figure>
          </div>
          <p>{{ t('frameBoard.crop') }}</p>
          <p v-if="hidden">{{ t('frameBoard.hidden') }}</p>
          <p v-else-if="overBudget">{{ t('frameBoard.full') }}</p>
          <template v-else>
            <p>{{ current === plan.end ? t('frameBoard.single', { line: current + 1 })
                : t('frameBoard.scope', { first: current + 1, last: plan.end + 1 }) }}
              {{ plan.restores ? t('frameBoard.restore') : '' }}
              {{ fork && plan.end === rows.length - 1 ? t('frameBoard.fork') : '' }}</p>
            <button class="apply" :disabled="busy || plan.before[track] === candidate.id" @click="apply">
              {{ t('frameBoard.apply') }}
            </button>
          </template>
        </template>
      </template>
      <slot />
    </template>
  </section>
</template>

<script setup lang="ts">
import { computed, ref, shallowRef, toRaw, watch } from 'vue';
import { ChevronsLeftRight, Images, Undo2 } from '@lucide/vue';
import { useI18n } from 'vue-i18n';
import { planExcerptImage, type ExcerptShot } from '@/services/excerptScene';
import type { PresentationAsset } from '@/services/presentationService';
import { presentationAssetUrl } from '@/utils/playerPresentation';

const props = defineProps<{
  rows: { id: number; text: string }[]; current: number; shots: ExcerptShot[];
  assets: PresentationAsset[]; base?: string; busy: boolean; fork: boolean;
}>();
const emit = defineEmits<{ change: [shots: ExcerptShot[]] }>();
const { t } = useI18n();
const formats = ['phone', 'stage', 'item'] as const;
const opened = ref(false);
const selected = ref('');
const split = ref(40);
const broken = ref(new Set<string>());
const failedOriginal = ref('');
const url = (asset: PresentationAsset) => presentationAssetUrl(asset, props.base);
const candidate = computed(() => selected.value
  ? props.assets.find(asset => asset.id === selected.value) : props.assets[0]);
const track = computed(() => candidate.value?.type === 'background' ? 'bg' : 'illustration');
const plan = computed(() => opened.value && candidate.value
  ? planExcerptImage(props.rows, props.shots, props.current, track.value, candidate.value.id) : undefined);
const overBudget = computed(() => {
  const shots = plan.value?.shots ?? [];
  return shots.length > 128 || shots.reduce((sum, item) => sum + [...item.caption].length, 0) > 32768;
});
const hidden = computed(() => track.value === 'bg' && !!plan.value?.after.illustration);
const priorId = computed(() => plan.value?.before.illustration ?? plan.value?.before.bg);
const original = computed(() => presentationAssetUrl(props.assets.find(a => a.id === priorId.value), props.base));
const missingOriginal = computed(() => (!original.value || failedOriginal.value === original.value) && priorId.value);
watch(original, value => { split.value = value ? 40 : 0; }, { immediate: true });
watch(() => props.assets, () => { broken.value.clear(); failedOriginal.value = ''; });

const last = shallowRef<{ previous: ExcerptShot[]; applied: ExcerptShot[] }>();
const canUndo = computed(() => last.value && toRaw(props.shots) === last.value.applied);
function apply() {
  if (!plan.value || props.busy || overBudget.value || hidden.value) return;
  last.value = { previous: props.shots, applied: plan.value.shots };
  emit('change', plan.value.shots);
}
function undo() {
  if (!canUndo.value || !last.value || props.busy) return;
  emit('change', last.value.previous);
  last.value = undefined;
}
defineExpose({ select(id: string) { selected.value = id; opened.value = true; } });
</script>

<style scoped>
.board { margin: 14px 0; }
.actions, .strip { display: flex; gap: 6px; }
.actions { flex-wrap: wrap; }
button { display: inline-flex; align-items: center; gap: 6px; padding: 7px; background: var(--spark-revision-paper);
  color: inherit; font: inherit; border: 1px solid var(--spark-revision-rule); border-radius: 6px; cursor: pointer; }
button:disabled { opacity: .5; cursor: default; }
button:enabled:hover, button:focus-visible, .wipe:focus-within { outline: 2px solid var(--spark-revision-mark); }
.strip { overflow: auto; padding: 8px 2px; }
.strip button { display: block; flex: 0 0 86px; min-width: 0; padding: 3px; }
.strip span { display: block; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.strip img { height: 46px; }
button[aria-pressed=true], .apply { background: var(--action-paper); color: var(--action-ink); border: 1px solid var(--action-edge); }
img { display: block; width: 100%; height: 100%; object-fit: cover; }
.wipe, figure div { position: relative; overflow: hidden; border-radius: 6px; background: var(--spark-stage-bg); }
.wipe { aspect-ratio: 16/9; margin: 6px 0; }
.wipe img, .wipe input { position: absolute; inset: 0; }
.wipe input { width: 100%; height: 100%; opacity: 0; margin: 0; cursor: ew-resize; }
.wipe i { position: absolute; top: 0; bottom: 0; border-left: 2px solid var(--spark-stage-text); }
.wipe i svg { position: absolute; top: 50%; left: -1px; transform: translate(-50%, -50%); border-radius: 50%;
  padding: 4px; background: var(--spark-stage-text); color: var(--spark-stage-bg); }
.wipe span { position: absolute; top: 6px; padding: 3px 7px; background: var(--spark-stage-bg); color: var(--spark-stage-text); font-size: 11px; }
.wipe span + span { right: 0; }
.apply { margin-inline-end: 6px; }
.formats { display: grid; grid-template-columns: 9fr 28.444fr 16fr; gap: 8px; }
figure { margin: 0; text-align: center; font-size: 11px; }
figure div { aspect-ratio: 1; }
.phone { aspect-ratio: 9/16; }
.stage { aspect-ratio: 16/9; }
figure i { position: absolute; inset: 10%; border: 1px dashed var(--spark-stage-text); box-shadow: 0 0 0 100px color-mix(in srgb,var(--spark-stage-bg) 32%,transparent); }
p { margin: 6px 0; }
</style>
