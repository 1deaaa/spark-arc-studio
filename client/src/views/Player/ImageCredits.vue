<template>
  <details v-if="text" class="image-credits" @click.stop>
    <summary>{{ t('imageCheck.readerTitle') }}</summary>
    <div>{{ text }}</div>
  </details>
</template>

<script setup lang="ts">
import {useI18n} from 'vue-i18n';
defineProps<{text:string}>();
const {t}=useI18n();
</script>

<style scoped>
.image-credits { max-width:min(74vw,32rem); margin:1em auto; font:inherit; line-height:1.8; }
summary { cursor:pointer; letter-spacing:.08em; }
.image-credits div { max-height:24dvh; overflow:auto; overscroll-behavior:contain; white-space:pre-wrap;
  overflow-wrap:anywhere; padding:.7em; border-block:1px solid color-mix(in srgb,currentColor 20%,transparent); }
</style>
