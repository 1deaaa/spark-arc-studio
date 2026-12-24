import { h, defineComponent, Fragment, ref } from 'vue';
import { Inbox, LoaderCircle, X } from '@lucide/vue';
import { Accordion, AccordionItem, AccordionTrigger, AccordionContent } from '@/components/ui/accordion';
import { Tabs, TabsContent, TabsList, TabsTrigger } from '@/components/ui/tabs';
import { Separator } from '@/components/ui/separator';
import { useI18n } from 'vue-i18n';

function block(name: string, tag = 'div') {
  return defineComponent({
    props: [
      'size',
      'type',
      'depth',
      'strong',
      'code',
      'model',
      'labelPlacement',
      'labelWidth',
      'showFeedback',
    ],
    setup(p, { slots }) {
      return () => h(tag, { class: ['ui-' + name, p.type && 'tone-' + p.type] }, slots.default?.());
    },
  });
}
export const UiForm = block('form');
export const UiButtonGroup = block('group');
export const UiInputGroup = block('group');
export const UiText = block('text', 'span');
export const UiAlert = block('alert', 'aside');
export const UiAvatar = block('avatar', 'span');
export const UiGi = block('grid-item');
export const UiScrollbar = block('scrollbar');
export const UiEllipsis = block('ellipsis', 'span');
export const UiDivider = defineComponent({
  setup(_, { slots }) {
    return () => (slots.default ? h('div', { class: 'ui-divider' }, slots.default()) : h(Separator));
  },
});
export const UiCard = defineComponent({
  name: 'UiCard',
  props: {
    title: String,
    closable: Boolean,
    contentStyle: [String, Object],
    headerStyle: [String, Object],
    bordered: Boolean,
    size: String,
    hoverable: Boolean,
    segmented: [Object, Boolean],
  },
  emits: ['close'],
  setup(p, { slots, emit }) {
    const { t } = useI18n();
    return () =>
      h('section', { class: 'ui-card' }, [
        (slots.header || p.title || p.closable || slots['header-extra']) &&
          h('div', { class: 'ui-card-header', style: p.headerStyle }, [
            slots.header?.() || p.title,
            slots['header-extra']?.(),
            p.closable &&
              h(
                'button',
                { type: 'button', 'aria-label': t('common.close'), onClick: () => emit('close') },
                h(X, { size: 17 }),
              ),
          ]),
        h('div', { class: 'ui-card-content', style: p.contentStyle }, slots.default?.()),
        slots.footer?.(),
        slots.action && h('div', { class: 'ui-actions' }, slots.action()),
      ]);
  },
});
export const UiFormItem = defineComponent({
  props: [
    'label',
    'required',
    'description',
    'validationStatus',
    'feedback',
    'showFeedback',
    'labelPlacement',
    'size',
  ],
  setup(p, { slots }) {
    return () =>
      h('div', { class: 'ui-form-item' }, [
        (slots.label || p.label) &&
          h('div', { class: 'ui-field-label' }, [slots.label?.() || p.label, p.required ? ' *' : '']),
        h('div', { class: 'ui-form-item-blank' }, slots.default?.()),
        (p.feedback || p.description || slots.feedback) &&
          h(
            'small',
            { class: 'tone-' + p.validationStatus },
            slots.feedback?.() || p.feedback || p.description,
          ),
      ]);
  },
});
export const UiSpace = defineComponent({
  props: {
    vertical: Boolean,
    align: String,
    justify: String,
    size: [Number, String, Array],
    wrap: { type: Boolean, default: true },
  },
  setup(p, { slots }) {
    return () =>
      h(
        'div',
        {
          class: 'ui-space',
          style: {
            flexDirection: p.vertical ? 'column' : 'row',
            flexWrap: p.vertical || !p.wrap ? 'nowrap' : 'wrap',
            alignItems: p.align,
            justifyContent: p.justify,
            gap: Array.isArray(p.size)
              ? p.size[1] + 'px ' + p.size[0] + 'px'
              : typeof p.size === 'number'
                ? p.size + 'px'
                : p.size === 'small'
                  ? '6px'
                  : '12px',
          },
        },
        slots.default?.(),
      );
  },
});
export const UiGrid = defineComponent({
  props: ['cols', 'xGap', 'yGap'],
  setup(p, { slots }) {
    return () =>
      h(
        'div',
        {
          class: 'ui-grid',
          style: {
            display: 'grid',
            columnGap: p.xGap + 'px',
            rowGap: p.yGap + 'px',
            gridTemplateColumns: Number(p.cols)
              ? 'repeat(' + p.cols + ',minmax(0,1fr))'
              : 'repeat(auto-fit,minmax(min(100%,230px),1fr))',
          },
        },
        slots.default?.(),
      );
  },
});
export const UiDescriptions = defineComponent({
  props: ['column', 'bordered', 'labelPlacement', 'labelStyle'],
  setup(p, { slots }) {
    return () => h(UiGrid, { cols: p.column || 1, xGap: 14, yGap: 12 }, slots);
  },
});
export const UiDescriptionsItem = defineComponent({
  props: ['label'],
  setup(p, { slots }) {
    return () => h('div', [h('small', p.label), h('div', slots.default?.())]);
  },
});
export const UiStatistic = defineComponent({
  props: ['label', 'size', 'tabularNums'],
  setup(p, { slots }) {
    return () =>
      h('div', { class: 'ui-statistic' }, [
        h('small', slots.label?.() || p.label),
        h('div', [slots.prefix?.(), slots.default?.(), slots.suffix?.()]),
      ]);
  },
});
export const UiSpin = defineComponent({
  props: { show: { type: Boolean, default: true }, description: String, size: String, stroke: String },
  setup(p, { slots }) {
    return () =>
      h('div', { class: 'ui-spin', 'aria-busy': p.show }, [
        slots.default?.(),
        p.show &&
          h('span', { class: 'ui-spinner' }, [
            h(LoaderCircle, { class: 'ui-busy', size: 20 }),
            p.description,
          ]),
      ]);
  },
});
export const UiEmpty = defineComponent({
  name: 'UiEmpty',
  props: ['description', 'size'],
  setup(p, { slots }) {
    return () =>
      h('div', { class: 'ui-empty' }, [
        slots.icon?.() || h(Inbox, { size: 26 }),
        p.description || slots.default?.(),
        slots.extra?.(),
      ]);
  },
});
export const UiBadge = defineComponent({
  props: ['value', 'dot', 'show', 'max'],
  setup(p, { slots }) {
    return () =>
      h('span', { class: 'ui-badge' }, [slots.default?.(), p.show !== false && h('sup', p.value || '•')]);
  },
});
export const UiCode = defineComponent({
  props: ['code', 'language', 'wordWrap'],
  setup: (p) => () => h('pre', { class: 'ui-code' }, p.code),
});
export const UiSkeleton = defineComponent({
  props: ['repeat', 'text', 'sharp'],
  setup: (p) => () => h('div', { class: 'ui-skeleton', style: { height: (p.repeat || 1) * 22 + 'px' } }),
});
const many = (v) => (v == null ? [] : Array.isArray(v) ? v : [v]);
export const UiCollapse = defineComponent({
  props: ['expandedNames', 'defaultExpandedNames', 'arrowPlacement'],
  emits: ['update:expanded-names'],
  setup(p, { slots, emit }) {
    const active = ref(many(p.defaultExpandedNames));
    return () =>
      h(
        Accordion,
        {
          type: 'multiple',
          modelValue: p.expandedNames ?? active.value,
          'onUpdate:modelValue': (v) => {
            active.value = many(v);
            emit('update:expanded-names', v);
          },
        },
        slots,
      );
  },
});
export const UiCollapseItem = defineComponent({
  props: ['name', 'title'],
  setup(p, { slots }) {
    return () =>
      h(AccordionItem, { value: p.name }, () => [
        h('div', { class: 'ui-disclosure' }, [
          h(AccordionTrigger, {}, slots.header || (() => p.title)),
          slots['header-extra']?.(),
        ]),
        h(AccordionContent, {}, slots.default),
      ]);
  },
});
export const UiTabPane = defineComponent({
  props: ['name', 'tab'],
  setup(p, { slots }) {
    return () => h(TabsContent, { value: p.name }, slots.default);
  },
});
function panes(nodes: any[]): any[] {
  return nodes.flatMap((v) => (v.type === Fragment ? panes(v.children) : v.props?.name != null ? [v] : []));
}
export const UiTabs = defineComponent({
  props: ['value', 'type', 'animated', 'size'],
  emits: ['update:value'],
  setup(p, { slots, emit }) {
    const active = ref();
    return () => {
      const tabs = panes(slots.default?.() || []);
      return h(
        Tabs,
        {
          class: 'ui-tabs',
          modelValue: p.value ?? active.value ?? tabs[0]?.props.name,
          'onUpdate:modelValue': (v) => {
            active.value = v;
            emit('update:value', v);
          },
        },
        () => [
          h('div', { class: 'ui-tabs-nav' }, [
            slots.prefix?.(),
            h(TabsList, {}, () =>
              tabs.map((v) =>
                h(TabsTrigger, { value: v.props.name }, () => v.children?.tab?.() || v.props.tab),
              ),
            ),
            slots.suffix?.(),
          ]),
          ...tabs,
        ],
      );
    };
  },
});
