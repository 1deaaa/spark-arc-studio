<template>
  <div class="mobile-expandable-textarea">
    <div class="relative-input-container">
      <ui-input
        :value="value"
        :aria-label="title"
        type="textarea"
        :autosize="autosize"
        :placeholder="placeholder"
        :class="['custom-textarea', customClass]"
        :maxlength="maxlength"
        :show-count="showCount"
        @update:value="emit('update:value', $event)"
      />

      <ui-button
        class="expand-btn"
        quaternary
        circle
        size="small"
        :aria-label="title"
        @click="showEditor = true"
      >
        <ui-icon :component="Maximize2" />
      </ui-button>
    </div>

    <!-- 弹窗部分 -->
    <MobileTextEditor
      v-model:show="showEditor"
      :title="title"
      :placeholder="placeholder"
      :value="value"
      @update:value="emit('update:value', $event)"
    />
  </div>
</template>

<script setup lang="ts">
import { ref } from 'vue';
import { UiInput, UiButton, UiIcon } from '@/components/controls';
import { Maximize2 } from '@lucide/vue';
import MobileTextEditor from './MobileTextEditor.vue';

defineProps({
  value: { type: String, default: '' },
  title: { type: String, default: '大文本编辑' }, // 抽屉头部标题
  placeholder: { type: String, default: '请输入内容...' },
  autosize: { type: [Boolean, Object], default: () => ({ minRows: 2, maxRows: 6 }) },
  customClass: { type: String, default: '' }, // 供外部挂自定义类名如 desc-input
  maxlength: { type: Number, default: undefined },
  showCount: { type: Boolean, default: false },
});

const emit = defineEmits(['update:value']);

const showEditor = ref(false);
</script>

<style scoped>
.mobile-expandable-textarea {
  width: 100%;
}

.relative-input-container {
  position: relative;
  width: 100%;
}

.expand-btn {
  position: absolute;
  right: 8px;
  bottom: 8px;
  z-index: 2;
  color: var(--spark-primary);
  background: transparent;
}
.custom-textarea {
  padding-right: 44px;
}
.custom-textarea :deep(textarea) {
  resize: none;
}
</style>
