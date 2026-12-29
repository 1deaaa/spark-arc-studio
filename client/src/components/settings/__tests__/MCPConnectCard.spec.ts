import { flushPromises, mount } from '@vue/test-utils';
import { createPinia } from 'pinia';
import { vi } from 'vitest';
import { fetchWithAuth } from '@/services/apiClient';
import MCPConnectCard from '../MCPConnectCard.vue';
import { useProjectStore } from '@/components/stores/projectStore';

vi.mock('vue-i18n',()=>({useI18n:()=>({t:(key:string,values?:Record<string,string>)=>key+(values?.project ?? '')+(values?.kind ?? '')})}));
vi.mock('@/services/apiClient',()=>({fetchWithAuth:vi.fn(),resolveApiUrl:(path:string)=>path}));
vi.mock('@/components/dlg-editor/ChangeReview.vue',()=>({default:{template:'<span />'}}));
vi.mock('@/components/stores/projectStore',async()=>{
  const { reactive }=await import('vue');
  const project=reactive({_currentProject:'灯塔',get currentProject(){return this._currentProject}});
  return {useProjectStore:()=>project};
});
import { readFileSync } from 'node:fs';
import { resolve } from 'node:path';
import { describe, expect, it } from 'vitest';

const readSource = (relativePath: string) =>
  readFileSync(resolve(process.cwd(), relativePath), 'utf8');

describe('MCP 连接配置契约', () => {
  it('共享配置卡生成一个统一的 Streamable HTTP 端点', () => {
    const source = readSource('src/components/settings/MCPConnectCard.vue');

    expect(source).toContain('/api/mcp/');
    expect(source).toContain('/api/mcp/control/');
    expect(source).toContain('"spark-arc"');
    expect(source).not.toContain('"spark-inspiration"');
    expect(source).not.toContain('"spark-control"');
    expect(source).toContain('mcpLegacyControlUrl');
    expect(source.match(/"type": "http"/g)).toHaveLength(1);
    expect(source).not.toContain('"type": "sse"');
  });

  it('桌面仪表盘与移动端 AI 管理复用同一配置卡', () => {
    const dashboard = readSource('src/views/Dashboard/DashboardDesktop.vue');
    const mobileEngine = readSource('src/views/Engine/EngineMobile.vue');

    expect(dashboard).toContain('<MCPConnectCard />');
    expect(mobileEngine).toContain('<MCPConnectCard />');
  });
});

it('交接不读取密钥，只有主动复制配置才取凭据，换项目清空委托',async()=>{
  const clipboard=vi.fn().mockResolvedValue(undefined);
  const original=Object.getOwnPropertyDescriptor(navigator,'clipboard');
  Object.defineProperty(navigator,'clipboard',{value:{writeText:clipboard},configurable:true});
  const secret='fixture-only';
  vi.mocked(fetchWithAuth).mockImplementation(async endpoint=>Response.json(
    endpoint.endsWith('/status') ? {success:true,configured:true} : {success:true,key:secret}
  ));
  const view=mount(MCPConnectCard,{global:{plugins:[createPinia()]}});
  try {
    const input=view.get('textarea');
    await input.setValue('查一下第一章');
    await view.get('.actions button').trigger('click');
    await flushPromises();
    expect(clipboard.mock.calls[0][0]).toContain('查一下第一章');
    expect(fetchWithAuth).not.toHaveBeenCalled();
    const art=view.findAll('button').find(button=>button.text()==='handoffDesk.art');
    await art!.trigger('click');
    await view.get('select').setValue('character_sprite');
    await view.get('textarea').setValue('保留围巾');
    await view.get('.actions button').trigger('click');
    await flushPromises();
    const brief=clipboard.mock.calls.at(-1)?.[0];
    expect(brief).toContain('灯塔');
    expect(brief).toContain('character_sprite');
    expect(brief).toContain('保留围巾');
    expect(brief).not.toContain('查一下第一章');
    expect(fetchWithAuth).not.toHaveBeenCalled();
    const settings=view.get('details');
    (settings.element as HTMLDetailsElement).open=true;
    await settings.trigger('toggle');
    await flushPromises();
    expect(vi.mocked(fetchWithAuth).mock.calls.every(([path])=>path.endsWith('/status'))).toBe(true);
    const copy=view.findAll('button').find(button=>button.text().includes('handoffDesk.copyConfig'));
    await copy!.trigger('click');
    await flushPromises();
    expect(clipboard.mock.calls.at(-1)?.[0]).toContain(secret);
    expect(view.html()).not.toContain(secret);
    useProjectStore()._currentProject='长街';
    await flushPromises();
    expect((view.get('textarea').element as HTMLTextAreaElement).value).toBe('');
    expect((view.get('select').element as HTMLSelectElement).value).toBe('background');
    await view.findAll('button').find(button=>button.text()==='handoffDesk.novel')!.trigger('click');
    expect((view.get('textarea').element as HTMLTextAreaElement).value).toBe('');
  } finally {
    view.unmount();
    if (original) Object.defineProperty(navigator,'clipboard',original);
    else Reflect.deleteProperty(navigator,'clipboard');
  }
});
