import { defineComponent, h, inject, ref } from 'vue';
import { Tooltip, TooltipTrigger, TooltipContent, TooltipProvider } from '@/components/ui/tooltip';
import { Popover, PopoverTrigger, PopoverContent } from '@/components/ui/popover';
import {
  DropdownMenu,
  DropdownMenuTrigger,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuSeparator,
  DropdownMenuSub,
  DropdownMenuSubContent,
  DropdownMenuSubTrigger,
} from '@/components/ui/dropdown-menu';
import { useI18n } from 'vue-i18n';
import { X } from '@lucide/vue';
import { UiButton } from './actions';
import UiModal from './UiModal.vue';
export type DropdownOption = {
  key?: string | number;
  label?: any;
  icon?: () => any;
  children?: DropdownOption[];
  type?: string;
  disabled?: boolean;
  [key: string]: any;
};
export type SelectOption = { label?: any; value?: any; [key: string]: any };
const px = (v) => (typeof v === 'number' ? v + 'px' : v);
const side = (v = 'bottom') => ({
  side: v.split('-')[0] as any,
  align: (v.split('-')[1] as any) || 'center',
});
export const UiDrawer = defineComponent({
  name: 'UiDrawer',
  props: { show: Boolean },
  inheritAttrs: false,
  setup(p, ctx) {
    return () => h(UiModal, { ...ctx.attrs, show: p.show, drawer: true }, ctx.slots);
  },
});
export const UiDrawerContent = defineComponent({
  props: {
    closable: Boolean,
    title: String,
    bodyStyle: [Object, String],
    bodyContentStyle: [Object, String],
    nativeScrollbar: Boolean,
  },
  setup(p, { slots }) {
    const close = inject<() => void>('dismissSheet'),
      { t } = useI18n();
    return () =>
      h('div', { class: 'ui-drawer-content' }, [
        h('div', { class: 'ui-title' }, [
          slots.header?.() || p.title,
          slots.extra?.(),
          p.closable &&
            h(
              'button',
              { type: 'button', class: 'ui-base-close', 'aria-label': t('common.close'), onClick: close },
              h(X, { size: 18 }),
            ),
        ]),
        h('div', { class: 'ui-drawer-body', style: [p.bodyStyle, p.bodyContentStyle] }, slots.default?.()),
        slots.footer && h('div', { class: 'ui-actions' }, slots.footer()),
      ]);
  },
});
const floating = {
  placement: String,
  trigger: String,
  width: [String, Number],
  show: { type: Boolean, default: undefined },
  disabled: Boolean,
  contentClass: String,
  showArrow: Boolean,
};
export const UiTooltip = defineComponent({
  props: floating,
  setup(p, { slots }) {
    return () =>
      p.disabled
        ? slots.trigger?.()
        : h(TooltipProvider, { delayDuration: 360 }, () =>
            h(Tooltip, { open: p.show }, () => [
              h(TooltipTrigger, { asChild: true }, slots.trigger),
              h(
                TooltipContent,
                { ...side(p.placement || 'top'), style: { width: px(p.width) }, class: 'ui-tooltip' },
                slots.default,
              ),
            ]),
          );
  },
});
function popover(confirm = false) {
  return defineComponent({
    props: { ...floating, positiveText: String, negativeText: String },
    emits: ['positive-click', 'negative-click', 'update:show'],
    setup(p, { slots, emit }) {
      const local = ref(false),
        { t } = useI18n();
      function toggle(v: boolean) {
        local.value = v;
        emit('update:show', v);
      }
      const answer = (yes: boolean, e: MouseEvent) => {
        toggle(false);
        emit(yes ? 'positive-click' : 'negative-click', e);
      };
      return () =>
        h(Popover, { open: p.show ?? local.value, 'onUpdate:open': toggle }, () => [
          h(PopoverTrigger, { asChild: true }, slots.trigger),
          h(
            PopoverContent,
            { ...side(p.placement), collisionPadding: 12, class: ['ui-popover', p.contentClass], style: { width: px(p.width) } },
            () => [
              slots.default?.(),
              confirm &&
                h('div', { class: 'ui-actions' }, [
                  h(
                    UiButton,
                    { size: 'small', onClick: (e) => answer(false, e) },
                    () => p.negativeText || t('common.cancel'),
                  ),
                  h(
                    UiButton,
                    { size: 'small', type: 'primary', onClick: (e) => answer(true, e) },
                    () => p.positiveText || t('common.confirm'),
                  ),
                ]),
            ],
          ),
        ]);
    },
  });
}
export const UiPopover = popover();
export const UiPopconfirm = popover(true);
export const UiDropdown = defineComponent({
  name: 'UiDropdown',
  props: { ...floating, options: Array as () => readonly DropdownOption[], x: Number, y: Number },
  emits: ['select', 'clickoutside', 'update:show'],
  setup(p, { slots, emit }) {
    function items(list: readonly DropdownOption[] = []): any[] {
      return list.map((o) => {
        if (o.type === 'divider') return h(DropdownMenuSeparator);
        if (o.type === 'render') return o.render?.();
        const body = () => [o.icon?.(), typeof o.label === 'function' ? o.label() : o.label];
        return o.children
          ? h(DropdownMenuSub, {}, () => [
              h(DropdownMenuSubTrigger, {}, body),
              h(DropdownMenuSubContent, {}, () => items(o.children)),
            ])
          : h(DropdownMenuItem, { disabled: o.disabled, onSelect: () => emit('select', o.key, o) }, body);
      });
    }
    return () =>
      h(
        DropdownMenu,
        {
          open: p.show,
          modal: false,
          'onUpdate:open': (v) => {
            emit('update:show', v);
            if (!v) emit('clickoutside');
          },
        },
        () => [
          h(
            DropdownMenuTrigger,
            { asChild: true, disabled: p.disabled },
            slots.default ||
              (() =>
                h('span', {
                  style: { position: 'fixed', left: px(p.x), top: px(p.y), width: '1px', height: '1px' },
                })),
          ),
          h(DropdownMenuContent, { ...side(p.placement), class: 'ui-menu' }, () => items(p.options)),
        ],
      );
  },
});
