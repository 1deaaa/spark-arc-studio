import type { NovelNote, StoryClock, StoryJourney } from '@/services/novelSearch';

function minuteOf({ day, clock }: StoryClock) {
  const [h, m] = clock.split(':').map(Number);
  return (day - 1) * 1440 + h * 60 + m;
}
export function clockAt(value: number): StoryClock {
  const two = (n: number) => String(n).padStart(2, '0');
  return { day: Math.floor(value / 1440) + 1, clock: two(Math.floor(value / 60) % 24) + ':' + two(value % 60) };
}

function validClock(value: StoryClock) {
  return Number.isInteger(value.day) && value.day >= 1 && value.day <= 1000000 &&
    /^([01]\d|2[0-3]):[0-5]\d$/.test(value.clock);
}

export function invalidJourney(value?: StoryJourney | null) {
  if (!value) return false;
  const { at, until, minutes } = value;
  return !!(at && !validClock(at)) || !!(until && (!at || !validClock(until) || minuteOf(at) > minuteOf(until))) ||
    !Number.isInteger(minutes) || minutes < 0 || minutes > 1000000000;
}

export function copyNote(note: NovelNote): NovelNote {
  const j = note.moment?.journey;
  const journey = j ? { ...j, at: j.at && { ...j.at }, until: j.until && { ...j.until } } : j;
  return { ...note, moment: note.moment ? { ...note.moment, journey } : note.moment };
}

type Stop = {
  note: NovelNote;
  route: StoryJourney;
  earliest?: number;
  arrival?: number;
  short?: number;
  reason?: 'reported' | 'cycle' | 'missing' | 'unknown' | 'upstream';
};

// 每个标记只有一个作者指定的出发点。先结算前序，缓存共享路段，不按出场顺序猜行程。
export function itinerary(notes: NovelNote[]) {
  const stops = new Map<string, Stop>();
  for (const note of notes) {
    const route = note.moment?.journey;
    if (route) stops.set(note.id, { note, route });
  }
  const done = new Set<Stop>();
  for (const stop of stops.values()) {
    let cursor: Stop | undefined = stop;
    const pending = new Set<Stop>();
    while (cursor && !done.has(cursor) && !pending.has(cursor)) {
      pending.add(cursor);
      const { from_note, reported } = cursor.route;
      cursor = from_note && !reported ? stops.get(from_note) : undefined;
    }
    const loop = cursor && pending.has(cursor);
    for (const entry of [...pending].reverse()) {
      done.add(entry);
      const { at, until, from_note, minutes, reported } = entry.route;
      const prev = from_note ? stops.get(from_note) : undefined;
      if (reported) entry.reason = 'reported';
      else if (loop) entry.reason = 'cycle';
      else if (from_note && !prev) entry.reason = 'missing';
      else if (prev?.short || prev?.reason && prev.reason !== 'unknown') entry.reason = 'upstream';
      else if (prev?.earliest !== undefined) {
        entry.arrival = prev.earliest + minutes;
        const latest = until || at;
        if (latest && entry.arrival > minuteOf(latest)) entry.short = entry.arrival - minuteOf(latest);
      } else if (prev || !at) entry.reason = 'unknown';
      // 单独给出的可信时间可以作为下一段的起点。矛盾、转述或断链不再向下推算。
      if (!entry.short && (!entry.reason || entry.reason === 'unknown')) {
        entry.earliest = at ? Math.max(minuteOf(at), entry.arrival ?? 0) : entry.arrival;
      }
    }
  }
  const narrative = [...stops.values()];
  const timed = narrative.filter(e => e.route.at).sort((a,b) => minuteOf(a.route.at!) - minuteOf(b.route.at!));
  const gaps = narrative.filter(e => !e.route.at);
  function sources(entry: Stop) {
    const chain = new Set<Stop>([entry]);
    while (entry.route.from_note && !entry.route.reported) {
      const prior = stops.get(entry.route.from_note);
      if (!prior || chain.has(prior)) break;
      chain.add(prior);
      entry = prior;
    }
    return [...chain].reverse();
  }
  return { narrative, timed, gaps, sources };
}
