<template>
  <span class="app-brand" :class="{ 'is-icon-only': !showText }">
    <span class="app-brand__icon" role="img" :aria-label="altText" :style="iconStyle"></span>
    <span v-if="showText" class="app-brand__text">{{ displayText }}</span>
  </span>
</template>

<script setup lang="ts">
import { computed } from 'vue';
import { useI18n } from 'vue-i18n';
const { locale } = useI18n();

const props = withDefaults(defineProps<{
  size?: number | string;
  text?: string;
  showText?: boolean;
  alt?: string;
}>(), {
  size: 24,
  text: undefined, // 改为 undefined，由 computed 动态决定
  showText: true,
  alt: undefined,
});

const normalizedSize = computed(() => {
  return typeof props.size === 'number' ? `${props.size}px` : props.size;
});

const iconStyle = computed(() => ({
  width: normalizedSize.value,
  height: normalizedSize.value,
}));

// 动态品牌文本：中文模式显示"引火AI"，其他语言显示"SparkArc"
const displayText = computed(() => {
  if (props.text !== undefined) return props.text;
  const lang = locale.value.toLowerCase();
  return lang.startsWith('zh') ? '引火AI' : 'SparkArc';
});

const altText = computed(() => props.alt || displayText.value);
</script>

<style scoped>
.app-brand {
  display: inline-flex;
  align-items: center;
  gap: 0.55rem;
  min-width: 0;
  vertical-align: middle;
  color: inherit;
}

.app-brand.is-icon-only {
  gap: 0;
}

.app-brand__icon {
  display: block;
  flex-shrink: 0;
  object-fit: contain;
}

.app-brand__text {
  min-width: 0;
  color: inherit;
  font: inherit;
  font-weight: inherit;
  letter-spacing: inherit;
  line-height: inherit;
  white-space: nowrap;
}
.app-brand__icon{mask:center/contain no-repeat url('@/assets/quill.svg');background:url("@/assets/fibres.svg"),linear-gradient(150deg,var(--spark-primary),var(--ink) 66%,var(--spark-primary));background-blend-mode:soft-light;filter:none;display:inline-block}
</style>
