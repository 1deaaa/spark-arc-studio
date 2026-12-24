<template>
  <div
    class="spark-seg"
    :class="[`spark-seg--${size ?? 'medium'}`, { 'spark-seg--block': block }]"
    role="group"
  >
    <button
      v-for="(opt, i) in options"
      :key="opt.value"
      class="spark-seg__item"
      :aria-pressed="modelValue === opt.value"
      :class="{
        'is-active': modelValue === opt.value,
        'is-first': i === 0,
        'is-last': i === options.length - 1,
      }"
      type="button"
      @click="select(opt.value)"
    >
      <span class="spark-seg__label">{{ opt.label }}</span>
    </button>
  </div>
</template>

<script setup lang="ts" generic="T extends string">
interface SegmentOption {
  value: T;
  label: string;
}

const props = defineProps<{
  modelValue: T;
  options: SegmentOption[];
  size?: 'tiny' | 'small' | 'medium';
  block?: boolean;
}>();

const emit = defineEmits<{
  (e: 'update:modelValue', value: T): void;
}>();

function select(value: T) {
  emit('update:modelValue', value);
}
</script>

<style scoped>
.spark-seg {
  display: inline-flex;
  align-items: stretch;
  flex-wrap: wrap;
  gap: 2px 6px;
  max-width: 100%;
  font-size: 15px;
}
.spark-seg--block {
  display: flex;
  width: 100%;
}
.spark-seg--block .spark-seg__item {
  flex: 1;
}
.spark-seg__item {
  position: relative;
  color: var(--spark-text-muted);
  min-width: 0;
  padding: 6px 11px;
  border-radius: 5px;
  line-height: 1.55;
  text-align: center;
  transition:
    color 0.24s,
    background 0.24s;
}
.spark-seg--tiny {
  font-size: 13px;
}
.spark-seg--small {
  font-size: 14px;
}
.spark-seg--tiny .spark-seg__item,
.spark-seg--small .spark-seg__item {
  padding: 5px 8px;
}
.spark-seg__item:is(:hover, .is-active) {
  color: var(--action-ink);
  background: linear-gradient(100deg, transparent, var(--soft), transparent);
}
.spark-seg__item:after {
  content: '';
  position: absolute;
  bottom: 0;
  left: 10%;
  width: 80%;
  height: 3px;
  background: currentColor;
  clip-path: polygon(0 72%, 31% 12%, 70% 30%, 100% 92%, 64% 65%, 12% 100%);
  transform: scaleX(0);
  transform-origin: left;
  transition: transform 0.3s var(--ease-paper);
}
.spark-seg__item.is-active:after {
  transform: scaleX(1);
}
.spark-seg__label {
  overflow-wrap: anywhere;
  text-wrap: balance;
}
</style>
