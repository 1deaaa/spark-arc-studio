<template>
  <div class="inspire-tag-selector">
    <button type="button" class="tags-entry" :aria-expanded="showTags" @click="showTags = !showTags">
      <Tag :size="16" />{{ title || t('components.inspireTagsPanel.title') }}
      <small>{{
        totalTagsCount ? t('paper.paramsCount', { count: totalTagsCount }) : t('paper.noParams')
      }}</small>
      <ChevronDown :size="16" />
    </button>
    <SparkCollapseTransition :show="showTags">
      <div class="selector-container">
        <div v-for="group in groups" :key="group" class="tag-group">
          <button
            type="button"
            class="group-label"
            :aria-expanded="opened === group"
            @click="opened = opened === group ? null : group"
          >
            {{ t(`paper.${group}`) }} <ChevronDown :size="14" />
          </button>
          <div class="picks">
            <button
              v-for="value in selected[group].value"
              :key="value"
              type="button"
              @click="toggleTag(group, value)"
            >
              {{ value }}<X :size="13" />
            </button>
            <button
              type="button"
              :aria-label="t('paper.addTag', { label: t(`paper.${group}`) })"
              @click="
                opened = group;
                newTag = '';
                adding = group;
              "
            >
              <Plus :size="15" />
            </button>
          </div>
          <div v-if="opened === group" class="tag-cloud">
            <span v-for="value in catalog[group]" :key="value" class="tag-option">
              <button
                type="button"
                :aria-pressed="selected[group].value.includes(value)"
                @click="toggleTag(group, value)"
              >
                <Check v-if="selected[group].value.includes(value)" :size="13" />{{ value }}
              </button>
              <button
                type="button"
                v-if="customTags[group]?.includes(value) && !selected[group].value.includes(value)"
                :aria-label="t('common.delete') + ' ' + value"
                :disabled="saving"
                @click="removeTag(group, value)"
              >
                <X :size="13" />
              </button>
            </span>
            <ui-button
              size="tiny"
              quaternary
              @click="
                newTag = '';
                adding = group;
              "
              ><Plus />{{ t('paper.addTag', { label: t(`paper.${group}`) }) }}</ui-button
            >
          </div>
        </div>
        <div class="dimension">
          <small>{{ t('paper.pov') }}</small>
          <SparkSegment
            :model-value="selectedPov || ''"
            :options="perspectives"
            size="small"
            block
            @update:model-value="(v) => (selectedPov = v === selectedPov ? null : v)"
          />
        </div>
        <div v-if="showLength" class="dimension">
          <small>{{ t('components.storyTagsPanel.workScale') }}</small>
          <SparkSegment
            :model-value="selectedLength || ''"
            :options="[
              { value: '短篇', label: t('components.storyTagsPanel.workScaleOptions.short') },
              { value: '中篇', label: t('components.storyTagsPanel.workScaleOptions.medium') },
              { value: '长篇', label: t('components.storyTagsPanel.workScaleOptions.long') },
            ]"
            size="small"
            block
            @update:model-value="(v) => (selectedLength = v === selectedLength ? null : v)"
          />
        </div>
      </div>
    </SparkCollapseTransition>
    <ui-modal
      :show="!!adding"
      preset="dialog"
      :title="adding ? t('paper.addTag', { label: t(`paper.${adding}`) }) : ''"
      :mask-closable="!saving"
      :closable="!saving"
      :close-on-esc="!saving"
      @update:show="if (!$event) adding = null;"
    >
      <ui-input
        v-model:value="newTag"
        autofocus
        :disabled="saving"
        @keydown.enter="!$event.isComposing && addTag()"
      />
      <template #action>
        <ui-button :disabled="saving" @click="adding = null">{{ t('common.cancel') }}</ui-button>
        <ui-button type="primary" :loading="saving" :disabled="!newTag.trim()" @click="addTag">{{
          t('common.confirm')
        }}</ui-button>
      </template>
    </ui-modal>
  </div>
</template>
<script setup lang="ts">
import { ref, computed, onMounted, watch } from 'vue';
import { UiButton, UiModal, UiInput, useMessage, useDialog } from '@/components/controls';
import SparkSegment from '../share/SparkSegment.vue';
import SparkCollapseTransition from '../share/SparkCollapseTransition.vue';
import { ChevronDown, Plus, Tag, X, Check } from '@lucide/vue';
import { fetchWithAuth } from '../../services/api';
import { useI18n } from 'vue-i18n';

const { t } = useI18n();

const props = defineProps({
  title: { type: String, default: '' },
  style: { type: String, default: null },
  genres: { type: Array, default: () => [] },
  tones: { type: Array, default: () => [] },
  worldviews: { type: Array, default: () => [] },
  pov: { type: String, default: null },
  lengthHint: { type: String, default: null },
  showLength: { type: Boolean, default: false },
  showStyle: { type: Boolean, default: true },
  defaultOpen: { type: Boolean, default: false },
});

const emit = defineEmits([
  'update:style',
  'update:genres',
  'update:tones',
  'update:worldviews',
  'update:pov',
  'update:lengthHint',
]);

const message = useMessage();
const dialog = useDialog();
const showTags = ref(props.defaultOpen);

type TagCatalog = {
  styles: string[];
  genres: string[];
  tones: string[];
  worldviews: string[];
};

// 预设标签（由后端统一提供）
const presetTags = ref<TagCatalog>({ styles: [], genres: [], tones: [], worldviews: [] });

// 用户自定义标签
const customTags = ref<TagCatalog>({ styles: [], genres: [], tones: [], worldviews: [] });

// 选中状态
const selectedStyles = ref<string[]>([]);
const selectedGenres = ref<string[]>([]);
const selectedTones = ref<string[]>([]);
const selectedWorldviews = ref<string[]>([]);
const selectedPov = ref<string | null>(null);
const selectedLength = ref<string | null>(null);

const selected = {
  styles: selectedStyles,
  genres: selectedGenres,
  tones: selectedTones,
  worldviews: selectedWorldviews,
};
type Group = keyof TagCatalog;
const groups = computed(() =>
  (Object.keys(selected) as Group[]).filter((group) => group !== 'styles' || props.showStyle),
);
const totalTagsCount = computed(
  () =>
    groups.value.reduce((sum, group) => sum + selected[group].value.length, 0) +
    Number(!!selectedPov.value) +
    Number(props.showLength && !!selectedLength.value),
);
const catalog = computed(
  () =>
    Object.fromEntries(
      groups.value.map((group) => [
        group,
        [...new Set([...(presetTags.value[group] ?? []), ...(customTags.value[group] ?? [])])],
      ]),
    ) as TagCatalog,
);
const opened = ref<Group | null>(null);
const adding = ref<Group | null>(null);
const newTag = ref('');
const saving = ref(false);
// 值由现有创作协议约定，界面切换语言时只替换标签。
const perspectives = computed(() => [
  { value: '第一人称', label: t('paper.first') },
  { value: '第三人称有限', label: t('paper.limited') },
  { value: '第三人称全知', label: t('paper.omniscient') },
  { value: '第二人称', label: t('paper.second') },
]);
function toggleTag(group: Group, tag: string) {
  const list = selected[group];
  if (list.value.includes(tag)) {
    list.value = list.value.filter((item) => item !== tag);
    return;
  }
  if (group === 'styles' && list.value.length >= 2) {
    dialog.warning({
      title: t('paper.styles'),
      content: t('paper.tagPrompt'),
      positiveText: t('common.confirm'),
      negativeText: t('common.cancel'),
      onPositiveClick: () => {
        list.value.push(tag);
      },
    });
  } else list.value.push(tag);
}

// 标签目录缓存
const TAG_CACHE_KEY = 'spark_tag_catalog_v1';
const TAG_CACHE_TTL = 1000 * 60 * 60 * 24 * 7; // 7 天

function readTagCache() {
  try {
    const raw = localStorage.getItem(TAG_CACHE_KEY);
    if (!raw) return null;
    const data = JSON.parse(raw);
    if (!data || !data.ts || !data.presets || !data.custom) return null;
    if (Date.now() - data.ts > TAG_CACHE_TTL) return null;
    return data;
  } catch {
    return null;
  }
}

function writeTagCache(presets, custom) {
  try {
    localStorage.setItem(TAG_CACHE_KEY, JSON.stringify({ ts: Date.now(), presets, custom }));
  } catch {}
}

// 加载标签目录（预置 + 自定义）
async function loadTagCatalog() {
  const cached = readTagCache();
  if (cached) {
    presetTags.value = cached.presets;
    customTags.value = cached.custom;
  }
  try {
    const response = await fetchWithAuth('/api/tags/catalog');
    if (response.ok) {
      const data = await response.json();
      if (data.success) {
        presetTags.value = data.presets || { styles: [], genres: [], tones: [], worldviews: [] };
        customTags.value = data.custom || { styles: [], genres: [], tones: [], worldviews: [] };
        writeTagCache(presetTags.value, customTags.value);
      }
    }
  } catch (e) {
    console.error('Failed to load tag catalog:', e);
  }
}

async function saveTags(group: Group, items: string[]) {
  if (saving.value) return false;
  saving.value = true;
  try {
    const response = await fetchWithAuth('/api/user/custom-tags', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ ...customTags.value, [group]: items }),
    });
    if (!response.ok || !(await response.json()).success) throw Error(t('paper.tagError'));
    customTags.value[group] = items;
    writeTagCache(presetTags.value, customTags.value);
    return true;
  } catch {
    message.error(t('paper.tagError'));
    return false;
  } finally {
    saving.value = false;
  }
}
async function addTag() {
  const group = adding.value;
  const value = newTag.value.trim();
  if (!group || !value || saving.value) return;
  if (catalog.value[group].includes(value)) {
    message.warning(t('paper.existsTag'));
    return;
  }
  if (await saveTags(group, [...(customTags.value[group] ?? []), value])) {
    adding.value = null;
    message.success(t('paper.tagSaved'));
  }
}
async function removeTag(group: Group, value: string) {
  if (
    await saveTags(
      group,
      customTags.value[group].filter((v) => v !== value),
    )
  ) {
    selected[group].value = selected[group].value.filter((v) => v !== value);
  }
}

watch(
  () => props.style,
  (val) => {
    const tags = val ? val.split(' + ') : [];
    if (JSON.stringify(tags) !== JSON.stringify(selectedStyles.value)) {
      selectedStyles.value = tags;
    }
  },
  { immediate: true },
);

watch(
  () => props.genres,
  (val) => {
    if (JSON.stringify(val) !== JSON.stringify(selectedGenres.value)) {
      selectedGenres.value = Array.isArray(val) ? val.map((v) => String(v)) : [];
    }
  },
  { immediate: true, deep: true },
);

watch(
  () => props.tones,
  (val) => {
    if (JSON.stringify(val) !== JSON.stringify(selectedTones.value)) {
      selectedTones.value = Array.isArray(val) ? val.map((v) => String(v)) : [];
    }
  },
  { immediate: true, deep: true },
);

watch(
  () => props.worldviews,
  (val) => {
    if (JSON.stringify(val) !== JSON.stringify(selectedWorldviews.value)) {
      selectedWorldviews.value = Array.isArray(val) ? val.map((v) => String(v)) : [];
    }
  },
  { immediate: true, deep: true },
);

watch(
  () => props.pov,
  (val) => {
    if (val !== selectedPov.value) {
      selectedPov.value = val;
    }
  },
  { immediate: true },
);

watch(
  () => props.lengthHint,
  (val) => {
    if (val !== selectedLength.value) {
      selectedLength.value = val;
    }
  },
  { immediate: true },
);

// 监听选中状态变化，emit 给父组件
watch(
  selectedStyles,
  (val) => {
    const joined = val.length > 0 ? val.join(' + ') : null;
    if (joined !== props.style) emit('update:style', joined);
  },
  { deep: true },
);

watch(
  selectedGenres,
  (val) => {
    if (JSON.stringify(val) !== JSON.stringify(props.genres)) emit('update:genres', [...val]);
  },
  { deep: true },
);

watch(
  selectedTones,
  (val) => {
    if (JSON.stringify(val) !== JSON.stringify(props.tones)) emit('update:tones', [...val]);
  },
  { deep: true },
);

watch(
  selectedWorldviews,
  (val) => {
    if (JSON.stringify(val) !== JSON.stringify(props.worldviews)) emit('update:worldviews', [...val]);
  },
  { deep: true },
);

watch(selectedPov, (val) => {
  if (val !== props.pov) emit('update:pov', val);
});

watch(selectedLength, (val) => {
  if (val !== props.lengthHint) emit('update:lengthHint', val);
});

onMounted(() => {
  loadTagCatalog();
});
</script>

<style scoped>
.inspire-tag-selector {
  container-type: inline-size;
}
.tags-entry,
.group-label,
.picks,
.tag-option,
.picks button,
.tag-option button {
  display: flex;
  align-items: center;
  gap: 6px;
}
.tags-entry {
  width: 100%;
  color: var(--ink);
  padding: 10px 0;
  border-block: 1px solid var(--rule);
  font-size: 16px;
}
.tags-entry small {
  margin-inline-start: auto;
}
small,
.group-label {
  font-size: 14px;
  color: var(--spark-text-muted);
}
button[aria-expanded] svg:last-child {
  transition: rotate 0.24s var(--ease-paper);
}
button[aria-expanded='true'] svg:last-child {
  rotate: 180deg;
}
.tag-group {
  display: grid;
  grid-template-columns: auto minmax(0, 1fr);
  gap: 8px;
  padding: 9px 0;
  border-bottom: 1px solid var(--spark-border);
}
.group-label {
  min-height: 29px;
  color: var(--ink);
}
.picks,
.tag-cloud {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  justify-content: flex-end;
}
.picks button,
.tag-option {
  color: var(--action-ink);
  font-size: 14px;
  border-radius: 5px;
  background: var(--soft);
  padding: 3px 7px;
  overflow-wrap: anywhere;
}
.picks button:last-child {
  background: none;
  min-height: 28px;
}
.tag-cloud {
  grid-column: 1/-1;
  justify-content: start;
  align-items: center;
  padding-block: 5px;
  max-height: clamp(150px, 26vh, 300px);
  overflow: auto;
  animation: paper-in 0.25s var(--ease-paper);
}
.tag-option {
  padding: 0;
  gap: 0;
  background: none;
  border: 1px solid var(--rule);
  color: var(--ink);
}
.tag-option button {
  padding: 4px 7px;
}
.tag-option:has([aria-pressed='true']),
.tag-option:hover {
  color: var(--spark-primary);
  background: var(--soft);
  border-color: var(--action-edge);
}
.dimension {
  margin: 14px 0;
}
.dimension small {
  display: block;
  margin-bottom: 5px;
}
.dimension :deep(.spark-seg) {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
}
.dimension :deep(.spark-seg:has(:nth-child(4))) {
  grid-template-columns: repeat(4, minmax(0, 1fr));
}
@container (max-width:480px) {
  .dimension :deep(.spark-seg:has(:nth-child(4))) {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
</style>
