<script setup lang="ts">
import { useI18n } from 'vue-i18n';

import { ref, computed } from 'vue';
import { Check, ChevronsUpDown, X } from '@lucide/vue';
import { Popover, PopoverTrigger, PopoverContent } from '@/components/ui/popover';
import { Command, CommandGroup, CommandInput, CommandList, CommandItem, CommandEmpty } from '@/components/ui/command';
import { Button } from '@/components/ui/button';
const { t } = useI18n();
const props = defineProps<{
  value?: any;
  options?: readonly any[];
  multiple?: boolean;
  filterable?: boolean;
  clearable?: boolean;
  loading?: boolean;
  disabled?: boolean;
  tag?: boolean;
  placeholder?: string;
  renderLabel?: (...args: any[]) => any;
  onCreate?: (s: string) => any;
  maxTagCount?: any;
  size?: string;
  consistentMenuWidth?: boolean;
}>();
const emit = defineEmits(['update:value']);
const open = ref(false),
  query = ref('');
const options = computed(() => props.options?.flatMap((o) => o.children || [o]) || []);
const chosen = computed<any[]>(() =>
  props.multiple ? props.value || [] : props.value == null ? [] : [props.value],
);
const label = (o: any) => (typeof o.label === 'function' ? o.label() : (o.label ?? o.value));
const Display = ({ option: o }) => (props.renderLabel ? props.renderLabel(o) : label(o));
const selected = computed(() =>
  chosen.value.map((v) => options.value.find((o) => o.value === v) ?? { value: v, label: v }),
);
function choose(o: any) {
  const next = props.multiple
    ? chosen.value.includes(o.value)
      ? chosen.value.filter((v) => v !== o.value)
      : [...chosen.value, o.value]
    : o.value;
  emit('update:value', next, props.multiple ? options.value.filter((item) => next.includes(item.value)) : o);
  if (!props.multiple) open.value = false;
}
</script>
<template>
  <div class="ui-select">
    <Popover v-model:open="open" @update:open="query = ''">
      <PopoverTrigger as-child>
        <Button
          variant="outline"
          role="combobox"
          :aria-expanded="open"
          :disabled="disabled || loading"
          class="ui-select-trigger"
        >
          <slot name="prefix" /><span v-if="selected.length" class="ui-selection"
            ><template v-for="(item, i) in selected" :key="item.value"
              >{{ i ? '、' : '' }}<Display :option="item" /></template
          ></span>
          <span v-else class="ui-selection muted">{{
            placeholder || t('paper.choose')
          }}</span><ChevronsUpDown />
        </Button>
      </PopoverTrigger>
      <PopoverContent class="picker-content" align="start">
        <Command>
          <CommandInput
            v-if="filterable || tag"
            @update:model-value="query = String($event)"
            :placeholder="placeholder || t('paper.choose')"
          />
          <CommandList>
            <CommandEmpty>{{ t('paper.empty') }}</CommandEmpty><CommandGroup>
            <CommandItem
              v-for="(o, i) in options"
              :key="i"
              :value="String(o.label) + ' ' + i"
              :disabled="o.disabled"
              @select="choose(o)"
            >
              <Check v-if="chosen.includes(o.value)" :size="15" /><Display :option="o" />
            </CommandItem>
            <CommandItem
              v-if="tag && query.trim()"
              :value="query"
              @select="choose(onCreate?.(query) || { value: query, label: query })"
              >{{ query }}</CommandItem
            >
          </CommandGroup></CommandList>
        </Command>
      </PopoverContent>
    </Popover>
    <button
      v-if="clearable && chosen.length && !disabled"
      class="ui-clear"
      type="button"
      :aria-label="t('common.delete')"
      @click="emit('update:value', multiple ? [] : null, null)"
    >
      <X :size="14" />
    </button>
  </div>
</template>

