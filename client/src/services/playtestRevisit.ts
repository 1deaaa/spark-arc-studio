import type { StoryScene } from '@/utils/scriptProgress';
import { exact, field } from './ideaFile';
import { cueText, illustrationChange, isHiddenImage } from './dialogueCues';
import { indexPresentationAssets, isCssColorValue, resolveDefaultCharacterSprite } from '@/utils/playerPresentation';
import { textDigest } from '@/utils/textDigest';
import { checkedLayout, issueKinds, readCard, replayTrail, storyLocation, type PlaytestPoint, type PlaytestSnapshot } from './playtestCard';

export const caseLimit = 2 * 1024 * 1024;
const legacy = 'sparkarc.revisit.v1';
const format = 'sparkarc.revisit.v2';
type Visit = NonNullable<ReturnType<typeof replayTrail>>[number];
const tracks = ['bg','sprite','illustration'] as const;
type Track = typeof tracks[number];
export type VisualChange = {index:number; tracks:Track[]};

// 指令与实际可见的自动立绘分开记录，旧复测稿不推断自动立绘。构思、链接、资源名称和动作参数不进入复测稿。
async function cueDigests(stories:StoryScene[], history:Visit[], snapshot:PlaytestSnapshot) {
  const resolve = indexPresentationAssets(snapshot.assets ?? {});
  const kinds = {bg:'background', sprite:'character_sprite', illustration:'scene_illustration'} as const;
  const files:(string|null)[][] = [];
  // 路线可能从半场开始。未见到入口或插图变更前，无法确定立绘是否被遮挡。
  let covered:boolean|undefined;
  const defaults:(Promise<string>|'none'|null)[] = [];
  const known = new Map<string,Promise<string>>();
  function fingerprint(value:string) {
    if (!known.has(value)) known.set(value,textDigest(value));
    return known.get(value)!;
  }
  const visual = await Promise.all(history.map(visit=>{
    const row:(string|null)[] = tracks.map(()=>null);
    files.push(row);
    const location = storyLocation(stories,visit.point);
    if (!location) throw new Error('location');
    const cue = location.node.show ?? location.node.presentation;
    if (visit.point.dialogueIndex===0 && !visit.point.branch?.length) covered=false;
    const art=illustrationChange(cue);
    if (art!==undefined) covered=!!art && !!resolve(art,'scene_illustration');
    if (snapshot.characters && cue?.sprite===undefined && covered===false) {
      const sprite=resolveDefaultCharacterSprite(location.node,snapshot.characters,snapshot.assets);
      const asset=sprite && resolve(sprite.id,'character_sprite');
      defaults.push(sprite && asset ? fingerprint(sprite.id) : 'none');
      row[tracks.indexOf('sprite')]=asset?.fileDigest ?? null;
    } else {
      defaults.push(null);
    }
    return Promise.all(tracks.map((track,i)=>{
      const raw = cue?.[track];
      const value = cueText(raw);
      if (raw === undefined || (track==='bg' && !value)) return null;
      if (track!=='bg' && (!value || isHiddenImage(value))) return 'clear';
      if (track !== 'bg' || !isCssColorValue(value)) {
        row[i] = resolve(value,kinds[track])?.fileDigest ?? null;
      }
      return fingerprint(value);
    }));
  }));
  return {visual, files, defaults:await Promise.all(defaults)};
}

function describeVisit(stories: StoryScene[], visit: Visit) {
  const location = storyLocation(stories, visit.point);
  if (!location) throw new Error('location');
  const { node, scene, choices } = location;
  // 只比较确实走过的位置和选择，不打包兄弟支线、动作、构思或玩家留言。
  return {
    anchor: JSON.stringify([
      visit.point, scene, choices, visit.choice ?? null, node.speaker ?? '', node.chr ?? '',
      stories[visit.point.sceneIndex].dlg?.length, node.opt?.length ?? 0, node.next ?? '',
    ]),
    text: node.txt ?? '',
  };
}

export async function exportRevisit(snapshot: PlaytestSnapshot, stories: StoryScene[], raw: string, includeLayout = false) {
  if (!snapshot.owner) throw new Error('owner');
  const card = readCard(raw, snapshot.snapshot, stories);
  if (!card || card === 'mismatch' || !card.history || !card.trail) throw new Error('card');
  if (includeLayout && !card.layout) throw new Error('layout');
  const rows = card.history.map(visit => describeVisit(stories, visit));
  const evidence = globalThis.crypto?.subtle ? await cueDigests(stories,card.history,snapshot) : undefined;
  const visual = evidence?.visual;
  const files = evidence?.files.some(row=>row.some(Boolean)) ? evidence.files : undefined;
  const data = { format:visual ? format : legacy, snapshot: snapshot.snapshot, kind: card.kind, point: card.point, trail: card.trail, rows, visual, files,
    defaults:evidence?.defaults.some(Boolean) ? evidence.defaults : undefined,
    ...(includeLayout ? { layout: card.layout } : {}) };
  const blob = new Blob([JSON.stringify(data)], { type: 'application/json' });
  if (blob.size > caseLimit) throw new Error('size');
  return blob;
}

export async function checkRevisit(snapshot: PlaytestSnapshot, stories: StoryScene[], raw: string) {
  if (!snapshot.owner || raw.length > caseLimit) throw new Error('invalid');
  const record: unknown = JSON.parse(raw);
  if (!exact(record, ['format','snapshot','kind','point','trail','rows'],['visual','layout','files','defaults']) ||
      (record.format !== format && record.format !== legacy) || (record.format===legacy && ('visual' in record || 'files' in record || 'defaults' in record))
      || !exact(record.trail, ['start','steps']) || !Array.isArray(record.trail.steps)
      || !Array.isArray(record.rows) || record.rows.length !== record.trail.steps.length + 1) throw new Error('invalid');
  if ('layout' in record && !exact(record.layout, ['format','scale'])) throw new Error('invalid');
  const layout = 'layout' in record ? checkedLayout(record.layout) : undefined;
  const kind = issueKinds.find(k => k === record.kind);
  if (!kind) throw new Error('invalid');
  const previous = field(record.snapshot, 128);
  if (previous === snapshot.snapshot) throw new Error('same');
  const history = replayTrail(stories, {
    start: record.trail.start as PlaytestPoint, steps: record.trail.steps,
  }, record.point as PlaytestPoint);
  if (!history) throw new Error('route');
  const changes: { index: number; before: string; after: string }[] = [];
  for (const [i, visit] of history.entries()) {
    const row: unknown = record.rows[i];
    if (!exact(row, ['anchor','text']) || typeof row.text !== 'string') throw new Error('invalid');
    const current = describeVisit(stories, visit);
    if (current.anchor !== row.anchor) throw new Error('route');
    if (current.text !== row.text) changes.push({ index: i, before: row.text, after: current.text });
  }
  let visuals:VisualChange[]|undefined;
  const replacements:VisualChange[] = [];
  let compared = 0;
  const automatic:number[]=[];
  const defaults=record.defaults;
  if (defaults!==undefined && (!Array.isArray(defaults) || defaults.length!==history.length ||
      defaults.some(id=>id!==null && id!=='none' && (typeof id!=='string' || !/^[0-9a-f]{64}$/.test(id))))) {
    throw new Error('invalid');
  }
  const files = record.files;
  if (files !== undefined && (!Array.isArray(files) || files.length !== history.length ||
      files.some(row=>!Array.isArray(row) || row.length !== tracks.length ||
        row.some(v=>v!==null && (typeof v!=='string' || !/^[0-9a-f]{64}$/.test(v)))))) throw new Error('invalid');
  if (record.format === format) {
    const saved=record.visual;
    if (!Array.isArray(saved) || saved.length!==history.length || saved.some(row=>
      !Array.isArray(row) || row.length!==tracks.length ||
      row.some(value=>value!==null && value!=='clear' && (typeof value!=='string' || !/^[0-9a-f]{64}$/.test(value))))) {
      throw new Error('invalid');
    }
    if (globalThis.crypto?.subtle) {
      const {visual:current,files:now,defaults:selected}=await cueDigests(stories,history,snapshot);
      visuals=current.flatMap((row,index)=>{
        const prior=defaults?.[index];
        const active=selected[index];
        if (prior && active && active!==prior) automatic.push(index);
        const replaced = tracks.filter((track,i)=>{
          if (track==='sprite' && row[i]===null && (!prior || prior!==active || prior==='none')) return false;
          const old = files?.[index][i];
          if (!old || !now[index][i] || row[i]!==saved[index][i]) return false;
          compared++;
          return old!==now[index][i];
        });
        if (replaced.length) replacements.push({index,tracks:replaced});
        const changed=tracks.filter((_,i)=>row[i]!==saved[index][i]);
        return changed.length ? [{index,tracks:changed}] : [];
      });
    }
  }
  return { history, kind, changes, previous, visuals, layout, replacements, compared, automatic };
}

export const revisitLimit = 12;
export type RevisitRow = { name:string } & (
  { result:Awaited<ReturnType<typeof checkRevisit>>; changedSteps:number } |
  { error:'route'|'invalid'|'same' }
);

// 每次只读取一个本地文件。调用者关闭面板退出循环后，不再读取剩余稿件。
export async function* revisitBatch(snapshot:PlaytestSnapshot, stories:StoryScene[],
  files:readonly Pick<File,'name'|'size'|'text'>[]):AsyncGenerator<RevisitRow> {
  if (!snapshot.owner || files.length>revisitLimit) throw new Error('invalid');
  for (const file of files) {
    const name=file.name;
    try {
      if (!file.size || file.size>caseLimit) throw new Error('invalid');
      const result=await checkRevisit(snapshot,stories,await file.text());
      const changed=new Set(result.automatic);
      for (const rows of [result.changes,result.visuals??[],result.replacements]) {
        for (const {index} of rows) changed.add(index);
      }
      yield {name,result,changedSteps:changed.size};
    } catch (e) {
      const reason=e instanceof Error ? e.message : '';
      yield {name,error:reason==='route'||reason==='same' ? reason : 'invalid'};
    }
  }
}
