<template>
  <ui-modal show :mask-closable="false" @update:show="emit('cancel')">
    <ui-card class="rename" role="dialog" aria-modal="true" :title="t('sceneRename.title')">
      <p>{{ plan.index + 1 }}. {{ plan.original }}</p>
      <ui-input v-model:value="draft" :placeholder="t('sceneRename.name')" autofocus />
      <p>{{ t('sceneRename.references', { count: plan.jumps.length }) }}</p>
      <SceneReferences v-if="project" :project="project" :scene="plan.original" />
      <p v-if="plan.ambiguous">{{ t('sceneRename.ambiguous') }}</p>
      <ol>
        <li v-for="(jump, i) in plan.jumps" :key="i">
          <small>{{ jump.trail.join(' › ') }}</small>
          <div>{{ jump.node.txt }}</div>
          <ui-radio-group v-if="plan.ambiguous" v-model:value="move[i]" :name="'jump-' + i">
            <ui-radio :value="false">{{ t('sceneRename.keep') }}</ui-radio>
            <ui-radio :value="true">{{ t('sceneRename.move') }}</ui-radio>
          </ui-radio-group>
        </li>
      </ol>
      <ui-text v-if="problem && name !== plan.original" type="error">{{ t(`sceneRename.${problem}`) }}</ui-text>
      <template #footer>
        <ui-space justify="end">
          <ui-button @click="emit('cancel')">{{ t('sceneRename.cancel') }}</ui-button>
          <ui-button type="primary" :disabled="!!problem || incomplete" @click="emit('apply', name, move)">
            {{ t('sceneRename.apply') }}
          </ui-button>
        </ui-space>
      </template>
    </ui-card>
  </ui-modal>
</template>

<script setup lang="ts">
import SceneReferences from './SceneReferences.vue';
import { computed, ref } from 'vue';
import { UiModal, UiCard, UiInput, UiRadio, UiRadioGroup, UiButton, UiSpace, UiText } from '@/components/controls';
import { useI18n } from 'vue-i18n';
import { renameProblem, type RenamePlan } from '@/services/sceneRename';
import type { ArcScene } from '@/services/arcParser';

const props = defineProps<{ plan: RenamePlan; scenes: ArcScene[]; project?: string }>();
const emit = defineEmits<{ cancel: []; apply: [name: string, move: boolean[]] }>();
const { t } = useI18n();
const draft = ref(props.plan.original);
const name = computed(() => draft.value.trim());
const move = ref<boolean[]>([]);
const incomplete = computed(() => props.plan.ambiguous &&
  props.plan.jumps.some((_, index) => typeof move.value[index] !== 'boolean'));
const problem = computed(() => renameProblem(props.scenes, props.plan, name.value));
</script>

<style scoped>
.rename { width: min(94vw, 560px); max-height: 88dvh; overflow: auto; overflow-wrap: anywhere; }
li { margin-bottom: 12px; }
small { opacity: .8; }
</style>
