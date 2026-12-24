<template>
  <nav class="activity-bar" :class="{ compact }" :aria-label="t('paper.tools')">
    <button
      class="rail-toggle"
      type="button"
      :aria-label="t(compact ? 'paper.expand' : 'paper.collapse')"
      @click="compact = !compact"
    >
      <PanelLeft :size="17" /><span v-if="!compact">{{ t('paper.tools') }}</span>
    </button>
    <TransitionGroup tag="div" class="rail-items" name="rail">
      <button
        v-for="item in sortedItems"
        :key="item.id"
        type="button"
        class="activity-item"
        :data-view="item.view"
        :aria-label="item.title"
        :title="compact ? item.title : undefined"
        :aria-current="viewStore.currentView === item.view ? 'page' : undefined"
        :class="{ active: viewStore.currentView === item.view, dragging: draggingId === item.id }"
        @click="viewStore.setView(item.view)"
        draggable="true"
        @dragstart="onDragStart($event, item)"
        @dragenter.prevent="onDragEnter(item)"
        @dragover.prevent
        @dragend="onDragEnd"
      >
        <PaperMotif :name="item.view" /><span>{{ item.title }}</span>
      </button>
    </TransitionGroup>
    <MistHills class="mist" />
    <div class="rail-meta">
      <button
        v-for="entry in utilities"
        :key="entry.id"
        class="activity-item"
        :data-view="entry.id"
        :aria-label="entry.title"
        :title="compact ? entry.title : undefined"
        :aria-current="viewStore.currentView === entry.id ? 'page' : undefined"
        :class="{ active: viewStore.currentView === entry.id }"
        @click="viewStore.setView(entry.id)"
      >
        <PaperMotif :name="entry.id" /><span>{{ entry.title }}</span>
      </button>
    </div>
  </nav>
</template>
<script setup lang="ts">
import PaperMotif from '@/components/share/PaperMotif.vue';
import MistHills from '@/components/share/MistHills.vue';
import { ref, computed, watch } from 'vue';
import { PanelLeft } from '@lucide/vue';
import { useI18n } from 'vue-i18n';
import { useViewStore, type AppViewKey } from '../../stores/viewStore';

type ActivityItem = {
  id: string;
  view: AppViewKey;
  title: string;
};

defineProps({});

const viewStore = useViewStore();
const { t, locale } = useI18n();

defineEmits(['open-settings']);

// 统一图标配置 - 双端共用
function buildDefaultItems(): ActivityItem[] {
  return [
    { id: 'chat', view: 'chat', title: t('activityBar.chat') },
    { id: 'world', view: 'world', title: t('activityBar.world') },
    { id: 'characters', view: 'characters', title: t('activityBar.characters') },
    { id: 'synopsis', view: 'synopsis', title: t('activityBar.synopsis') },
    { id: 'structure', view: 'structure', title: t('activityBar.structure') },
    { id: 'production', view: 'production', title: t('activityBar.production') },
    { id: 'blueprint', view: 'blueprint', title: t('activityBar.blueprint') },
    { id: 'style', view: 'style', title: t('activityBar.style') },
    { id: 'engine', view: 'engine', title: t('activityBar.engine') },
  ];
}

const compact = ref(localStorage.getItem('paperRail') === '1');
watch(compact, (value) => localStorage.setItem('paperRail', value ? '1' : '0'));
const utilities = computed(
  () =>
    [
      { id: 'dashboard', title: t('activityBar.dashboard') },
      { id: 'settings', title: t('activityBar.settings') },
    ] as const,
);
const items = ref<ActivityItem[]>(loadInitialItems());
const draggingId = ref<string | null>(null);

function loadInitialItems(): ActivityItem[] {
  const defaultItems = buildDefaultItems();
  try {
    const savedOrder = localStorage.getItem('activityBarOrder');
    if (savedOrder) {
      const orderIds = JSON.parse(savedOrder) as string[];
      // Sort items based on saved order, append any new items at the end
      const ordered: ActivityItem[] = [];
      const remaining: ActivityItem[] = [...defaultItems];

      orderIds.forEach((id) => {
        const idx = remaining.findIndex((item) => item.id === id);
        if (idx !== -1) {
          ordered.push(remaining[idx]);
          remaining.splice(idx, 1);
        }
      });

      return [...ordered, ...remaining];
    }
  } catch (e: unknown) {
    console.error('Failed to load activity bar order', e);
  }
  return [...defaultItems];
}

function refreshItemTitles(): void {
  const latest = buildDefaultItems();
  const titleMap = new Map(latest.map((item) => [item.id, item.title]));
  items.value = items.value.map((item) => ({
    ...item,
    title: titleMap.get(item.id) || item.title,
  }));
}

const sortedItems = computed(() => items.value);

// Drag and Drop Logic
let lastSwapTime = 0;
let lastSwappedId: string | null = null;

function onDragStart(event: DragEvent, item: ActivityItem) {
  draggingId.value = item.id;
  if (event.dataTransfer) {
    event.dataTransfer.effectAllowed = 'move';
  }
}

function onDragEnter(targetItem: ActivityItem) {
  if (!draggingId.value || draggingId.value === targetItem.id) return;

  // Prevent flickering: Don't swap with the same item we just swapped with immediately
  // This prevents the item animating under the cursor from triggering a reverse swap
  if (targetItem.id === lastSwappedId && Date.now() - lastSwapTime < 300) {
    return;
  }

  const sourceIndex = items.value.findIndex((i) => i.id === draggingId.value);
  const targetIndex = items.value.findIndex((i) => i.id === targetItem.id);

  if (sourceIndex !== -1 && targetIndex !== -1) {
    const newItems = [...items.value];
    const [movedItem] = newItems.splice(sourceIndex, 1);
    newItems.splice(targetIndex, 0, movedItem);
    items.value = newItems;

    lastSwapTime = Date.now();
    lastSwappedId = targetItem.id;
  }
}

function onDragEnd() {
  draggingId.value = null;
  localStorage.setItem('activityBarOrder', JSON.stringify(items.value.map((i) => i.id)));
}

watch(locale, () => {
  refreshItemTitles();
});
</script>

<style scoped>
.activity-bar {
  flex: none;
  position: relative;
  isolation: isolate;
  display: flex;
  flex-direction: column;
  width: clamp(181px, 14.6vw, 235px);
  padding: 16px 0 11px;
  overflow-y: auto;
  overflow-x: hidden;
  background:
    linear-gradient(173deg, var(--paper) 2%, transparent 36%, var(--paper) 66%, transparent),
    linear-gradient(92deg, color-mix(in oklab, var(--wash) 41%, var(--paper)), var(--paper) 80%, var(--soft));
  border-right: 1px solid var(--spark-border);
  transition: width 0.32s var(--ease-paper);
}
.activity-bar button {
  position: relative;
  isolation: isolate;
  display: flex;
  align-items: center;
  gap: 14px;
  width: 100%;
  text-align: left;
  white-space: nowrap;
  min-height: clamp(42px, 5.32vh, 58px);
  padding: 3px 12px 3px clamp(17px, 1.54vw, 29px);
  font-size: 16px;
  color: var(--ink);
  letter-spacing: 0.035em;
}
.activity-bar .rail-toggle {
  gap: 12px;
  padding-left: 30px;
  min-height: 27px;
  font-size: 13px;
  color: var(--spark-text-muted);
  letter-spacing: 0.18em;
}
.rail-toggle:after {
  content: '';
  height: 1px;
  background: var(--rule);
  flex: 1;
  margin-right: 12px;
}
.rail-items {
  display: grid;
  gap: 3px;
  margin-top: 14px;
}
.activity-item span {
  overflow: hidden;
  text-overflow: ellipsis;
}
.activity-item:before {
  content: '';
  position: absolute;
  z-index: -1;
  inset: 1% 3%;
  background: linear-gradient(
    93deg,
    var(--wash),
    color-mix(in oklab, var(--spark-primary) 19%, var(--paper)) 50%,
    transparent
  );
  opacity: 0;
  clip-path: polygon(
    0 17%,
    9% 14%,
    3% 11%,
    58% 3%,
    81% 13%,
    97% 6%,
    92% 18%,
    100% 26%,
    93% 45%,
    98% 63%,
    85% 67%,
    100% 83%,
    73% 85%,
    80% 94%,
    36% 91%,
    5% 99%,
    9% 91%,
    0 88%,
    4% 57%
  );
  transform: scaleX(0.16);
  transform-origin: left;
  transition:
    transform 0.33s var(--ease-paper),
    opacity 0.22s;
}
.activity-item:hover:before {
  opacity: 0.53;
  transform: scaleX(0.98);
}
.activity-item.active:before {
  opacity: 1;
  transform: scaleX(1);
}
.activity-item:hover .motif {
  transform: translateY(-2px) rotate(-10deg) scale(1.12);
}
.activity-item.active {
  color: var(--spark-primary);
}
.activity-item.active span:after {
  content: '';
  display: block;
  height: 3px;
  margin-top: -2px;
  background: currentColor;
  opacity: 0.65;
  clip-path: polygon(0 100%, 62% 0, 100% 63%, 33% 72%);
  animation: paper-draw 0.4s 0.05s both;
}
.activity-item.active:after {
  content: '';
  width: 6px;
  height: 6px;
  position: absolute;
  right: 12%;
  background: var(--spark-danger);
  border-radius: 45% 57% 43% 56%;
  rotate: 16deg;
}
.mist {
  margin-top: auto;
  width: 100%;
  height: clamp(42px, 16vh, 148px);
  flex: 0 0 auto;
  color: var(--spark-primary);
  mask-image: linear-gradient(transparent, #000 22%, #000 81%, transparent);
  opacity: 0.84;
}
.rail-meta {
  display: grid;
  flex: none;
  gap: 3px;
}
.rail-meta::before {
  content: '';
  height: 1px;
  margin: 0 17px 4px;
  background: linear-gradient(90deg, transparent, var(--rule), transparent);
}
.compact .activity-item {
  justify-content: center;
  padding-inline: 0;
}
.rail-move {
  transition: transform 0.25s;
}
.dragging {
  opacity: 0.45;
}
.compact {
  width: 74px;
}
.compact button span,
.compact .rail-toggle:after,
.compact .mist {
  display: none;
}
.compact .rail-meta {
  margin-top: auto;
}
@media (max-height: 800px) {
  .mist {
    height: 80px;
  }
  .activity-bar button {
    min-height: 39px;
  }
  .rail-items {
    gap: 1px;
  }
}
@media (max-width: 1100px) {
  .activity-bar {
    width: 70px;
  }
  .activity-bar span,
  .rail-toggle.rail-toggle,
  .mist {
    display: none;
  }
  .rail-meta {
    margin-top: auto;
  }
  .activity-bar button {
    justify-content: center;
    padding-inline: 0;
  }
}
</style>
