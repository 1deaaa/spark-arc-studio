import { describe, expect, it } from 'vitest';
import { mount } from '@vue/test-utils';
import { h } from 'vue';
import SparkLoaderAnimation from '../SparkLoaderAnimation.vue';

describe('纸上微光', () => {
  it('换色与进度刷新保留原画和落墨位置，装饰不打断读屏', async () => {
    const view = mount(SparkLoaderAnimation, { attrs: { style: '--spark-primary:#376799' } });
    const before = view.get('svg').html();
    await view.setProps({ style: '--spark-primary:#ab5685' });
    expect(view.attributes('aria-hidden')).toBe('true');
    expect(view.get('svg').html()).toBe(before);
    expect(view.findAll('stop').some(stop => stop.attributes('stop-color')?.includes('var('))).toBe(true);
    expect(view.findAll('[stop-color="transparent"]')).toHaveLength(0);
    view.unmount();
  });

  it('连续加载不重复，一轮内能看全画稿', () => {
    const scenes = Array.from({length: 9}, () => {
      const view = mount(SparkLoaderAnimation);
      const scene = view.get('svg').attributes('data-illustration');
      view.unmount();
      return scene;
    });
    expect(new Set(scenes)).toEqual(new Set(['quill', 'crane', 'sail']));
    expect(scenes.every((item,i) => !i || item !== scenes[i-1])).toBe(true);
  });

  it('并存的遮罩各自引用本地画材，画材编号互不冲突', () => {
    const view = mount({ render: () => h('div', [h(SparkLoaderAnimation), h(SparkLoaderAnimation)]) });
    const used = new Set<string>();
    for (const svg of view.findAll('svg')) {
      const ids = svg.findAll('[id]').map(node => node.element.id);
      for (const ref of svg.html().matchAll(/(?:url\(#|href="#)([\w-]+)/g)) {
        expect(ids).toContain(ref[1]);
        expect(used.has(ref[1])).toBe(false);
      }
      ids.forEach(id => used.add(id));
    }
    expect(used.size).toBeGreaterThan(0);
    view.unmount();
  });
});
