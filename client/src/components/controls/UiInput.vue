<script setup lang="ts">
import { useI18n } from 'vue-i18n';

import { ref, computed, onMounted } from 'vue';
import { Eye, EyeOff, X } from '@lucide/vue';
import { Input } from '@/components/ui/input';
import { Textarea } from '@/components/ui/textarea';
defineOptions({ inheritAttrs: false });
const { t } = useI18n();
const props = defineProps<{
  value?: string | number | null;
  type?: string;
  placeholder?: string;
  clearable?: boolean;
  disabled?: boolean;
  readonly?: boolean;
  showPasswordOn?: string;
  showCount?: boolean;
  rows?: string | number;
  maxlength?: number | string;
  autosize?: boolean | { minRows?: number; maxRows?: number };
  inputProps?: Record<string, unknown>;
  size?: string;
  status?: string;
  autofocus?: boolean;
}>();
const emit = defineEmits(['update:value', 'input', 'clear', 'blur', 'focus']);
const host = ref<HTMLElement>(),
  reveal = ref(false);
const field = () => host.value?.querySelector<HTMLInputElement | HTMLTextAreaElement>('input,textarea');
const focus = () => field()?.focus();
defineExpose({ focus, blur: () => field()?.blur(), select: () => field()?.select() });
onMounted(() => {
  if (props.autofocus) focus();
});
const limits = computed(() => (typeof props.autosize === 'object' ? props.autosize : {}));
function change(value: string | number) {
  if (value !== props.value) {
    emit('update:value', value);
    emit('input', value);
  }
}
</script>
<template>
  <div ref="host" class="ui-input" :data-status="status" :class="$attrs.class" :style="$attrs.style as any">
    <slot name="prefix" />
    <component
      :is="type === 'textarea' ? Textarea : Input"
      v-bind="{ ...$attrs, class: undefined, style: undefined, ...inputProps }"
      :type="type === 'textarea' ? undefined : reveal ? 'text' : type"
      :model-value="value ?? ''"
      :disabled="disabled"
      :readonly="readonly"
      :placeholder="placeholder"
      :maxlength="maxlength"
      :rows="limits.minRows || rows || 3"
      :style="
        autosize
          ? {
              fieldSizing: 'content',
              minHeight: (limits.minRows || 1) + 'lh',
              maxHeight: limits.maxRows ? limits.maxRows + 'lh' : undefined,
            }
          : {}
      "
      @update:model-value="change"
      @blur="emit('blur', $event)"
      @focus="emit('focus', $event)"
    />
    <small v-if="showCount"
      >{{ String(value ?? '').length }}<template v-if="maxlength"> / {{ maxlength }}</template></small
    >
    <button
      v-if="clearable && value && !disabled && !readonly"
      type="button"
      :aria-label="t('common.delete')"
      @click="
        change('');
        emit('clear');
        focus();
      "
    >
      <X :size="15" />
    </button>
    <button
      v-if="showPasswordOn"
      type="button"
      :aria-label="t('paper.reveal')"
      :aria-pressed="reveal"
      @click="reveal = !reveal"
    >
      <component :is="reveal ? EyeOff : Eye" :size="16" />
    </button>
    <slot name="suffix" />
  </div>
</template>
