import type { StoryScene } from '@/utils/scriptProgress';
import { exact, field } from './ideaFile';
import { issueKinds, readCard, replayTrail, storyLocation, type PlaytestPoint, type PlaytestSnapshot } from './playtestCard';

export const caseLimit = 2 * 1024 * 1024;
const format = 'sparkarc.revisit.v1';
type Visit = NonNullable<ReturnType<typeof replayTrail>>[number];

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

export function exportRevisit(snapshot: PlaytestSnapshot, stories: StoryScene[], raw: string) {
  if (!snapshot.owner) throw new Error('owner');
  const card = readCard(raw, snapshot.snapshot, stories);
  if (!card || card === 'mismatch' || !card.history || !card.trail) throw new Error('card');
  const rows = card.history.map(visit => describeVisit(stories, visit));
  const data = { format, snapshot: snapshot.snapshot, kind: card.kind, point: card.point, trail: card.trail, rows };
  const blob = new Blob([JSON.stringify(data)], { type: 'application/json' });
  if (blob.size > caseLimit) throw new Error('size');
  return blob;
}

export function checkRevisit(snapshot: PlaytestSnapshot, stories: StoryScene[], raw: string) {
  if (!snapshot.owner || raw.length > caseLimit) throw new Error('invalid');
  const record: unknown = JSON.parse(raw);
  if (!exact(record, ['format','snapshot','kind','point','trail','rows']) || record.format !== format
      || !exact(record.trail, ['start','steps']) || !Array.isArray(record.trail.steps)
      || !Array.isArray(record.rows) || record.rows.length !== record.trail.steps.length + 1) throw new Error('invalid');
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
  return { history, kind, changes, previous };
}
