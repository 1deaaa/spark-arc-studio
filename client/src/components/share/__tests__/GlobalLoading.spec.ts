import { defineComponent, nextTick } from 'vue';
import { mount } from '@vue/test-utils';
import { createI18n } from 'vue-i18n';
import zh from '@/i18n/locales/zh-CN';
import en from '@/i18n/locales/en-US';
import bus from '@/eventBus';
import GlobalLoading from '../GlobalLoading.vue';

const SparkLoaderAnimationStub = defineComponent({
  name: 'SparkLoaderAnimation',
  template: '<div class="loader-probe" />',
});

const NButtonStub = defineComponent({
  name: 'UiButton',
  emits: ['click'],
  template: '<button class="cancel-probe" @click="$emit(\'click\')"><slot /></button>',
});

describe('全局加载遮罩目标过滤', () => {
  it('作用域级遮罩接收带目标的可取消任务', async () => {
    const i18n = createI18n({legacy:false,locale:'zh-CN',messages:{'zh-CN':zh,'en-US':en}});
    const wrapper = mount(GlobalLoading, {
      attachTo: document.body,
      props: { scope: 'production' },
      global: {
        plugins: [i18n],
        stubs: {
          SparkLoaderAnimation: SparkLoaderAnimationStub,
          UiButton: NButtonStub,
        },
      },
    });

    bus.emit('global-loading', {
      show: true,
      scope: 'production',
      target: 'visual-illustrations',
      text: '正在生成插图',
      canCancel: true,
    });
    await nextTick();

    expect(wrapper.find('.loading-overlay').exists()).toBe(true);
    expect(wrapper.text()).toContain('取消生成');

    const cancel = wrapper.get('button').element;
    cancel.focus();
    i18n.global.locale.value='en-US';
    bus.emit('global-loading', { show:true, scope:'production', canCancel:true, progress:'第一章' });
    await nextTick();
    await nextTick();
    expect(document.activeElement).toBe(cancel);
    expect(wrapper.text()).toContain('第一章');
    expect(cancel.textContent).toContain('Cancel generation');
    wrapper.unmount();
  });
});
