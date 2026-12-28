import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { mount } from '@vue/test-utils';
import { createI18n } from 'vue-i18n';
import { describe, expect, it } from 'vitest';
import zhCN from '@/i18n/locales/zh-CN';
import WorldviewMarkdownEditor from '../WorldviewMarkdownEditor.vue';

function mountEditor(markdown: string) {
  const i18n = createI18n({
    legacy: false,
    locale: 'zh-CN',
    messages: { 'zh-CN': zhCN },
  });
  return mount(WorldviewMarkdownEditor, {
    props: {
      modelValue: markdown,
      saveStatus: 'saved',
    },
    global: { plugins: [i18n] },
  });
}

describe('世界观可视化编辑器', () => {
  it('模块栏宽度由整列中最宽的模块项决定', () => {
    const source = readFileSync(
      resolve(process.cwd(), 'src/components/lorebook/WorldviewMarkdownEditor.vue'),
      'utf-8',
    );

    expect(source).toMatch(
      /\.workbench-main\s*\{[^}]*grid-template-columns:\s*max-content\s+minmax\(0,\s*1fr\)/s,
    );
    expect(source).not.toMatch(/grid-template-columns:\s*minmax\((?:124|96)px,\s*0\.\d+fr\)/);
  });

  it('将二级标题显示为模块，并把字段列表显示为表单', () => {
    const wrapper = mountEditor('# 世界设定\n\n## 战力体系\n\n- 力量来源：灵气\n- 使用代价：寿命');
    expect(wrapper.findAll('.section-nav-item')).toHaveLength(1);
    expect(wrapper.find('.section-nav-item').text()).toContain('战力体系');
    expect(wrapper.findAll('.field-row')).toHaveLength(2);
    expect(wrapper.find('.field-editor').text()).toContain('力量来源');
    expect(wrapper.find('.raw-source-collapse').exists()).toBe(true);
  });

  it('旧版纯文本保持为完整的未分组正文', () => {
    const markdown = '# 世界设定\n\n- 这仍然只是旧版自由文本：需要完整保留\n\n普通段落。';
    const wrapper = mountEditor(markdown);
    expect(wrapper.find('.section-nav-item').text()).toContain('未分组设定');
    expect(wrapper.findAll('.field-row')).toHaveLength(0);
    expect((wrapper.find('.section-prose-input textarea').element as HTMLTextAreaElement).value).toBe(markdown);
  });
});

it('资料卡的选项能写回，关联能回访，失效值与陌生字段保留', async () => {
  const markdown = '## 送信\n- 道具 ↗：纸伞\n- 路线 〔主线 | 支线〕：旧选项\n- 其他〔扩展〕：未定义\n\n## 纸伞\n纸面沾着雨。';
  const view = mountEditor(markdown);
  expect(view.text()).toContain('旧选项');
  await view.setProps({ modelValue:markdown.replace('## 纸伞','## 雨伞') });
  expect(view.text()).toContain('2 处设定待核对');
  await view.setProps({ modelValue:markdown });
  await view.get('select[aria-label="路线"]').setValue('支线');
  const text = view.emitted('update:modelValue')![0][0] as string;
  expect(text).toContain('路线 〔主线 | 支线〕： 支线');
  expect(text).toContain('其他〔扩展〕：未定义');
  await view.setProps({ modelValue:text });
  await view.get('button[aria-label="查看关联模块"]').trigger('click');
  expect(view.text()).toContain('被 1 个模块引用');
  await view.findAll('button').find(b=>b.text()==='送信')!.trigger('click');
  await view.setProps({ modelValue:text.replace('## 纸伞','## 雨伞') });
  expect(view.text()).toContain('引用目标缺失');
  expect(view.text()).toContain('1 处设定待核对');
  expect(view.text()).toContain('纸伞');
  view.unmount();
});

it('设定改名只更新选中的关联，同名正文、旧称、缩进与换行保留', async () => {
  const text = '## 纸伞\r\n纸伞被风吹走。\r\n## 夏天\r\n  * 证物 ↗: 纸伞  \r\n- 旧称 ↗：纸伞\r\n- 目击：纸伞';
  const view = mountEditor(text);
  const dialog = view.get('dialog[aria-label="更改设定名称"]').element as HTMLDialogElement;
  dialog.showModal = () => { dialog.open=true; };
  dialog.close = () => { dialog.open=false; };
  await view.get('button[aria-label*="更名"]').trigger('click');
  const input = view.get('dialog input');
  await input.setValue('夏天');
  expect(view.get('dialog button[type=submit]').attributes('disabled')).toBeDefined();
  await input.setValue('红伞');
  await view.findAll('dialog input[type=checkbox]')[1].setValue(false);
  expect(view.emitted('update:modelValue')).toBeUndefined();
  await view.get('dialog form').trigger('submit');
  expect(view.emitted('update:modelValue')).toEqual([[text.replace('## 纸伞','## 红伞').replace('↗: 纸伞','↗: 红伞')]]);
  view.unmount();
});
