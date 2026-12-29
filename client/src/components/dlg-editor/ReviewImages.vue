<template>
  <div v-if="swap">
    <div class="review-images">
      <figure v-for="image in [swap.before, swap.after]" :key="image.id">
        <img loading="lazy" :alt="image.title" :src="presentationAssetUrl(image, base) + '?v=' + swap.fingerprint" />
        <figcaption>{{ image.title }}</figcaption>
      </figure>
    </div>
    <p>{{ t('reviewDesk.imageLines', { count: impact.lines, total: swap.affected_count }) }}</p>
    <small>{{ swap.affected_lines.join(' · ') }}{{ swap.affected_lines.length < swap.affected_count ? ' …' : '' }}</small>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue';
import { useI18n } from 'vue-i18n';
import type { ChangeItem } from '@/services/changes';
import { presentationAssetUrl } from '@/utils/playerPresentation';

const props = defineProps<{ project: string; impact: NonNullable<ChangeItem['impact']> }>();
const { t } = useI18n();
const swap = computed(() => props.impact.image_swap);
const base = computed(() => '/api/presentation/' + encodeURIComponent(props.project) + '/assets');
</script>

<style scoped>
.review-images { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 1.4rem; }
.review-images figure { position: relative; margin: 0; text-align: center; overflow-wrap: anywhere; }
.review-images figure:first-child::after { content: '→'; position: absolute; left: calc(100% + .15rem); top: 36%; }
.review-images img { width: 100%; height: clamp(6rem, 18vw, 12rem); object-fit: contain; }
</style>
