import { describe, expect, it } from 'vitest';
import { layoutAlternatives, createTrail, describePoint, encodeCard, jumpFromHistory, readCard, replayTrail } from '../playtestCard';
import { restoreSceneCues } from '@/utils/scriptProgress';

const stories = [{ scene_name: '雾港', dlg: [{ opt: [
  { optn: '离岸', dia: [{ txt: '未走过的结局' }] },
  { optn: '留下', dia: [{ opt: [{ optn: '读信', dia: [{ txt: '潮水来了', thought: '私有构思' }] }] }] },
] }] }];
const point = { sceneIndex: 0, dialogueIndex: 0, branch: [{ via: 1, index: 0 }, { via: 0, index: 0 }] };

describe('试玩反馈卡', () => {
  it('同一幕可分别隔离画幅与字号，不伪造两端差异',()=>{
    const reader={format:'portrait' as const,scale:130};
    const local={format:'wide' as const,scale:100};
    expect(layoutAlternatives(reader,local)).toEqual([
      {key:'local',layout:local},
      {key:'formatOnly',layout:{format:'wide',scale:130}},
      {key:'scaleOnly',layout:{format:'portrait',scale:100}},
    ]);
    expect(layoutAlternatives(reader,{...reader,scale:100})).toEqual([
      {key:'local',layout:{format:'portrait',scale:100}},
    ]);
    expect(layoutAlternatives(reader,reader)).toEqual([
      {key:'opposite',layout:{format:'wide',scale:130}},
    ]);
  });
  it('排版仅带方向和播放器字号，拒绝异常值且与路线开关独立',()=>{
    const layout={format:'portrait' as const,scale:130,device:'不传'};
    const raw=encodeCard('snapshot',point,'staging','','潮水来了',undefined,layout);
    const data=JSON.parse(raw);
    expect(data.layout).toEqual({format:'portrait',scale:130});
    expect(data.trail).toBeUndefined();
    expect(readCard(JSON.stringify({...data,layout}),'snapshot',stories)).toMatchObject({layout:data.layout});
    expect(JSON.stringify(readCard(JSON.stringify({...data,layout}),'snapshot',stories))).not.toContain('不传');
    for (const invalid of [null,{}, {...layout,scale:500},{...layout,format:'custom'}]) {
      expect(readCard(JSON.stringify({...data,layout:invalid}),'snapshot',stories)).toBeNull();
    }
  });
  it('只携带当前分支的位置和节选，从原快照恢复选择，不携带分支树或玩家历史', () => {
    const view = describePoint(stories, point)!;
    const raw = encodeCard('snapshot', { ...point, branch: point.branch.map(b => ({ ...b, list: stories })) },
      'logic', '舟还没来', view.quote);
    expect(raw).not.toMatch(/未走过|私有构思|留下|读信/);
    expect(readCard(raw, 'snapshot', stories)).toEqual({
      point, kind: 'logic', note: '舟还没来', scene: '雾港', choices: ['留下', '读信'], quote: '潮水来了',
    });
    expect(readCard(raw, 'other', stories)).toBe('mismatch');
    expect(readCard(raw.replace('潮水来了', '改写'), 'snapshot', stories)).toBeNull();
  });

  it('主动附上选择后，汇合与重复进入仍可区分，回放位置须与反馈一致', () => {
    const data = [{ scene_name:'码头', dlg: [
      { txt:'你走吗？', opt:[{ optn:'回头', dia:[{ txt:'又回来了', next:'码头' }] }, { optn:'上船' }] },
      { txt:'开船', thought:'私有', act:{ signal:'鸣笛' } },
    ] }];
    const start = { sceneIndex:0, dialogueIndex:0, branch:[] };
    const last = { ...start, dialogueIndex:1 };
    const trail = createTrail();
    trail.record(start, 0);
    trail.record({ ...start, branch:[{via:0, index:0}] }, null);
    trail.record(start, 1);
    const raw = encodeCard('same', last, 'logic', '疑问', '开船', trail.capture());
    expect(raw).not.toMatch(/私有|鸣笛|又回来了|回头|上船/);
    const card = readCard(raw, 'same', data);
    if (!card || card === 'mismatch') throw new Error('无法核对');
    expect(card.history?.map(row => [row.visit, row.choice])).toEqual([
      [1,'回头'],[1,undefined],[2,'上船'],[1,undefined],
    ]);
    expect(jumpFromHistory(card.history!,1).choices).toEqual([0]);
    expect(jumpFromHistory(card.history!,2).choices).toEqual([]);
    expect(jumpFromHistory(card.history!,3).choices).toEqual([1]);
    for (const steps of [[0], [1, 1], [null], [999], ['0'], Array(1025).fill(1)]) {
      const invalid = JSON.parse(raw);
      invalid.trail.steps = steps;
      expect(readCard(JSON.stringify(invalid), 'same', data)).toBeNull();
    }
    trail.reset();
    expect(trail.capture()).toBeUndefined();
  });

  it('回访使用已核对的选择恢复画面，半途开始的路线不补猜，单点卡不带选择',()=>{
    const data=[{dlg:[{txt:'开头'},{txt:'转身',opt:[{dia:[{txt:'落雪',show:{illustration:'snow'}}]}]},{txt:'尾声'}]}];
    const start={sceneIndex:0,dialogueIndex:0,branch:[]};
    const end={...start,dialogueIndex:2};
    const history=replayTrail(data,{start,steps:[null,0,null]},end)!;
    const jump=jumpFromHistory(history,3);
    expect(restoreSceneCues(data[0],{...jump,revision:'r',updatedAt:0,visitedSceneIndexes:[]})).toEqual([{illustration:'snow'}]);
    expect(jumpFromHistory(history.slice(1),2).choices).toBeUndefined();
    expect(JSON.parse(encodeCard('r',jump,'logic','','尾声')).point).toEqual(end);
  });

  it('越界或损坏的分支不回退到主线', () => {
    const raw = encodeCard('snap', { ...point, branch: [{ via: 5, index: 0 }] }, 'blocked', '', '');
    expect(readCard(raw, 'snap', stories)).toBeNull();
    expect(readCard('not json', 'snap', stories)).toBeNull();
  });
});
