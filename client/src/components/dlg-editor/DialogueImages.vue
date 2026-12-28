<template>
  <section v-if="images.length" class="images">
    <small>{{ t('imageUse.scripts') }}</small>
    <ScriptImageReferences v-for="image in images" :key="JSON.stringify([project,image.track,image.id])"
      :project="project" :asset="image.id">
      <span class="label">
        <img v-if="image.url && !broken.has(image.url)" :src="image.url" alt="" loading="lazy"
          :class="{ portrait:image.track === 'sprite' }" @error="broken.add(image.url)"/>
        <span v-else>{{ t('shots.missing') }}</span>
        <span>{{ t(image.automatic ? 'imageUse.automatic' : 'shots.'+image.track) }} · {{ image.name }}</span>
      </span>
    </ScriptImageReferences>
  </section>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue';
import { useI18n } from 'vue-i18n';
import { isHiddenImage } from '@/services/dialogueCues';
import type { ArcDialogueNode } from '@/services/arcParser';
import type { PresentationAsset } from '@/services/presentationService';
import { shotTracks, type ShotKey } from '@/services/excerptScene';
import { indexPresentationAssets, isCssColorValue, presentationAssetUrl, resolveDefaultCharacterSprite } from '@/utils/playerPresentation';
import ScriptImageReferences from './ScriptImageReferences.vue';

const props = defineProps<{
  node:ArcDialogueNode; project:string; characters:Record<string,string>; assets:Record<string,PresentationAsset>;
}>();
const { t } = useI18n();
const broken = ref(new Set<string>());
const resolve = computed(() => indexPresentationAssets(props.assets));
const images = computed(() => {
  const cue = props.node.show ?? props.node.presentation ?? {};
  const base = '/api/presentation/' + encodeURIComponent(props.project) + '/assets';
  return (Object.keys(shotTracks) as ShotKey[]).flatMap(track => {
    const automatic = track === 'sprite' && cue.sprite === undefined;
    const value = automatic ? resolveDefaultCharacterSprite(props.node, props.characters, props.assets)?.id : cue[track];
    const id = (Array.isArray(value) ? value[0] : value)?.trim();
    if (!id || (track === 'bg' ? isCssColorValue(id) : isHiddenImage(id))) return [];
    const asset = resolve.value(id, shotTracks[track]);
    if (!asset) return [];
    return [{ track, id, automatic, name:asset.title || id, url:presentationAssetUrl(asset, base) }];
  });
});
</script>

<style scoped>
.images { min-width:0; padding:.55em .7em; background:linear-gradient(105deg,var(--spark-revision-wash),transparent); }
.images small { color:var(--spark-text-muted); }
.images details { margin:0; }
.label { display:inline-flex; vertical-align:middle; align-items:center; gap:.6em; max-width:calc(100% - 1.5em); }
img { width:3.25em; height:2.25em; object-fit:cover; border-radius:4px 8px 5px 7px; }
.portrait { object-position:center 18%; }
</style>
