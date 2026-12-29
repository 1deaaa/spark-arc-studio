import {mount,flushPromises} from '@vue/test-utils';
import {expect,it,vi} from 'vitest';
import {parseInventory,compareInventory} from '@/services/backupInventory';
import BackupInventory from '../BackupInventory.vue';
import {fetchWithAuth} from '@/services/api';
import {downloadBlob} from '@/utils/downloadBlob';

vi.mock('@/services/api',()=>({fetchWithAuth:vi.fn()}));
vi.mock('@/utils/downloadBlob',()=>({downloadBlob:vi.fn()}));
vi.mock('vue-i18n',()=>({useI18n:()=>({t:(key:string)=>key,locale:{value:'zh-CN'}})}));
vi.mock('@/components/controls',()=>({UiButton:{template:'<button><slot/></button>'}}));

it('把索引增长和原稿减少分开，拒绝多余字段和不可能的计数',()=>{
  const volume={status:'listed',files:4,bytes:40,index_files:0,index_bytes:0};
  const db={status:'readable',backend:'sqlite'};
  const report={format:'sparkarc.backup-inventory.v1',checked_at:new Date().toISOString(),key:'configured',
    platform:db,matchbox:db,site:volume,works:volume,shares:volume,component:volume};
  const a=parseInventory(report);
  const b=parseInventory({...report,works:{...volume,index_files:2,index_bytes:10},
    shares:{...volume,status:'partial'}});
  expect(compareInventory(a,b).map(row=>[row.name,row.kind])).toEqual([
    ['works','lost'],['derived','gain'],['shares','unverified'],
  ]);
  expect(()=>parseInventory({...report,owner:'名字'})).toThrow();
  expect(()=>parseInventory({...report,works:{...volume,index_files:8}})).toThrow();
});

it('主动盘点后下载同一份报告，重查失败不沿用旧结论',async()=>{
  const volume={status:'partial',files:2,bytes:45,index_files:0,index_bytes:0};
  const database={backend:'sqlite',status:'readable'};
  const data={format:'sparkarc.backup-inventory.v1',checked_at:new Date().toISOString(),key:'not_found',
    platform:database,matchbox:database,site:volume,works:{...volume,index_files:1,index_bytes:12},shares:volume,component:volume};
  const send=vi.mocked(fetchWithAuth).mockResolvedValueOnce(Response.json(data))
    .mockResolvedValueOnce(new Response(null,{status:403}));
  const view=mount(BackupInventory);
  expect(send).not.toHaveBeenCalled();
  await view.get('button').trigger('click');
  await flushPromises();
  expect(view.text()).toContain('backupInventory.partial');
  expect(view.text()).toContain('backupInventory.not_found');
  await view.findAll('button')[1].trigger('click');
  await view.get('.compare').trigger('drop',{dataTransfer:{files:[{size:1024,text:async()=>JSON.stringify(data)}]}});
  await flushPromises();
  expect(view.text()).toContain('backupInventory.unverified');
  expect(send).toHaveBeenCalledTimes(1);
  expect(downloadBlob).toHaveBeenCalledOnce();
  await view.get('button').trigger('click');
  await flushPromises();
  expect(view.text()).not.toContain('backupInventory.save');
  expect(view.get('[role="alert"]').text()).toContain('backupInventory.failed');
  view.unmount();
});
