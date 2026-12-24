import { defineComponent, h } from 'vue';
import { Button } from '@/components/ui/button';
import { Switch } from '@/components/ui/switch';
import { Checkbox } from '@/components/ui/checkbox';
import { LoaderCircle, X } from '@lucide/vue';

export const UiButton = defineComponent({
  name: 'UiButton',
  props: {
    loading: Boolean,
    disabled: Boolean,
    type: String,
    attrType: String,
    tag: String,
    block: Boolean,
    size: String,
    ghost: Boolean,
    quaternary: Boolean,
    tertiary: Boolean,
    secondary: Boolean,
    circle: Boolean,
    text: Boolean,
    dashed: Boolean,
    round: Boolean,
    strong: Boolean,
  },
  setup(p, { slots }) {
    return () =>
      h(
        Button,
        {
          as: p.tag || 'button',
          type: p.tag ? undefined : p.attrType || 'button',
          disabled: p.disabled || p.loading,
          variant:
            p.text || p.quaternary || p.tertiary
              ? 'ghost'
              : p.secondary
                ? 'secondary'
                : p.ghost
                  ? 'outline'
                  : p.type === 'error'
                    ? 'destructive'
                    : p.type && p.type !== 'default'
                      ? 'default'
                      : 'outline',
          size: p.size === 'tiny' ? 'xs' : p.size === 'small' ? 'sm' : p.size === 'large' ? 'lg' : 'default',
          class: [
            'ui-button',
            p.type && 'tone-' + p.type,
            {
              'is-quiet': p.quaternary || p.text,
              'is-icon': p.circle,
              'is-wide': p.block,
              'is-dashed': p.dashed,
              'is-round': p.round,
            },
          ],
          'aria-busy': p.loading,
        },
        () => [p.loading ? h(LoaderCircle, { class: 'ui-busy' }) : slots.icon?.(), slots.default?.()],
      );
  },
});
export const UiIcon = defineComponent({
  name: 'UiIcon',
  props: ['component', 'size', 'color'],
  setup(p, { slots }) {
    return () =>
      h(
        'i',
        { class: 'ui-icon', style: { fontSize: p.size ? Number(p.size) + 'px' : undefined, color: p.color } },
        p.component ? h(p.component) : slots.default?.(),
      );
  },
});
export const UiSwitch = defineComponent({
  props: ['value', 'loading', 'disabled', 'size'],
  emits: ['update:value'],
  setup(p, { emit }) {
    return () =>
      h(Switch, {
        modelValue: !!p.value,
        disabled: !!(p.loading || p.disabled === true || p.disabled === ''),
        'onUpdate:modelValue': (v) => emit('update:value', v),
      });
  },
});
export const UiCheckbox = defineComponent({
  props: { checked: Boolean, disabled: Boolean, size: String },
  emits: ['update:checked'],
  setup(p, { emit, slots }) {
    return () =>
      h('label', { class: 'ui-choice' }, [
        h(Checkbox, {
          class: 'ui-checkbox',
          modelValue: p.checked,
          disabled: p.disabled,
          'onUpdate:modelValue': (v) => emit('update:checked', v),
        }),
        slots.default?.(),
      ]);
  },
});
export const UiTag = defineComponent({
  props: {
    closable: Boolean,
    type: String,
    bordered: Boolean,
    size: String,
    round: Boolean,
    clickable: Boolean,
  },
  emits: ['close'],
  setup(p, { slots, emit }) {
    return () =>
      h('span', { class: ['ui-tag', 'tone-' + p.type] }, [
        slots.icon?.(),
        slots.default?.(),
        p.closable
          ? h(
              'button',
              {
                type: 'button',
                onClick: (e) => {
                  e.stopPropagation();
                  emit('close', e);
                },
              },
              h(X, { size: 14 }),
            )
          : null,
      ]);
  },
});
