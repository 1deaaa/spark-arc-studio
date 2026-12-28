<template>
  <transition name="fade">
    <div
      v-if="visible"
      ref="overlayRef"
      class="loading-overlay"
      :class="overlayClass"
      tabindex="0"
      :aria-label="t('loadingArt.busy')"
      aria-busy="true"
      aria-live="polite"
    >
      <div class="loading-content">
        <SparkLoaderAnimation class="loading-art" />
        
        <div v-if="text" class="loading-text">{{ text }}</div>

        <div v-if="statsEnabled && statsText" class="progress-info">{{ statsText }}</div>
        
        <div v-if="progress && progress !== text && (!statsEnabled || progress !== statsText)" class="progress-info">{{ progress }}</div>
        
        <ui-button
          v-if="canCancel" 
          size="small" 
          secondary 
          round 
          class="cancel-btn"
          @click="handleCancel"
        >
          {{ t('loadingArt.cancel') }}
        </ui-button>
      </div>
    </div>
  </transition>
</template>

<script setup lang="ts">
import SparkLoaderAnimation from './SparkLoaderAnimation.vue';
import { ref, computed, onMounted, onBeforeUnmount, watch } from 'vue';
import { useI18n } from 'vue-i18n';
import { UiButton } from '@/components/controls';
import bus from '@/eventBus';

const { t } = useI18n();
const visible = ref(false);
const overlayRef = ref<HTMLElement>();
const props = defineProps({
  scope: { type: String, default: '' },
  active: { type: Boolean, default: true },
  target: { type: String, default: '' },
  variant: { type: String, default: 'full' }
});

const overlayClass = computed(() => ({
  'loading-overlay--card': props.variant === 'card',
}));

const message = ref<string | null>('');
const text = computed(() => message.value ?? t('loadingArt.creating'));
const progress = ref('');
const canCancel = ref(false);
const statsEnabled = ref(false);
const statsLabel = ref('');
const stats = ref({ count: 0, speed: 0 });
const statsText = computed(() => statsLabel.value || t('loadingArt.stats', stats.value));

function onGlobalLoading(p) {
  if (!props.active) return;
  if (typeof p === 'boolean') {
    visible.value = p;
    message.value = '';
    progress.value = '';
    canCancel.value = false;
    statsEnabled.value = false;
    statsLabel.value = '';
  } else {
    if (props.scope && p?.scope && p.scope !== props.scope) return;
    const payloadTarget = (p?.target || '').toString().trim();
    const localTarget = (props.target || '').toString().trim();

    if (payloadTarget && localTarget && payloadTarget !== localTarget) return;
    if (!payloadTarget && localTarget && p?.show) {
      return;
    }

    visible.value = !!p?.show;
    message.value = p?.text || null;
    progress.value = p?.progress || '';
    canCancel.value = !!p?.canCancel;
    const secondaryText = String(p?.secondaryText || p?.statsLabel || '').trim();
    statsEnabled.value = Boolean(p?.secondaryVisible ?? p?.statsEnabled ?? secondaryText);
    statsLabel.value = secondaryText;
    stats.value = { count: Number(p?.statsChars || 0), speed: Number(p?.statsSpeed || 0) };
  }
}

// 只在进入遮罩时转移焦点，不打断用户用键盘操作取消按钮。
watch(visible, shown => {
  if (shown) overlayRef.value?.focus({ preventScroll: true });
}, { flush: 'post' });

function handleCancel() {
  bus.emit('cancel-loading', {
    scope: props.scope,
    target: props.target,
    reason: 'user_cancelled',
  });
}

onMounted(() => {
  bus.on('global-loading', onGlobalLoading);
});

onBeforeUnmount(() => {
  bus.off('global-loading', onGlobalLoading);
});
</script>

<style scoped src="./GlobalLoading.scoped.css"></style>
