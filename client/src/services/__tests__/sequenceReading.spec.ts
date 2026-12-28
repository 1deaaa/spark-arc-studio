import {expect,it,vi} from 'vitest';
import {playTrial,type GameTrial} from '../gameTrial';
import {compileSequence,parseSequence} from '../ideaSequence';
import {sequenceLetter} from '../sequenceReading';
import {checkedCopy} from '../readingBatch';
import {letterEdition} from '../readingLetter';
import story from '../../examples/linked-scenes/zh-CN.sequence.json';

vi.mock('../gameTrial',async original=>({...await original<typeof import('../gameTrial')>(),playTrial:vi.fn()}));

const sequence=compileSequence(parseSequence(story));
const routes=sequence.routes.filter(route=>route.ending);
function trial(route:typeof routes[number]) {
  return {
    status:'end',package:{source_map:{locations:[{line:2},{line:5},{line:9}]},lines:['雨夜。','门前。',route.ending].map((text,i)=>({
      speaker:'我',text,scene:'不公开的场景',actions:[{name:'secret',args:['内部参数']}],
      choices:i<2?[{label:route.choices[i],to:i+1},{label:'未选的选项',to:3}]:[],
    }))},
    counters:Object.fromEntries(route.counters.map(({key,value})=>[key,value])),
    visits:[0,1,2].map(at=>({at,choices:at,events:at===2?route.events?.length:0})),
  } as unknown as GameTrial;
}

it('只交出勾选的路线，顺序跟随原作，重新缩到单条时也不带其他结局',async()=>{
  vi.mocked(playTrial).mockResolvedValueOnce(trial(routes[1])).mockResolvedValueOnce(trial(routes[2]));
  const {copy,paths}=await sequenceLetter(sequence,[routes[2].id,routes[1].id],new AbortController().signal);
  expect(paths.map(p=>p.route.id)).toEqual([routes[1].id,routes[2].id]);
  expect(paths[0].offsets).toEqual([0,1,2]);
  expect(paths[0].positions[2]).toMatchObject({step:2,line:9,route:routes[1].id,choices:2});
  expect(copy.branches[0].turns?.map(turn=>turn.at)).toEqual([0,1]);
  for (const hidden of [routes[0].ending!,routes[0].choices[1],'未选的选项','不公开的场景','内部参数','counters',routes[1].id])
    expect(JSON.stringify(copy)).not.toContain(hidden);
  const one=letterEdition(copy,'only:'+copy.branches[0].label)!;
  expect(one.indices).toEqual([0]);
  expect(JSON.stringify(one.copy)).not.toContain(routes[2].choices[0]);
  expect(checkedCopy(one.copy)).toEqual(one.copy);
});

it('等待中、状态不符或同一选项通往不同前文时拒绝出信',async()=>{
  const signal=new AbortController().signal;
  await expect(sequenceLetter(sequence,[sequence.routes[0].id],signal)).rejects.toThrow('invalid_selection');
  vi.mocked(playTrial).mockResolvedValueOnce({...trial(routes[0]),counters:{}});
  await expect(sequenceLetter(sequence,[routes[0].id],signal)).rejects.toThrow('route_mismatch');
  const changed=trial(routes[1]);
  changed.package.lines[1].text='不同的前文';
  vi.mocked(playTrial).mockResolvedValueOnce(trial(routes[0])).mockResolvedValueOnce(changed);
  await expect(sequenceLetter(sequence,[routes[0].id,routes[1].id],signal)).rejects.toThrow('ambiguous_path');
});
