import { defineComponent, h } from 'vue';
import { ChevronLeft, ChevronRight } from '@lucide/vue';
import { UiButton } from './actions';
export type DataTableColumns<T> = readonly {
  key?: string;
  title?: any;
  type?: string;
  render?: (r: T, index: number) => any;
  [key: string]: any;
}[];
export const UiPagination = defineComponent({
  props: ['page', 'pageCount', 'disabled', 'simple'],
  emits: ['update:page'],
  setup(p, { emit }) {
    const step = (d: number) =>
      h(
        UiButton,
        {
          size: 'small',
          quaternary: true,
          disabled: p.disabled || p.page + d < 1 || p.page + d > p.pageCount,
          onClick: () => emit('update:page', p.page + d),
        },
        () => h(d === 1 ? ChevronRight : ChevronLeft),
      );
    return () => h('div', { class: 'ui-space' }, [step(-1), p.page + ' / ' + p.pageCount, step(1)]);
  },
});
