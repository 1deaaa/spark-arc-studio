import { describe, expect, it } from 'vitest';
import { excerptArtSource, affectedLock, advanceFrame, excerptFrames, replacePictures, pictureRuns, compileExcerpt, excerptRows, planExcerptImage } from '../excerptScene';
import { advanceReplay, startReplay } from '../arcReplay';

describe('选段改编', () => {
  it('绘图仅继承已确认的前镜，失效替换不能穿透到旧图', () => {
    const rows = excerptRows('天亮\n\n开门\n看海');
    const start = {line:0,caption:'天亮',bg:'day',illustration:'sun'};
    const second = {line:2,caption:'开门',illustration:'door'};
    const end = {line:3,caption:'看海',bg:'sea'};
    expect(excerptArtSource(rows,[start,second],2)).toEqual({background:'day',previous:'door'});
    expect(excerptArtSource(rows,[start,{...second,caption:'敲门'}],2)).toEqual({background:'day',previous:''});
    expect(excerptArtSource(rows,[start,{...second,caption:'敲门',bg:'night'}],2)).toEqual({background:'',previous:''});
    expect(excerptArtSource(rows,[start,second,end],2)).toEqual({background:'sea',previous:''});
    expect(excerptArtSource(rows,[start,{...end,line:null}],2)).toEqual({background:'day',previous:'sun'});
  });
  it('分支等待后才触发灯光，携带的物品从同一份起点分别结算', () => {
    const consequence = { cost: '船票', reward: '回信', event: '渡船靠岸', text: '对岸亮起了灯。' };
    const draft = compileExcerpt('潮声', '', '船来了。', [
      { label: '去', outcome: '你收好票根。', lightMain: true, consequence },
      { label: '留', outcome: '你目送它离开。' },
    ])!;
    const [opening, follow] = draft.scenes;
    expect(opening.dia[0].opt![0].dia[0].next).toBe(follow.scene);
    expect(opening.dia[0].opt![0].dia[0].act).toBeUndefined();
    expect(follow.trigger_event).toBe('渡船靠岸');
    expect(follow.dia[0].act).toEqual({ light: 'main' });
    expect(draft.routes[0]).toMatchObject({ events: ['渡船靠岸'], ending: consequence.text,
      counters: [{ key: '船票', value: 0 }, { key: '回信', value: 1 }] });
    expect(draft.routes[1]).toMatchObject({ counters: [{ key: '船票', value: 1 }] });
    expect(compileExcerpt('潮声', '', '船来了。', [
      { label: '去', outcome: '走。', consequence: { ...consequence, text: '你好\n@next 偷渡' } },
    ])).toBeNull();
  });
  it('默认不带原文引用，仅在作者选中时随场景导出', () => {
    const ref = { unit_id: 'a'.repeat(64), body_digest: 'b'.repeat(64), offset: 0, length: 3 };
    const plain = compileExcerpt('夜', '', '风停了。', [])!;
    const linked = compileExcerpt('夜', '', '风停了。', [], ref)!;
    expect(plain.scenes[0].passage).toBeUndefined();
    expect(linked.scenes[0].passage).toEqual(ref);
    expect(linked.scenes[0].dia).toEqual(plain.scenes[0].dia);
  });

  it('逐段演出并在末句进入不同结局', () => {
    const { scenes } = compileExcerpt('潮汐', '阿青', '听。\n\n你听见了吗？', [
      { label: '走', outcome: '天亮了。' }, { label: '留', outcome: '潮声渐近。' },
    ])!;
    const first = startReplay(scenes);
    expect(first).toMatchObject({ node: { speaker: '阿青', txt: '听。' } });
    if (first.kind !== 'line') throw Error();
    const choice = advanceReplay(scenes, first);
    if (choice.kind !== 'line') throw Error();
    expect(advanceReplay(scenes, choice, 0)).toMatchObject({ node: { txt: '天亮了。' } });
    expect(advanceReplay(scenes, choice, 1)).toMatchObject({ node: { txt: '潮声渐近。' } });
  });

  it('支持纯旁白，拒绝静默吞掉正文和损坏选项', () => {
    expect(compileExcerpt('雨', '', '下雨了。', [])?.scenes[0].dia[0].chr).toBe(-1);
    expect(compileExcerpt('雨', '', '下雨了。\n@next 海', [])).toBeNull();
    expect(compileExcerpt('雨', '', '下雨了。', [{ label: '"', outcome: '雨停' }])).toBeNull();
  });
});

it('按原稿实际行号导出演出，空行不移动挂点，待重连素材不进 ARC', () => {
  const draft = compileExcerpt('夜', '', '灯\n\n灯', [
    { label: '走', outcome: '去码头' }, { label: '留', outcome: '等天亮' },
  ], undefined, [
    { line: 2, caption: '旧灯', bg: 'port', sprite: 'actor_1', illustration: 'clear' },
    { line: null, caption: '旧段落', bg: 'old' },
  ])!;
  expect(draft.scenes[0].dia[0].presentation).toBeUndefined();
  expect(draft.scenes[0].dia[1].presentation).toEqual({ bg: 'port', sprite: 'actor_1', illustration: 'clear' });
  expect(draft.arc).not.toContain('old');
  expect(draft.scenes[0].dia[1].opt?.[1].dia[0].txt).toBe('等天亮');
});

it('只在明确绑定的分支首句触发一次主灯事件', () => {
  const preview = compileExcerpt('门', '', '门响了', [
    { label: '开门', outcome: '灯亮了\n门开了', lightMain: true },
    { label: '留在屋里', outcome: '没人说话' },
  ])!;
  const routes = preview.scenes[0].dia[0].opt!;
  expect(routes[0].dia.map(line => line.act)).toEqual([{ light: 'main' }, undefined]);
  expect(routes[1].dia[0].act).toBeUndefined();
  expect(preview.routes).toEqual([
    { id: '1', choices: ['开门'], ending: '门开了', actions: [{ name: 'light', args: ['main'] }], marks: [] },
    { id: '2', choices: ['留在屋里'], ending: '没人说话', actions: [], marks: [] },
  ]);
});

describe('选段画面局部采用', () => {
  const rows = excerptRows('靠岸\n\n开门\n回头\n关灯');
  const dock = { line: 0, caption: '靠岸', bg: 'dock', illustration: 'old' };
  const actor = { line: 3, caption: '回头', sprite: 'keeper' };
  const orphan = { line: null, caption: '删去的旧句', bg: 'rain' };

  it('跳过空行，下一句恢复继承的背景和插图，不动立绘、待重连项与原稿', () => {
    const original = [dock, actor, orphan];
    const plan = planExcerptImage(rows, original, 1, 'bg', 'night')!;
    expect(plan.end).toBe(1);
    expect(plan.shots).toContain(orphan);
    expect(original).toHaveLength(3);
    const scene = compileExcerpt('夜', '', '靠岸\n\n开门\n回头\n关灯', [], undefined, plan.shots)!;
    const lines = scene.scenes[0].dia;
    expect(lines[2].presentation?.sprite).toBe('keeper');
    const frames = lines.map((_, at) => lines.slice(0, at + 1)
      .reduce((frame, line) => advanceFrame(frame, line.presentation), {}));
    expect(frames).toEqual([plan.before, { bg: 'night' }, plan.before, plan.before]);
  });

  it('首次加入背景也保留下一句沿用的插图和后续主动收起',()=>{
    const initial=[{line:0,caption:'靠岸',illustration:'map'},{line:4,caption:'关灯',illustration:'clear'}];
    const plan=planExcerptImage(rows,initial,1,'bg','rain')!;
    expect(excerptFrames(rows,plan.shots).map(frame=>[frame.bg,frame.illustration])).toEqual([
      [undefined,'map'],['rain',undefined],['rain','map'],['rain',undefined],
    ]);
    expect(initial).toHaveLength(2);
  });

  it('无原背景时只算到下一次切换，单句插图可主动收起', () => {
    const next = { line: 4, caption: '关灯', bg: 'home' };
    expect(planExcerptImage(rows, [next], 0, 'bg', 'dock')!.end).toBe(2);
    expect(planExcerptImage(rows, [next], 1, 'illustration', 'lamp')!.shots)
      .toContainEqual({ line: 3, caption: '回头', illustration: 'clear' });
    const manual = { ...actor, illustration: 'portrait' };
    const plan = planExcerptImage(rows, [manual], 1, 'illustration', 'lamp')!;
    expect(plan.shots).toContain(manual);
    expect(plan.restores).toBe(false);
  });
});

it('游戏背包提供的同名道具不会开场重发，额外验证不得提前领奖或执行动作', () => {
  const cost = '船票';
  const draft = compileExcerpt('渡口', '', '等船。', [
    {label:'去',outcome:'到岸。',lightMain:true,consequence:{cost,owned:true,reward:'信',event:'靠岸',text:'收到信。'}},
    {label:'换',outcome:'换。',consequence:{cost,reward:'船票',event:'',text:'换到明天。'}},
  ])!;
  expect(draft.scenes[0].effects).toBeUndefined();
  expect(draft.routes).toHaveLength(2);
  expect(draft.routes[1]).toMatchObject({initial:[{key:cost,value:1}],counters:[{key:cost,value:1}]});
  expect(draft.handoffRoutes.slice(2)).toMatchObject([
    {stop:'blocked',stop_scene:'branch_1',initial:[{key:cost,value:0}],counters:[{key:cost,value:0}],actions:[]},
    {stop:'event',stop_scene:'branch_1',counters:[{key:cost,value:1}],actions:[]},
    {stop:'blocked',stop_scene:'branch_2',initial:[{key:cost,value:0}]},
  ]);
});

it('画面保护按继承效果判断，允许单句采用后在保护位置恢复原画', () => {
  const rows = excerptRows('海面\n\n码头\n灯塔');
  const shots = [{line:0,caption:'海面',bg:'night'}];
  expect(affectedLock(rows,shots,[{...shots[0],bg:'day'}],[3])).toBe(2);
  const trial = planExcerptImage(rows,shots,1,'illustration','ticket')!;
  expect(affectedLock(rows,shots,trial.shots,[3])).toBe(-1);
  expect(affectedLock(rows,shots,trial.shots,[2])).toBe(1);
});

it('重试和再接各自只接受一种终态，依赖只读，互斥与物品不能写同一格', () => {
  const branch = {label:'再来', outcome:'递上旧票。'};
  const quest = {name:'渡河', requires:'见过船夫',excludes:'守门',step:'retry' as const};
  const change = {cost:'',reward:'',event:'',text:'他招了招手。'};
  const make = (step:'accept'|'retry'|'repeat',reward='') => compileExcerpt('船','', '天亮了。',[
    {...branch,consequence:{...change,reward,quest:{...quest,step}}},
    {label:'回家',outcome:'日落。'},
  ]);
  for (const [step,value] of [['accept',0],['retry',3],['repeat',2]] as const) {
    const draft=make(step)!;
    expect(draft.routes[0].initial?.[0]).toEqual({key:'quest.渡河',value});
    expect(draft.scenes[1].effects).toEqual([{key:'quest.渡河',op:'set',value:1}]);
    expect(draft.handoffRoutes.filter(route=>'stop' in route).every(route=>route.stop==='blocked' && !route.actions.length)).toBe(true);
  }
  expect(make('retry','quest.守门')).toBeNull();
});

it('按可见区段换景，保护插图下的背景和锁定的继承帧，保留待重连与立绘',()=>{
  const rows=excerptRows('一\n二\n\n三\n四\n五\n六\n七');
  const shots=[
    {line:0,caption:'一',bg:'day'},
    {line:4,caption:'四',illustration:'photo'},
    {line:5,caption:'五',illustration:'clear',sprite:'coat'},
    {line:7,caption:'七',bg:'snow'},
    {line:null,caption:'旧稿',bg:'day'},
  ];
  const before=excerptFrames(rows,shots);
  expect(pictureRuns(rows,before,'bg','day',[3])).toEqual([
    {start:0,end:1,locked:false},{start:2,end:2,locked:true},{start:4,end:5,locked:false},
  ]);
  const result=replacePictures(rows,shots,'bg','day','night',new Set([1,3,4,5,6,7]),[3]);
  expect(excerptFrames(rows,result.shots).map(frame=>frame.bg)).toEqual(['day','night','day','day','night','night','snow']);
  expect(result.shots).toContain(shots.at(-1));
  expect(excerptFrames(rows,result.shots)[4].sprite).toBe('coat');
  expect(affectedLock(rows,shots,result.shots,[3])).toBe(-1);
});

it('成批换立绘只改实际显示的指定人物，单句换装不传给下句',()=>{
  const rows=excerptRows('一\n二\n三\n四');
  const shots=[{line:0,caption:'一',sprite:'old'}, {line:2,caption:'三',sprite:'old',illustration:'photo'},
    {line:3,caption:'四',sprite:'old',illustration:'clear'}];
  const plan=replacePictures(rows,shots,'sprite','old','new',new Set([0,1,2,3]),[]);
  expect(excerptFrames(rows,plan.shots).map(frame=>frame.sprite)).toEqual(['new',undefined,'old','new']);
  const single=planExcerptImage(rows,shots,0,'sprite','new')!;
  expect(excerptFrames(rows,single.shots).map(frame=>frame.sprite)).toEqual(['new',undefined,'old','old']);
});
