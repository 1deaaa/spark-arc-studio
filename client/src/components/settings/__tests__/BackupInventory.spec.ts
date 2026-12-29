import {mount,flushPromises} from '@vue/test-utils';
import {expect,it,vi} from 'vitest';
import BackupInventory from '../BackupInventory.vue';
import {fetchWithAuth} from '@/services/api';
import {downloadBlob} from '@/utils/downloadBlob';

vi.mock('@/services/api',()=>({fetchWithAuth:vi.fn()}));
vi.mock('@/utils/downloadBlob',()=>({downloadBlob:vi.fn()}));
vi.mock('vue-i18n',()=>({useI18n:()=>({t:(key:string)=>key,locale:{value:'zh-CN'}})}));
vi.mock('@/components/controls',()=>({UiButton:{template:'<button><slot/></button>'}}));

it('主动盘点后下载同一份报告，重查失败不沿用旧结论',async()=>{
  const volume={status:'partial',files:2,bytes:45,index_files:1,index_bytes:12};
  const database={backend:'sqlite',status:'readable'};
  const data={format:'sparkarc.backup-inventory.v1',checked_at:new Date().toISOString(),key:'not_found',
    platform:database,matchbox:database,site:volume,works:volume,shares:volume,component:volume};
  const send=vi.mocked(fetchWithAuth).mockResolvedValueOnce(Response.json(data))
    .mockResolvedValueOnce(new Response(null,{status:403}));
  const view=mount(BackupInventory);
  expect(send).not.toHaveBeenCalled();
  await view.get('button').trigger('click');
  await flushPromises();
  expect(view.text()).toContain('backupInventory.partial');
  expect(view.text()).toContain('backupInventory.not_found');
  await view.findAll('button')[1].trigger('click');
  expect(send).toHaveBeenCalledTimes(1);
  expect(downloadBlob).toHaveBeenCalledOnce();
  await view.get('button').trigger('click');
  await flushPromises();
  expect(view.text()).not.toContain('backupInventory.save');
  expect(view.get('[role="alert"]').text()).toContain('backupInventory.failed');
  view.unmount();
});
