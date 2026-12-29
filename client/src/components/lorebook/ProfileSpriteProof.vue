<template>
  <section v-if="current" class="portraits">
    <button type="button" class="unfold" :aria-expanded="expanded" @click="expanded = !expanded">
      <Images :size="16" />
      <span>{{ t('imageUse.profileShots', { count: portraits.length }) }}</span>
      <ChevronDown :size="16" />
    </button>
    <template v-if="expanded">
      <div v-if="portraits.length > 1" class="strip" :aria-label="t('views.characters.sprite')" role="group">
        <button v-for="({ asset, key }, i) in portraits" :key="key" type="button" :aria-pressed="current.key === key"
          :aria-label="(asset.title || key) + ' · ' + (i + 1)" @click="picked = key">
          <img v-if="url(asset) && !failed.has(key)" :src="url(asset)" alt="" loading="lazy" @error="failed.add(key)" />
          <span v-else>{{ i + 1 }}</span>
        </button>
      </div>
      <div class="proof" :key="current.key">
        <figure>
          <img v-if="url(current.asset) && !failed.has(current.key)" :src="url(current.asset)" alt=""
            @error="failed.add(current.key)" />
          <span v-else>{{ t('shots.missing') }}</span>
          <figcaption>{{ current.asset.title || current.key }}
            <small v-if="current.asset === automatic?.asset">{{ t('imageUse.automatic') }}</small>
            <small v-else-if="current.asset.expression">{{ current.asset.expression }}</small>
          </figcaption>
        </figure>
        <div class="lines">
          <ScriptImageReferences :project="project" :asset="current.key" expanded />
        </div>
      </div>
    </template>
  </section>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue';
import { useI18n } from 'vue-i18n';
import { ChevronDown, Images } from '@lucide/vue';
import type { PresentationAsset } from '@/services/presentationService';
import { characterSpriteVersions, presentationAssetUrl, selectDefaultCharacterSprite } from '@/utils/playerPresentation';
import ScriptImageReferences from '../dlg-editor/ScriptImageReferences.vue';

const props = defineProps<{
  project: string;
  allowName?: boolean;
  character: { id: number|string; name: string };
  assets: Record<string, PresentationAsset>;
}>();
const { t } = useI18n();
const expanded = ref(false);
const picked = ref('');
const failed = ref(new Set<string>());
const portraits = computed(() => characterSpriteVersions(props.assets, props.character, props.allowName !== false));
const automatic = computed(() => selectDefaultCharacterSprite(props.assets, String(props.character.id)));
const current = computed(() => portraits.value.find(row => row.key === picked.value)
  ?? portraits.value.find(row => row.asset === automatic.value?.asset) ?? portraits.value[0]);
const url = (asset: PresentationAsset) => presentationAssetUrl(asset, '/api/presentation/' + encodeURIComponent(props.project) + '/assets');
</script>

<style scoped>
.portraits { min-width: 0; border-block: 1px solid var(--spark-border); color: var(--spark-text); }
button { color: var(--spark-revision-mark); cursor: pointer; font: inherit; }
.unfold { display: flex; align-items: center; width: 100%; padding: 10px 0; gap: 8px; }
.unfold svg:last-child { margin-inline-start: auto; }
.unfold[aria-expanded=true] svg:last-child { transform: rotate(180deg); }
.strip { display: flex; overflow-x: auto; gap: 10px; padding: 4px 3px 10px; }
.strip button { flex: 0 0 46px; height: 52px; overflow: hidden; border-radius: 5px; background: var(--spark-revision-wash); }
.strip button[aria-pressed=true] { outline: 1px solid currentColor; outline-offset: 2px; }
.strip img { width: 100%; height: 100%; object-fit: cover; object-position: top; }
.proof { display: grid; grid-template-columns: minmax(0, 32%) minmax(0, 1fr); gap: 14px; align-items: start;
  padding-block: 4px 12px; font-size: var(--spark-fs-sm); }
figure { margin: 0; padding: 6px; text-align: center; overflow-wrap: anywhere;
  background: radial-gradient(ellipse at 45% 56%, var(--spark-revision-wash), transparent 72%); }
figure img { max-height: 26dvh; width: 100%; object-fit: contain; }
figcaption small { display: block; color: var(--spark-revision-mark); }
.lines { max-height: 34dvh; overflow-y: auto; overscroll-behavior: contain; }
.lines :deep(details) { margin-top: 0; }
@media (max-width: 520px) {
  .proof { grid-template-columns: minmax(0, 1fr); gap: 4px; }
  figure { display: flex; align-items: center; gap: 12px; text-align: start; }
  figure img { width: 30%; max-height: 15dvh; }
}
@media (prefers-reduced-motion:no-preference) {
  .unfold svg { transition: transform .2s ease; }
  figure { animation: wash .25s ease-out; }
  @keyframes wash { from { opacity: .35; transform: translateY(3px); } }
}
</style>
