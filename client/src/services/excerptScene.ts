import { parseArc, serializeToArc, type ArcDialogueNode, type ArcScene, type SceneEffectItem } from './arcParser.ts';
import { updateCues, illustrationChange, cueText } from './dialogueCues.ts';
import { questRule, validQuest, type QuestStep } from './questRules.ts';
import type { PassageReference } from './novelSearch';

export const shotTracks = { bg: 'background', sprite: 'character_sprite', illustration: 'scene_illustration' } as const;
export type ShotKey = keyof typeof shotTracks;
export type ExcerptShot = { line: number | null; caption: string } & Partial<Record<ShotKey, string | null>>;

type Frame = { bg?: string; illustration?: string };

export function advanceFrame(previous: Frame, cue?: { bg?: unknown; illustration?: unknown }): Frame {
  const bg=cueText(cue?.bg);
  const next=bg ? { bg } : previous;
  if (!cue?.illustration) return next;
  return { ...next, illustration: illustrationChange(cue) || undefined };
}

// 按实际播放的继承顺序比较。插图可以收起，角色立绘只属于当前句。
export function excerptFrames(rows:ReturnType<typeof excerptRows>, shots:ExcerptShot[]) {
  const cues = new Map(shots.map(shot => [shot.line,shot]));
  let previous:Frame = {};
  return rows.map(row => {
    const cue = cues.get(row.id);
    previous = advanceFrame(previous,cue);
    return { ...previous, sprite:cue?.sprite || undefined };
  });
}

// 待复核镜头仍截断它所替换的画面，不能跳过它再拿更早的素材冒充当前画面。
export function excerptArtSource(rows:ReturnType<typeof excerptRows>, shots:ExcerptShot[], current:number) {
  const bound = new Map(shots.map(shot => [shot.line, shot]));
  let prior:Frame = {};
  for (const row of rows.slice(0,current)) {
    const cue = bound.get(row.id);
    const next = advanceFrame(prior,cue);
    if (cue && cue.caption !== row.text) {
      if (cue.bg) prior = {};
      else if (cue.illustration) prior = { bg:prior.bg };
    } else prior = next;
  }
  const row = rows[current];
  const cue = row && bound.get(row.id);
  if (cue?.bg) return { background:cue.caption === row.text ? cue.bg : '', previous:'' };
  return { background:prior.bg ?? '', previous:prior.illustration ?? '' };
}

type ImageFrame=ReturnType<typeof excerptFrames>[number];

function frameChanged(before:ImageFrame,after:ImageFrame) {
  return before.bg!==after.bg || before.illustration!==after.illustration || before.sprite!==after.sprite;
}

// 使用台词索引来回放，锁和挂点仍按原文行号匹配，跳过空行时不会错位。
export function imageTrial(rows:ReturnType<typeof excerptRows>, original:ImageFrame[],
  proposed:ExcerptShot[], track:ShotKey, locks:number[]) {
  const frames=excerptFrames(rows,proposed);
  const protectedIds=new Set(locks);
  const cues=new Map(proposed.map(shot=>[shot.line,shot]));
  return frames.map((frame,i)=>{
    const id=rows[i].id;
    const changed=frameChanged(original[i],frame);
    return {
      changed, locked:protectedIds.has(id),
      covered:track!=='illustration' && !!frame.illustration,
      inherited:changed && track!=='sprite' && !cues.get(id)?.[track],
    };
  });
}

export function affectedLock(rows:ReturnType<typeof excerptRows>, before:ExcerptShot[], after:ExcerptShot[], locks:number[]) {
  if (!locks.length) return -1;
  const original = excerptFrames(rows,before);
  const next = excerptFrames(rows,after);
  const protectedLines = new Set(locks);
  return rows.findIndex((row,i) => protectedLines.has(row.id) &&
    frameChanged(original[i],next[i]));
}

// 仅改选中轨道。下一句有自己的切换时尊重原挂点，否则尽量补回原先继承的画面。
export function planExcerptImage(rows: ReturnType<typeof excerptRows>, shots: ExcerptShot[],
  current: number, track: ShotKey, id: string) {
  const bound = new Map(shots.map(shot => [shot.line, shot]));
  const row = rows[current];
  if (!row) return;
  let before: Frame = {};
  for (let i = 0; i <= current; i++) before = advanceFrame(before, bound.get(rows[i].id));
  if (track==='sprite') {
    const old=bound.get(row.id);
    const base={...before,sprite:old?.sprite || undefined};
    const replacement={line:row.id,caption:row.text,...old,sprite:id};
    return {before:base,after:{...base,sprite:id},end:current,restores:false,
      shots:[...shots.filter(shot=>shot!==old),replacement]};
  }
  const replacements = new Map<number, ExcerptShot>();
  function set(index: number, changes: Frame) {
    const { id: line, text: caption } = rows[index];
    replacements.set(line, { line, caption, ...bound.get(line), ...changes });
  }
  set(current, { [track]: id });
  const after = advanceFrame(before, replacements.get(row.id));
  const next = rows[current + 1];
  const cue = next && bound.get(next.id);
  let end = current;
  if (next && !cue?.bg) {
    if (track === 'bg' && before.bg !== id) {
      if (before.bg) {
        set(current + 1, { bg: before.bg, ...(!cue?.illustration && before.illustration
          ? { illustration: before.illustration } : {}) });
      } else {
        // 首次设背景不能清空，但应补回原先沿用的插图，避免下一句意外露出背景。
        if (!cue?.illustration && before.illustration) set(current+1,{illustration:before.illustration});
        // 背景没有清空指令，第一次设背景会延续到下个背景切换点。
        while (rows[end + 1] && !bound.get(rows[end + 1].id)?.bg) end++;
      }
    } else if (!cue?.illustration && before.illustration !== after.illustration) {
      set(current + 1, { illustration: before.illustration ?? 'clear' });
    }
  }
  const result = shots.filter(shot => shot.line === null || !replacements.has(shot.line));
  result.push(...replacements.values());
  return { before, after, end, shots: result, restores: replacements.size > 1 };
}

export function exceedsShotBudget(shots: ExcerptShot[]) {
  return shots.length>128 || shots.reduce((total,shot)=>total+[...shot.caption].length,0)>32768;
}

/** 以可见画面分组。插图盖住的背景、锁定镜头和不同素材都切断一段。 */
export function pictureRuns(rows:ReturnType<typeof excerptRows>, frames:ReturnType<typeof excerptFrames>,
  track:ShotKey, original:string, locks:number[]) {
  const protectedIds=new Set(locks);
  const runs:{start:number; end:number; locked:boolean}[]=[];
  frames.forEach((frame,i)=>{
    if (frame[track]!==original || (track!=='illustration' && frame.illustration)) return;
    const locked=protectedIds.has(rows[i].id);
    const last=runs.at(-1);
    if (last && last.end===i-1 && last.locked===locked) last.end=i;
    else runs.push({start:i,end:i,locked});
  });
  return runs;
}

/** 仅在画面偏离目标时补切换。保留立绘、未重连的挂点、原注释以及作者已有的显式切换。 */
export function replacePictures(rows:ReturnType<typeof excerptRows>, shots:ExcerptShot[], track:ShotKey,
  original:string, candidate:string, selected:ReadonlySet<number>, locks:number[]) {
  const frames=excerptFrames(rows,shots);
  const eligible=pictureRuns(rows,frames,track,original,locks);
  const changed=new Set<number>();
  for (const run of eligible) {
    if (run.locked) continue;
    for (let i=run.start;i<=run.end;i++) if (selected.has(rows[i].id)) changed.add(i);
  }
  const cues=new Map(shots.map(shot=>[shot.line,shot]));
  let prior:Frame={};
  for (let i=0;i<rows.length;i++) {
    const {id:line,text:caption}=rows[i];
    const old=cues.get(line);
    if (track==='sprite') {
      if (changed.has(i) && old) cues.set(line,{...old,sprite:candidate});
      continue;
    }
    const target=changed.has(i) ? candidate : frames[i][track];
    let next=advanceFrame(prior,old);
    if (next[track]!==target && target) {
      const cue={line,caption,...old,[track]:target};
      cues.set(line,cue);
      next=advanceFrame(prior,cue);
    }
    prior=next;
  }
  const planned=[...shots.filter(shot=>shot.line===null),...rows.flatMap(row=>cues.get(row.id) ?? [])];
  return {shots:planned,changed};
}

export function describeShot(item: ExcerptShot, resolve: ReturnType<typeof import('@/utils/playerPresentation').indexPresentationAssets>) {
  return (Object.keys(shotTracks) as ShotKey[]).flatMap(key => {
    const id = item[key];
    return id ? [resolve(id, shotTracks[key])?.title || id] : [];
  }).join(' · ');
}

export function excerptRows(text: string) {
  return text.split(/\r?\n/).flatMap((line, id) => line.trim() ? [{ id, text: line }] : []);
}

// 试读意见只能带到对应单句的编辑框。用现有编译器确认文字不会变成 ARC 控制结构。
export function replyLineDraft(rows:ReturnType<typeof excerptRows>, index:number, quote:string,
  suggestion:string, locked:readonly number[], drafts:Readonly<Record<number,string>>) {
  const row=rows[index];
  if (!row || row.text.trim()!==quote || locked.includes(row.id) || drafts[row.id]!==undefined) return;
  const text=suggestion.trim();
  if (!text || text===quote || /[\r\n]/.test(text) || !compileExcerpt('试读','旁白',text,[])) return;
  return {row,text};
}

export interface ExcerptBranch {
  label: string;
  outcome: string;
  consequence?: Consequence;
}

export interface Consequence {
  // 由游戏背包提供。旧稿省略时保留开场自带的行为。
  owned?: boolean;
  quest?: QuestStep;
  cost: string;
  reward: string;
  event: string;
  text: string;
}

export function validConsequence(value: Consequence) {
  const fields = [value.cost, value.reward, value.event];
  return (!value.quest || validQuest(value.quest)) && (!value.owned || !!value.cost.trim()) && value.text.trim().length > 0 && value.text.length <= 2048 &&
    fields.every(field => field.length <= 48 && !/[\r\n<>@#]/.test(field));
}

// 首页用双引擎样例已有的灯光绑定演示分支动作。动作不进入作者的选段草稿协议。
export type StageBranch = ExcerptBranch & { lightMain?: boolean };

// 只移动结果的后半段，保留第一句作为玩家作出选择后的即时回应。
export function deferOutcome(branch: StageBranch, firstDeferred: number, event: string): StageBranch | null {
  if (!Number.isInteger(firstDeferred) || firstDeferred < 1) return null;
  const row = excerptRows(branch.outcome)[firstDeferred];
  if (!row) return null;
  const before = branch.outcome.split('\n', row.id).join('\n');
  const moved = branch.outcome.slice(before.length + 1);
  const prior = branch.consequence;
  const consequence = {
    cost: '', reward: '', ...prior,
    event: prior?.event.trim() ? prior.event : event.trim(),
    text: prior?.text ? moved + '\n' + prior.text : moved,
  };
  if (!validConsequence(consequence)) return null;
  return { ...branch, outcome: before.replace(/\r$/, ''), consequence };
}

interface GateRoute {
  id: string;
  choices: string[];
  ending: string;
  stop_scene: string;
  stop: 'blocked' | 'event';
  initial: {key:string;value:number}[];
  counters: {key:string;value:number}[];
  actions: never[];
  marks: never[];
}
export type CompiledExcerpt = NonNullable<ReturnType<typeof compileExcerpt>>;

// 同名道具共用一个背包格，任一选择要求先取得时，开场不能再替另一选择自动发放。
export function ownedItems(branches: ExcerptBranch[]) {
  return new Set(branches.flatMap(({consequence:c}) => c?.owned && c.cost.trim() ? [c.cost.trim()] : []));
}

// 选段与结局均按段落落成台词。预览与下载共用同一次 ARC 往返结果。
export function compileExcerpt(title: string, speaker: string, text: string, branches: StageBranch[],
  passage?: PassageReference, shots: ExcerptShot[] = []) {
  const name = speaker.trim() || '旁白';
  const labels = branches.map(b => b.label.trim());
  if (!text.trim() || labels.includes('') || branches.some(b => !b.outcome.trim() ||
    (b.consequence && !validConsequence(b.consequence)))) return null;
  if (new Set(labels).size !== labels.length || labels.some(label => /["<>\r\n]/.test(label))) return null;
  if (/[\[\]\r\n]/.test(name)) return null;

  let id = 0;
  const lines = (value: string, who: string, cues?: Map<number, ExcerptShot>): ArcDialogueNode[] =>
    excerptRows(value).map(row => {
      const node = { id: id++, txt: row.text.trim(), chr: who, speaker: who };
      const shot = cues?.get(row.id);
      if (!shot) return node;
      const { bg, sprite, illustration } = shot;
      return { ...node, ...updateCues(node, { bg, sprite, illustration }) };
    });
  const bound = new Map(shots.flatMap(shot => shot.line == null ? [] : [[shot.line, shot] as const]));
  const dia = lines(text, name, bound);
  const opening: ArcScene = { scene: title, guide: '', intro: '', thought: '', dia, passage };
  const script: ArcScene[] = [opening];
  // 单场试演从一份可用物品开始。相同物品只放一份，两条互斥路线各自从此处出发。
  const inventory = new Map<string, number>();
  for (const branch of branches) {
    const cost = branch.consequence?.cost.trim();
    if (cost) inventory.set(cost, 1);
  }
  const owned = ownedItems(branches);
  const initial = Array.from(owned, key => ({ key, value: 1 }));
  const quests = branches.map(b => b.consequence?.quest ? questRule(b.consequence.quest) : undefined);
  const questKeys = new Set(quests.flatMap(q => q?.inputs.map(item=>item.key) ?? []));
  if (branches.some(b => b.consequence && [b.consequence.cost,b.consequence.reward].some(s=>questKeys.has(s.trim())))) return null;
  const inputs = quests.map(q => [...initial,...(q?.inputs ?? [])]);
  const supplies = Array.from(inventory).filter(([key]) => !owned.has(key));
  if (supplies.length) opening.effects = supplies.map(([key, value]) => ({ key, op: 'set', value }));
  if (branches.length) {
    dia[dia.length - 1].opt = branches.map((branch, index) => {
      const outcome = lines(branch.outcome, '旁白');
      const change = branch.consequence;
      let cue = outcome[0];
      if (change) {
        const cost = change.cost.trim(), reward = change.reward.trim(), event = change.event.trim();
        const scene = 'branch_' + (index + 1);
        const follow: ArcScene = { scene, guide: '', intro: '', thought: '', dia: lines(change.text, '旁白') };
        const effects: SceneEffectItem[] = [];
        if (cost) {
          follow.conditions = { var: cost, op: '>=', value: 1 };
          effects.push({ key: cost, op: 'add', value: -1 });
        }
        if (reward) effects.push({ key: reward, op: 'add', value: 1 });
        const quest = quests[index];
        if (quest) {
          follow.conditions = { all:[...(follow.conditions ? [follow.conditions] : []), ...quest.tests] };
          effects.push(quest.change);
        }
        if (effects.length) follow.effects = effects;
        if (event) follow.trigger_event = event;
        outcome[outcome.length - 1].next = scene;
        script.push(follow);
        cue = follow.dia[0];
      }
      if (branch.lightMain) cue.act = { light: 'main' };
      return { __oid: `excerpt-${index}`, optn: labels[index], dia: outcome };
    });
  }
  const arc = serializeToArc(script);
  const scenes = parseArc(arc);
  // 拒绝被解释成指令、场景或分支标签的正文，避免下载与原文不一致。
  const matches = (expected: ArcDialogueNode[], actual: ArcDialogueNode[]): boolean =>
    expected.length === actual.length && expected.every((line, index) => {
      const node = actual[index];
      const options = node.opt ?? [];
      return JSON.stringify(node.act) === JSON.stringify(line.act) &&
        JSON.stringify(node.presentation) === JSON.stringify(line.presentation) &&
        node.txt === line.txt && node.speaker === line.speaker && node.next === line.next &&
        options.length === (line.opt?.length ?? 0) &&
        options.every((option, i) => {
          const source = line.opt?.[i];
          return source?.optn === option.optn && matches(source.dia, option.dia);
        });
    });
  if (scenes.length !== script.length || script.some((source, i) => {
    const target = scenes[i];
    return source.scene !== target.scene || !matches(source.dia, target.dia) ||
      (source.trigger_event ?? '') !== (target.trigger_event ?? '') ||
      JSON.stringify(source.effects ?? null) !== JSON.stringify(target.effects ?? null) ||
      JSON.stringify(source.conditions ?? null) !== JSON.stringify(target.conditions ?? null);
  })) return null;
  // 验收依据来自作者选择的后果，独立于游戏包的编译和运行。
  const routes = branches.length ? branches.map((branch, index) => {
    const change = branch.consequence;
    const final = new Map(inventory);
    const quest = quests[index];
    for (const item of quest?.inputs ?? []) final.set(item.key,item.value);
    if (quest) final.set(quest.change.key,quest.change.value);
    const cost = change?.cost.trim(), reward = change?.reward.trim(), event = change?.event.trim();
    if (cost) final.set(cost, 0);
    if (reward) final.set(reward, (final.get(reward) ?? 0) + 1);
    return {
      id: String(index + 1),
      choices: [labels[index]],
      ...(inputs[index].length > 0 && { initial:inputs[index] }),
      ending: excerptRows(change?.text ?? branch.outcome).at(-1)!.text.trim(),
      actions: branch.lightMain ? [{ name: 'light', args: ['main'] }] : [],
      marks: [],
      ...(event && { events: [event] }),
      ...(final.size && { counters: Array.from(final, ([key, value]) => ({ key, value })) }),
    };
  }) : [{ id: '1', choices: [], ending: dia.at(-1)!.txt, actions: [], marks: [] }];
  // 读者选项仍与成功路线一一对应。额外门槛用例只随完整游戏交付，不混入读者回信编号。
  const gates: GateRoute[] = [];
  branches.forEach((branch,index) => {
    const cost = branch.consequence?.cost.trim();
    const quest = quests[index];
    const before = new Map(inventory);
    for (const item of quest?.inputs ?? []) before.set(item.key,item.value);
    const checks = [
      ...(cost && owned.has(cost) ? [{id:'empty',key:cost,value:0}] : []),
      ...(quest?.blocked ?? []),
    ];
    // 即使没有背包或任务门槛，也要证明等候事件时没有提前播出后文或执行动作。
    if (!checks.length && !branch.consequence?.event.trim()) return;
    const route = { choices:[labels[index]], stop_scene:'branch_' + (index+1),
      ending:excerptRows(branch.outcome).at(-1)!.text.trim(), actions:[] as never[], marks:[] as never[] };
    for (const check of checks) {
      const stopped = new Map(before);
      stopped.set(check.key,check.value);
      gates.push({ ...route, id:(index+1)+'-'+check.id, stop:'blocked',
        initial:inputs[index].map(item => item.key === check.key ? {key:check.key,value:check.value} : item),
        counters:Array.from(stopped, ([key,value]) => ({key,value})) });
    }
    if (branch.consequence?.event.trim()) {
      gates.push({ ...route, id:(index+1)+'-waiting', stop:'event', initial:inputs[index],
        counters:Array.from(before, ([key,value]) => ({key,value})) });
    }
  });
  return { arc, scenes, routes, handoffRoutes: [...routes, ...gates] };
}

// 仅在选段编译器的产物中，分支末尾最多有一个后果场。试演与读者稿共用这一展开规则。
export function excerptForks(scenes: ArcScene[]) {
  return (scenes[0]?.dia.at(-1)?.opt ?? []).map(fork => {
    const next = fork.dia.at(-1)?.next;
    const scene = next && scenes.find(item => item.scene === next);
    const changes = scene && Array.isArray(scene.effects) ? scene.effects : [];
    return {
      ...fork, start: fork.dia.length,
      event: scene ? scene.trigger_event : undefined,
      dia: scene ? [...fork.dia, ...scene.dia] : fork.dia,
      changes: changes.map(change => ({ item: String(change.key), delta: Number(change.value) })),
    };
  });
}

export interface LineSuggestion {index:number;quote:string;suggestion:string}

// 批量试用只准备草稿。全部核对后一次交给编辑区，避免中途失败只带入前几句。
export function prepareLineDrafts(text:string, suggestions:LineSuggestion[], locked:readonly number[],
  existing:Readonly<Record<number,string>>) {
  if (!suggestions.length) return;
  const rows=excerptRows(text);
  const drafts={...existing};
  for (const {index,quote,suggestion} of suggestions) {
    const draft=replyLineDraft(rows,index,quote,suggestion,locked,drafts);
    if (!draft) return;
    drafts[draft.row.id]=draft.text;
  }
  const preview=lineDraftText(text,drafts);
  if (!preview || Array.from(preview).length>8192) return;
  return drafts;
}

export function lineDraftText(text:string,drafts:Readonly<Record<number,string>>) {
  const lines=text.split('\n');
  for (const [id,value] of Object.entries(drafts)) {
    const at=Number(id);
    if (!lines[at]?.trim() || !value.trim() || /[\r\n]/.test(value)) return;
    lines[at]=value + (lines[at].endsWith('\r') ? '\r' : '');
  }
  return lines.join('\n');
}
