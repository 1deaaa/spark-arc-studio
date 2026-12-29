import { textDigest } from '@/utils/textDigest';
export { textDigest };

const pointKinds = ['line', 'choice', 'action', 'state', 'event', 'stop'] as const;
export interface ReplayPoint {
  route: number;
  step: number;
  line: number;
  kind: typeof pointKinds[number];
}

export interface HostSample {
  route: number;
  step: number;
  choices: number;
  events: number;
}

export type HostPoint = ReplayPoint & HostSample;

export interface HostObservation {
  samples?: HostSample[];
  line: number;
  kind: 'action' | 'state' | 'rejected';
  count: number;
}

/** 回执中的路线和可选宿主记录均为开发端报告，不具备执行权限。 */
export interface GameReport {
  format: 'sparkarc.replay.v1';
  baseline: string;
  engines: ('Unity' | 'Godot')[];
  lost_ack?: ('Unity' | 'Godot')[];
  host?: Partial<Record<'Unity' | 'Godot', HostObservation[]>>;
  recovery?: Partial<Record<'Unity'|'Godot','memory'|'restart'>>;
  routes: number;
  event_coverage?: {
    total: number;
    paired: number;
    examples: { line: number; missing: 'waiting' | 'received' | 'both' }[];
  };
  note: string;
  changes?: { saves?: 'same' | 'dialogue' | 'structure'; script: boolean; intent: boolean; updated: number[]; added: number[]; removed: number; first?: ReplayPoint[] };
}

function observationDifference(a:HostObservation,b:HostObservation) {
  return a.line!==b.line || a.kind!==b.kind ? 'sequence' : a.count!==b.count ? 'quantity' : null;
}

// 只有短表能保持顺序完整嵌入长表，才解释错位。最早和最晚匹配不同即存在歧义。
function alignHostRecords(Unity:HostObservation[],Godot:HostObservation[]) {
  if (!Unity.length || !Godot.length || Unity.length === Godot.length) return;
  const engine = Unity.length > Godot.length ? 'Unity' as const : 'Godot' as const;
  const [long,short] = engine==='Unity' ? [Unity,Godot] : [Godot,Unity];
  const earliest:number[] = [];
  let at=0;
  for (const record of short) {
    while (at<long.length && observationDifference(long[at],record)) at++;
    if (at===long.length) return;
    earliest.push(at++);
  }
  at=long.length-1;
  for (let i=short.length-1;i>=0;i--) {
    while (at>earliest[i] && observationDifference(long[at],short[i])) at--;
    if (at!==earliest[i]) return {engine,ambiguous:true as const};
    at--;
  }
  const paired=new Set(earliest);
  const unmatched=long.flatMap((record,index)=>paired.has(index) ? [] : [{record,position:index+1}]);
  return {engine,ambiguous:false as const,unmatched};
}

// 仅按回执原顺序比较，不把未报告的步骤记作零次，也不合并同一行的重复访问。
export function compareHostRecords(report: Pick<GameReport,'engines'|'host'>) {
  const missing=report.engines.filter(engine=>!report.host?.[engine]?.length);
  const {Unity=[],Godot=[]}=report.host??{};
  const paired=!!(Unity.length && Godot.length);
  const rows=Array.from({length:Math.max(Unity.length,Godot.length)},(_,at)=>{
    const a=Unity[at], b=Godot[at];
    const difference=!paired ? null : !a || !b ? 'short'
      : observationDifference(a,b);
    return {at,difference,Unity:a,Godot:b};
  });
  return {missing,paired,rows,alignment:alignHostRecords(Unity,Godot),first:rows.find(row=>row.difference)};
}

export function parseGameReport(text: string, arc?: string, routes?: readonly unknown[]): GameReport {
  const value = JSON.parse(text);
  if (value?.format !== 'sparkarc.replay.v1' || typeof value.baseline !== 'string' ||
    !/^[a-f0-9]{64}$/.test(value.baseline) || typeof value.note !== 'string' || value.note.length > 4096 ||
    !Number.isInteger(value.routes) || value.routes < 1 || value.routes > 128 ||
    !Array.isArray(value.engines) || !value.engines.length || new Set(value.engines).size !== value.engines.length ||
    value.engines.some((name: unknown) => name !== 'Unity' && name !== 'Godot')) {
    throw new Error('invalid_report');
  }
  const checks = value.lost_ack;
  if (checks !== undefined && (!Array.isArray(checks) || !checks.length ||
      new Set(checks).size !== checks.length ||
      checks.some(engine => !value.engines.includes(engine) || !value.host?.[engine]?.length)))
    throw new Error('invalid_lost_ack');
  if (value.host !== undefined) {
    const host = value.host;
    if (!host || typeof host !== 'object' || Array.isArray(host) || !Object.keys(host).length)
      throw new Error('invalid_host');
    const lines = arc?.split(/\r\n?|\n/);
    for (const [engine, events] of Object.entries(host)) {
      if (!value.engines.includes(engine) || !Array.isArray(events) || !events.length || events.length > 32)
        throw new Error('invalid_host');
      for (const event of events) {
        if (!Number.isSafeInteger(event?.line) || event.line < 1 || (lines && !lines[event.line - 1]?.trim()) ||
            !['action', 'state', 'rejected'].includes(event.kind) || !Number.isInteger(event.count) ||
            event.count > 99999 || (event.kind === 'rejected' ? event.count !== 0 : event.count < 1))
          throw new Error('invalid_observation');
        if (event.samples !== undefined) {
          if (!Array.isArray(event.samples) || event.samples.length > 3) throw new Error('invalid_sample');
          const used=new Set<number>();
          for (const point of event.samples) {
            if (!Number.isInteger(point?.route) || point.route<0 || point.route>=value.routes || used.has(point.route) ||
                !Number.isInteger(point.step) || point.step<0 || point.step>=4096 ||
                !Number.isInteger(point.choices) || point.choices<0 || point.choices>point.step ||
                !Number.isInteger(point.events) || point.events<0 || point.events>128) throw new Error('invalid_sample');
            const route=routes?.[point.route] as { choices?:unknown; events?:unknown } | undefined;
            if (routes && (!Array.isArray(route?.choices) || route.choices.length<point.choices ||
                (point.events && (!Array.isArray(route.events) || route.events.length<point.events)))) {
              throw new Error('invalid_sample');
            }
            used.add(point.route);
          }
        }
      }
    }
  }
  if (value.recovery !== undefined) {
    if (!value.recovery || typeof value.recovery !== 'object' || Array.isArray(value.recovery) ||
        Object.entries(value.recovery).some(([engine,kind])=>!value.engines.includes(engine) ||
          (kind!=='memory' && kind!=='restart'))) throw new Error('invalid_recovery');
  }
  if (value.event_coverage !== undefined) {
    const { total, paired, examples } = value.event_coverage ?? {};
    if (!Number.isSafeInteger(total) || total < 1 || !Number.isSafeInteger(paired) ||
        paired < 0 || paired > total || !Array.isArray(examples) || examples.length > Math.min(5, total - paired)) {
      throw new Error('invalid_coverage');
    }
    const lines = new Set<number>();
    for (const gap of examples) {
      if (!Number.isSafeInteger(gap?.line) || gap.line < 1 || lines.has(gap.line) ||
          !['waiting', 'received', 'both'].includes(gap.missing)) throw new Error('invalid_gap');
      lines.add(gap.line);
    }
  }
  const changes = value.changes;
  if (changes !== undefined) {
    if (typeof changes?.script !== 'boolean' || typeof changes.intent !== 'boolean' ||
      !Array.isArray(changes.updated) || !Array.isArray(changes.added) ||
      !Number.isInteger(changes.removed) || changes.removed < 0 || changes.removed > 128) {
      throw new Error('invalid_changes');
    }
    if (changes.saves !== undefined && !['same', 'dialogue', 'structure'].includes(changes.saves)) {
      throw new Error('invalid_save_review');
    }
    const indices = [...changes.updated, ...changes.added];
    if (new Set(indices).size !== indices.length ||
      indices.some(index => !Number.isInteger(index) || index < 0 || index >= value.routes)) {
      throw new Error('invalid_indices');
    }
    if (changes.first !== undefined) {
      if (!Array.isArray(changes.first) || changes.first.length > value.routes) throw new Error('invalid_points');
      const used = new Set<number>(changes.added);
      for (const point of changes.first) {
        if (!point || !Number.isInteger(point.route) || point.route < 0 || point.route >= value.routes ||
            used.has(point.route) || !Number.isInteger(point.step) || point.step < 0 || point.step > 4096 ||
            !Number.isSafeInteger(point.line) || point.line < 0 || !pointKinds.includes(point.kind)) {
          throw new Error('invalid_point');
        }
        used.add(point.route);
      }
    }
  }
  return value;
}

/** 只展示本地已核对版本的路线，回执不提供渲染用的原文。 */
export function replayOutcomes(routes: readonly unknown[], changes: GameReport['changes']) {
  return routes.flatMap((route, index) => {
    if (!route || typeof route !== 'object') return [];
    const stop = 'stop' in route && typeof route.stop === 'string' && ['played', 'blocked', 'missing', 'event'].includes(route.stop)
      ? route.stop : '';
    const scene = stop && 'stop_scene' in route && typeof route.stop_scene === 'string' ? route.stop_scene : '';
    const ending = 'ending' in route && typeof route.ending === 'string' ? route.ending : '';
    if (!ending && !stop) return [];
    const choices = 'choices' in route && Array.isArray(route.choices)
      ? route.choices.filter(choice => typeof choice === 'string') : [];
    const badge = changes?.added.includes(index) ? 'gameExport.routeAdded'
      : changes?.updated.includes(index) ? 'gameExport.routeUpdated' : '';
    const point = changes?.first?.find(item => item.route === index);
    return [{ index, choice: choices.join(' → '), ending, stop, scene, badge, point }];
  });
}

export async function gameBaseline(arc: string, routes: readonly unknown[], intent: string) {
  return gameDigest([arc, routes, intent.trim()]);
}

export async function gameDigest(parts: readonly unknown[]) {
  return textDigest(JSON.stringify(parts));
}

export async function handoffOrigin(draft: import('./gameTrial').ReviewDraft) {
  const [script, routes, intent] = await Promise.all([
    textDigest(draft.source), gameDigest(draft.routes), textDigest(draft.intent),
  ]);
  return { script, routes, intent };
}
