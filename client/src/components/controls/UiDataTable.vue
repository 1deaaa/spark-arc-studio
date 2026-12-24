<script setup lang="ts" generic="T extends Record<string, any>">
import { useI18n } from 'vue-i18n';

import { computed, ref } from 'vue';
import { Checkbox } from '@/components/ui/checkbox';
import { Table, TableRow, TableCell, TableHeader, TableBody, TableHead } from '@/components/ui/table';
import { UiPagination, type DataTableColumns } from './table';
const { t } = useI18n();
const p = defineProps<{
  data: readonly T[];
  columns: DataTableColumns<T>;
  pagination?: any;
  maxHeight?: any;
  scrollX?: any;
  rowKey?: (r: T) => any;
  checkedRowKeys?: any[];
}>();
const emit = defineEmits(['update:checked-row-keys']);
const key = (r: T) => p.rowKey?.(r) ?? r.id;
const column = ref<any>(),
  direction = ref(1);
function sort(c: any) {
  if (!c.sorter) return;
  direction.value = column.value?.key === c.key ? -direction.value : 1;
  column.value = c;
}
const total = computed(() => Math.max(1, Math.ceil(p.data.length / (p.pagination?.pageSize || 20))));
const rows = computed(() => {
  const c = column.value;
  const all = c
    ? [...p.data].sort(
        (a, b) =>
          direction.value *
          (typeof c.sorter === 'function'
            ? c.sorter(a, b)
            : String(a[c.key]).localeCompare(String(b[c.key]), undefined, { numeric: true })),
      )
    : p.data;
  if (!p.pagination) return all;
  const size = p.pagination.pageSize || 20,
    start = (Math.min(total.value, p.pagination.page || 1) - 1) * size;
  return all.slice(start, start + size);
});
function check(list: readonly T[], checked: boolean) {
  const keys = new Set(p.checkedRowKeys);
  for (const r of list.filter((row) => !p.columns.find((c) => c.type === 'selection')?.disabled?.(row)))
    checked ? keys.add(key(r)) : keys.delete(key(r));
  emit('update:checked-row-keys', [...keys]);
}
const Cell = ({ node }) => node;
</script>
<template>
  <div class="ui-data-table">
    <div
      :style="{ maxHeight: typeof maxHeight === 'number' ? maxHeight + 'px' : maxHeight, overflow: 'auto' }"
    >
      <Table :style="{ minWidth: scrollX ? parseFloat(scrollX) + 'px' : undefined }">
        <TableHeader
          ><TableRow
            ><TableHead
              v-for="c in columns"
              :key="c.key || c.type"
              :style="{ width: c.width ? parseFloat(c.width) + 'px' : undefined }"
              @click="sort(c)"
            >
              <Checkbox
                v-if="c.type === 'selection'"
                :model-value="!!rows.length && rows.every((r) => checkedRowKeys?.includes(key(r)))"
                @update:model-value="check(rows, !!$event)"
              />
              <Cell
                v-else
                :node="typeof c.title === 'function' ? c.title() : c.title"
              /> </TableHead></TableRow
        ></TableHeader>
        <TableBody
          ><TableRow v-for="(r, i) in rows" :key="key(r) ?? i"
            ><TableCell v-for="c in columns" :key="c.key || c.type">
              <Checkbox
                v-if="c.type === 'selection'"
                :disabled="c.disabled?.(r)"
                :model-value="checkedRowKeys?.includes(key(r))"
                @update:model-value="check([r], !!$event)"
              />
              <Cell v-else :node="c.render ? c.render(r, i) : r[c.key!]" /> </TableCell></TableRow
        ></TableBody>
      </Table>
      <div v-if="!rows.length" class="ui-empty">
        <slot name="empty">{{ t('paper.empty') }}</slot>
      </div>
    </div>
    <div v-if="pagination" class="ui-actions">
      <select
        v-if="pagination.showSizePicker"
        :value="pagination.pageSize"
        @change="pagination.onUpdatePageSize?.(+($event.target as HTMLSelectElement).value)"
      >
        <option v-for="n in pagination.pageSizes" :key="n">{{ n }}</option>
      </select>
      <UiPagination
        :page="pagination.page"
        :page-count="total"
        @update:page="pagination.onUpdatePage?.($event)"
      />
    </div>
  </div>
</template>
