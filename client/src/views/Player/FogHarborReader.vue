<script setup lang="ts">
import { ref } from 'vue';
import { license, title } from '@/examples/fog-harbor/manifest.json';
import { background } from '@/examples/fog-harbor/playback';
import FogHarborStage from './FogHarborStage.vue';

const steps = ref<(number | null)[]>([]);
</script>

<template>
  <main class="harbor" :style="background ? { backgroundImage: `url('${background}')` } : undefined">
    <header><slot name="navigation" /><small>{{ title }} · SparkArc · {{ license }}</small></header>
    <FogHarborStage v-model:steps="steps" @advance="choice => steps.push(choice)" />
  </main>
</template>

<style scoped src="./fogHarbor.css"></style>
