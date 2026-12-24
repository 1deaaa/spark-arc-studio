<script setup lang="ts">
import { useI18n } from 'vue-i18n';

import { provide, watch, nextTick } from 'vue';
import { Dialog, DialogContent, DialogTitle } from '@/components/ui/dialog';
import { UiButton } from './actions';
defineOptions({ inheritAttrs: false });
const { t } = useI18n();
const p = withDefaults(
  defineProps<{
    show?: boolean;
    title?: string;
    preset?: string;
    closable?: boolean;
    maskClosable?: boolean;
    closeOnEsc?: boolean;
    autoFocus?: boolean;
    positiveText?: string;
    negativeText?: string;
    drawer?: boolean;
    placement?: string;
    width?: any;
    height?: any;
    maxHeight?: any;
  }>(),
  { closable: true, maskClosable: true, closeOnEsc: true, autoFocus: true, placement: 'right' },
);
const emit = defineEmits([
  'update:show',
  'after-enter',
  'after-leave',
  'positive-click',
  'negative-click',
  'mask-click',
]);
function close() {
  emit('mask-click');
  emit('update:show', false);
}
provide('dismissSheet', close);
const px = (v: any) => (v != null && Number.isFinite(+v) ? v + 'px' : v);
watch(
  () => p.show,
  async (v) => {
    await nextTick();
    if (v) emit('after-enter');
    else emit('after-leave');
  },
  { immediate: p.show },
);
</script>
<template>
  <Dialog :open="!!show" @update:open="!$event && close()">
    <DialogContent
      v-bind="$attrs"
      :show-close-button="!drawer && !!preset && closable"
      :aria-describedby="undefined"
      :class="[
        'ui-modal',
        drawer
          ? 'ui-drawer at-' + placement + ' ui-drawer--' + placement + '-placement'
          : preset
            ? 'ui-' + preset
            : 'ui-bare',
      ]"
      :style="drawer ? { width: px(width), height: px(height), maxHeight: px(maxHeight) } : {}"
      @interact-outside="!maskClosable && $event.preventDefault()"
      @escape-key-down="!closeOnEsc && $event.preventDefault()"
      @open-auto-focus="!autoFocus && $event.preventDefault()"
    >
      <DialogTitle :class="!title && !$slots.header ? 'sr-only' : 'ui-title'"
        ><slot name="header">{{ title || t('common.input') }}</slot></DialogTitle
      >
      <slot />
      <slot name="footer" />
      <div v-if="$slots.action || positiveText || negativeText" class="ui-actions">
        <slot name="action">
          <UiButton v-if="negativeText" @click="emit('negative-click', $event)">{{ negativeText }}</UiButton>
          <UiButton v-if="positiveText" type="primary" @click="emit('positive-click', $event)">{{
            positiveText
          }}</UiButton>
        </slot>
      </div>
    </DialogContent>
  </Dialog>
</template>
