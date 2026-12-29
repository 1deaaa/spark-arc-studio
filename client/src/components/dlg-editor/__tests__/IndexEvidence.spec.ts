import {flushPromises,mount} from '@vue/test-utils';
import {expect,it,vi} from 'vitest';
import {fetchWithAuth} from '@/services/apiClient';
import IndexEvidence from '../IndexEvidence.vue';

vi.mock('vue-i18n',()=>({useI18n:()=>({t:(key:string)=>key})}));
vi.mock('@/services/apiClient',()=>({fetchWithAuth:vi.fn()}));

it('按需查图谱，只展示本项目的来源变化，错误时撤掉旧证据',async()=>{
  const send=vi.mocked(fetchWithAuth);
  const data={projectName:'海港',enabled:true,graph_ready:true,metadata_ready:true,needs_rebuild:true,
    build_state:{status:'stale'},source_changes:{unprocessed_sources:{count:1,titles:['旧城.md']},added_files:{count:2,titles:['渡口.md']}}};
  send.mockResolvedValueOnce(Response.json(data)).mockResolvedValueOnce(Response.json({...data,projectName:'别处'}));
  const view=mount(IndexEvidence,{props:{project:'海港',semantic:{changed_files:{count:1,titles:['海.md']}}}});
  expect(view.text()).toContain('海.md');
  expect(send).not.toHaveBeenCalled();
  await view.get('button').trigger('click');
  await flushPromises();
  expect(send).toHaveBeenCalledWith('/api/graphrag/status?projectName='+encodeURIComponent('海港'));
  expect(view.text()).toContain('渡口.md');
  expect(view.text()).toContain('旧城.md');
  expect(view.get('summary').text()).toContain('sourceReview.limited');
  expect(view.text()).toContain('sourceReview.others');
  await view.get('button').trigger('click');
  await flushPromises();
  expect(view.text()).not.toContain('渡口.md');
  expect(view.get('summary').text()).not.toContain('sourceReview.limited');
  expect(view.text()).toContain('sourceReview.unknown');
  view.unmount();
});
