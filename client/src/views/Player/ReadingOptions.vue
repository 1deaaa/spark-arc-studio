<template>
  <div class="preferences" @click.stop>
    <button class="pin" :aria-label="t('playerReading.title')" :title="t('playerReading.title')" @click="panel?.showModal()">
      <Type :size="19" />
    </button>
    <dialog ref="panel" aria-labelledby="preferences-title" @click.self="panel?.close()">
      <section>
        <header>
          <h2 id="preferences-title">{{ t('playerReading.title') }}</h2>
          <button :aria-label="t('playtest.close')" @click="panel?.close()"><X :size="18"/></button>
        </header>
        <label class="size">
          <span>{{ t('playerReading.size') }} · {{ options.scale }}%</span>
          <input type="range" min="0" :max="sizes.length-1" :value="sizes.indexOf(options.scale)"
            :aria-valuetext="options.scale + '%'" @input="resize" />
        </label>
        <p class="sample" :style="{ fontSize: options.scale / 100 + 'rem' }">{{ sample || t('playerReading.example') }}</p>
        <label>{{ t('playerReading.contrast') }}<input type="checkbox" v-model="options.contrast" /></label>
        <label>{{ t(reduced ? 'playerReading.system' : 'playerReading.motion') }}
          <input type="checkbox" :checked="reduced || options.still" :disabled="reduced" @change="options.still = !options.still" />
        </label>
        <template v-if="!reduced && !options.still">
          <label>{{ t('playerReading.instant') }}
            <input type="checkbox" :checked="reduced || options.still || options.instant" :disabled="reduced || options.still"
              @change="options.instant = !options.instant" />
          </label>
        </template>
        <small>{{ t('playerReading.keys') }}</small>
      </section>
    </dialog>
  </div>
</template>

<script setup lang="ts">
import { ref } from 'vue';
import { useI18n } from 'vue-i18n';
import { Type, X } from '@lucide/vue';
import { sizes, type ReadingOptions } from '@/composables/useReadingOptions';

defineProps<{ reduced: boolean; sample: string }>();
const options = defineModel<ReadingOptions>({ required: true });
const { t } = useI18n();
const panel = ref<HTMLDialogElement>();
function resize(event: Event) {
  options.value.scale = sizes[(event.target as HTMLInputElement).valueAsNumber];
}
</script>

<style scoped>
.preferences { position: absolute; z-index: 1080; top: calc(16px + var(--sat, 0px)); right: 68px; }
button { color: inherit; cursor: pointer; width: 44px; height: 44px; display: grid; place-items: center; }
.pin { border-radius: 50%; background: var(--dialogue-bg); border: 1px solid var(--rule); }
.preferences, dialog { --rule: color-mix(in srgb, var(--text-color) 18%, transparent); }
dialog {
  padding: 0; margin: auto; width: min(360px,92vw); max-height: 86dvh;
  overflow: auto; border: 1px solid var(--rule); border-radius: 16px;
  font: 16px/1.7 var(--font-main); color: var(--text-color);
  background: linear-gradient(140deg,var(--accent-glow),transparent 45%),var(--bg-color);
}
section { padding: 16px 22px 24px; }
dialog::backdrop { background: rgb(4 7 15 / 65%); backdrop-filter: blur(3px); }
header,label { display: flex; align-items: center; justify-content: space-between; min-height: 44px; gap: 10px; }
label { cursor: pointer; border-top: 1px solid var(--rule); }
.size { flex-wrap: wrap; }
h2 { font-weight: 500; font-size: 21px; margin: 0; }
input { accent-color: var(--accent-color); }
input[type=checkbox] { width: 18px; height: 18px; }
input[type=range] { min-width: 72px; flex: 1; }
.sample { text-wrap: pretty; overflow-wrap: anywhere; padding: 10px; background: var(--dialogue-bg); margin: 4px 0 16px; }
small { display: block; margin-top: 12px; font-size: 13px; }
</style>
