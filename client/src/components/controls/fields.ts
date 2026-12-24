import { defineComponent, h, inject, provide, ref } from 'vue';
import { UiTag } from './actions';
import { Minus, Plus } from '@lucide/vue';
export const UiInputNumber = defineComponent({
  props: {
    value: [Number, null],
    disabled: Boolean,
    showButton: { type: Boolean, default: true },
    min: Number,
    max: Number,
    precision: Number,
    step: { type: Number, default: 1 },
    placeholder: String,
    size: String,
    clearable: Boolean,
  },
  emits: ['update:value'],
  setup(p, { emit }) {
    const commit = (v: number) => {
      if (Number.isFinite(v))
        emit(
          'update:value',
          Math.min(
            p.max ?? Infinity,
            Math.max(p.min ?? -Infinity, p.precision == null ? v : +v.toFixed(p.precision)),
          ),
        );
    };
    const step = (d: number) =>
      p.showButton
        ? h(
            'button',
            {
              type: 'button',
              disabled: p.disabled,
              onClick: () => commit(+((p.value ?? 0) + d * p.step).toPrecision(13)),
            },
            h(d > 0 ? Plus : Minus, { size: 14 }),
          )
        : null;
    return () =>
      h('div', { class: 'ui-number' }, [
        step(-1),
        h('input', {
          type: 'number',
          min: p.min,
          max: p.max,
          step: p.step,
          disabled: p.disabled,
          value: p.value,
          placeholder: p.placeholder,
          onInput: (e: Event) => {
            const el = e.target as HTMLInputElement;
            if (el.value === '') {
              if (p.clearable) emit('update:value', null);
            } else if (el.valueAsNumber >= (p.min ?? -Infinity) && el.valueAsNumber <= (p.max ?? Infinity))
              commit(el.valueAsNumber);
          },
          onBlur: (e: Event) => {
            const el = e.target as HTMLInputElement;
            if (el.value) commit(el.valueAsNumber);
            el.value = String(p.value ?? '');
          },
        }),
        step(1),
      ]);
  },
});
const radio = Symbol();
export const UiRadioGroup = defineComponent({
  props: ['value', 'name'],
  emits: ['update:value'],
  setup(p, { emit, slots }) {
    provide(radio, { p, emit });
    return () => h('div', { class: 'ui-radio-group' }, slots.default?.());
  },
});
export const UiRadio = defineComponent({
  props: ['value'],
  setup(p, { slots }) {
    const group = inject<any>(radio);
    return () =>
      h('label', { class: 'ui-choice' }, [
        h('input', {
          type: 'radio',
          name: group.p.name,
          checked: p.value === group.p.value,
          onChange: () => group.emit('update:value', p.value),
        }),
        slots.default?.(),
      ]);
  },
});
export const UiRadioButton = UiRadio;
export const UiColorPicker = defineComponent({
  props: ['value', 'showAlpha', 'modes'],
  emits: ['update:value'],
  setup(p, { emit }) {
    return () =>
      h('input', {
        type: 'color',
        class: 'ui-color-picker',
        value: p.value,
        onInput: (e: Event) => emit('update:value', (e.target as HTMLInputElement).value),
      });
  },
});
export const UiDynamicTags = defineComponent({
  props: ['value'],
  emits: ['update:value'],
  setup(p, { emit }) {
    const draft = ref('');
    function add() {
      const name = draft.value.trim();
      if (name && !p.value.includes(name)) emit('update:value', [...p.value, name]);
      draft.value = '';
    }
    return () =>
      h('div', { class: 'ui-space' }, [
        ...p.value.map((name: string) =>
          h(
            UiTag,
            {
              closable: true,
              onClose: () =>
                emit(
                  'update:value',
                  p.value.filter((v) => v !== name),
                ),
            },
            () => name,
          ),
        ),
        h('input', {
          value: draft.value,
          onInput: (e) => (draft.value = (e.target as HTMLInputElement).value),
          onBlur: add,
          onKeydown: (e: KeyboardEvent) => {
            if (e.key === 'Enter' && !e.isComposing) {
              e.preventDefault();
              add();
            }
          },
        }),
      ]);
  },
});
export interface UploadCustomRequestOptions {
  file: { file: File };
  onFinish: () => void;
  onError: () => void;
}
export const UiUpload = defineComponent({
  props: ['customRequest', 'accept', 'showFileList'],
  setup(p, { slots }) {
    const el = ref<HTMLInputElement>();
    return () =>
      h('div', [
        h('input', {
          hidden: true,
          type: 'file',
          accept: p.accept,
          ref: el,
          onChange: () => {
            const file = el.value?.files?.[0];
            if (file) {
              const reset = () => {
                if (el.value) el.value.value = '';
              };
              p.customRequest({ file: { file }, onFinish: reset, onError: reset });
            }
          },
        }),
        h('span', { onClick: () => el.value?.click() }, slots.default?.()),
      ]);
  },
});
