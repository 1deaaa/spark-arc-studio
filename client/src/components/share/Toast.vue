<template>
  <Transition name="toast-fade">
  <div v-if="visible" class="toast" :class="type">{{ message }}</div>
  </Transition>
</template>

<script setup lang="ts">
import { ref } from 'vue';

const visible = ref(false);
const message = ref('');
const type = ref('info');
let t;

function show(msg, tpe = 'info', duration = 1800) {
  clearTimeout(t);
  message.value = msg;
  type.value = tpe;
  visible.value = true;
  t = setTimeout(() => (visible.value = false), duration);
}

defineExpose({ show });
</script>

<style scoped>
.toast { 
  position: fixed; 
  right: 16px; 
  bottom: calc(22px + var(--mobile-bottom-nav-height,0px) + var(--sab,0px));
  padding: 10px 14px; 
  border-radius: var(--spark-radius); 
  background:var(--paper);border:1px solid var(--rule);box-shadow:0 8px 28px #1017291a;max-width:min(560px,88vw);overflow-wrap:anywhere;

  z-index: 15100;
  font-weight: 500;
}
.toast.info { color: var(--spark-primary); }
.toast.success { color: var(--spark-success); }
.toast.error { color: var(--spark-danger); }

.toast-fade-enter-active,
.toast-fade-leave-active {
  transition: all 0.3s ease;
}
.toast-fade-enter-from,
.toast-fade-leave-to {
  opacity: 0;
  transform: translate(20px, 20px);
}
</style>
