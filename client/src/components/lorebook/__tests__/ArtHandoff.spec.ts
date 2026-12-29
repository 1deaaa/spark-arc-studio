import { flushPromises, mount } from '@vue/test-utils';
import { describe, expect, it, vi } from 'vitest';
import { previewArt, type ArtProof } from '@/services/presentationService';
import ArtHandoff from '@/components/share/ArtHandoff.vue';
import ProfileSpriteProof from '../ProfileSpriteProof.vue';
import { findImageReferences } from '@/services/sceneReferences';

vi.mock('@/services/presentationService', () => ({ previewArt: vi.fn() }));
vi.mock('vue-i18n', () => ({ useI18n: () => ({ t: (key:string) => key }) }));
vi.mock('@/services/sceneReferences', () => ({ findImageReferences: vi.fn() }));

describe('人物立绘与外部绘图', () => {
  it('展开才查用图，切换旧版取消上一个请求，使用清单键', async () => {
    vi.mocked(findImageReferences).mockImplementation(() => new Promise(() => {}));
    const base = { type: 'character_sprite', characterId: '1', expression: 'default' };
    const view = mount(ProfileSpriteProof, { props: {
      project:'夜渡', character:{id:1, name:'小雨'}, assets:{
        older:{...base, id:'legacy', createdAt:'2026-01-01'},
        newer:{...base, id:'fresh', createdAt:'2026-03-01'},
      },
    } });
    expect(findImageReferences).not.toHaveBeenCalled();
    await view.get('button').trigger('click');
    expect(vi.mocked(findImageReferences).mock.calls[0].slice(0,2)).toEqual(['夜渡','newer']);
    await view.get('[aria-pressed="false"]').trigger('click');
    expect(vi.mocked(findImageReferences).mock.calls[0][3]?.aborted).toBe(true);
    expect(vi.mocked(findImageReferences).mock.calls[1][1]).toBe('older');
    view.unmount();
  });

  it('只在核对时请求已存资料，切换纯文字后旧画面迟到也不能替换新要求', async () => {
    let finish!: (proof: ArtProof) => void;
    const preview = vi.mocked(previewArt);
    preview.mockImplementationOnce(() => new Promise(resolve => {finish = resolve;}));
    const view = mount(ArtHandoff, {props: {project:'夜渡', kinds:['character_sprite'] as const,
      prompt:'披肩', characterIds:['1'], references:[{assetId:'face',role:'character'}]}});
    expect(preview).not.toHaveBeenCalled();
    const check = () => view.findAll('button').find(b => b.text() === 'artProof.check')!.trigger('click');
    await check();
    const [project, request, signal] = preview.mock.calls[0];
    expect([project, request.referenceAssets]).toEqual(['夜渡', [{assetId:'face',role:'character'}]]);
    await view.get('input[type=checkbox]').setValue(true);
    expect(signal.aborted).toBe(true);
    const result: ArtProof = {prompt:'最终要求', characters:[{name:'灯',id:'1',hasProfile:true}],
      size:'1024x1536',styleText:'干笔飞白',references:[],omittedReferences:['face'],imagesAttached:false,status:'brief_only'};
    preview.mockResolvedValueOnce(result);
    await check();
    await view.get('[aria-expanded]').trigger('click');
    const message=(view.get('textarea').element as HTMLTextAreaElement).value;
    expect(JSON.parse(message.slice(message.indexOf('{')))).toEqual(preview.mock.calls[1][1]);
    expect(preview.mock.calls[1][1]).toEqual({assetType:'character_sprite',prompt:'披肩',characterIds:['1'],useReferences:false});
    finish({...result, styleText:'旧风格'});
    await flushPromises();
    expect(view.text()).toContain('干笔飞白');
    expect(view.text()).not.toContain('旧风格');
    await view.setProps({project:'另外一部'});
    expect(view.text()).not.toContain('干笔飞白');
    view.unmount();
  });

  it('场景委托只给整镜带入角色，不向空背景附带人物', async () => {
    const view = mount(ArtHandoff, { props: {project:'夜渡', kinds:['background','scene_illustration'] as const,
      prompt:' 雨夜 ', characterIds:['7','7']} });
    await view.get('[aria-expanded]').trigger('click');
    const preview = () => (view.get('textarea').element as HTMLTextAreaElement).value;
    const input = () => JSON.parse(preview().slice(preview().indexOf('{')));
    expect(input()).toEqual({assetType:'background',prompt:'雨夜'});
    await view.get('select').setValue('scene_illustration');
    expect(input().characterIds).toEqual(['7']);
    await view.setProps({project:'长街', prompt:''});
    expect(view.find('textarea').exists()).toBe(false);
    expect(view.get('button').attributes('disabled')).toBeDefined();
  });
});
