import { parseWorldviewFields, type WorldviewSection } from './worldviewMarkdown.ts';

export type PropertyKind = 'text' | 'choice' | 'link';
export type PropertySpec = { name:string; kind:PropertyKind; options:string[] };
type FieldTemplate = string | { link:string } | { name:string; options:string[] };
const templates = {
  item:['origin','purpose',{link:'holder'},{name:'state',options:['lost','held','used']}],
  job:['work',{link:'team'},{link:'needed'},'taboo'],
  faction:['goal','home',{link:'connected'},{name:'stance',options:['ally','neutral','enemy']}],
  skill:['effect','cost',{link:'requires'},{name:'trigger',options:['active','passive','event']}],
  quest:['wish',{link:'prior'},{link:'object'},{name:'path',options:['main','side','hidden']},'failure'],
} satisfies Record<string, FieldTemplate[]>;
type CardKind = keyof typeof templates;
export const cardKinds = Object.keys(templates) as CardKind[];

export function cardBody(kind:CardKind, translate:(key:string)=>string) {
  const text = (key:string) => translate('worldCard.' + kind + 'Fields.' + key);
  return templates[kind].map((field:FieldTemplate) => {
    let title: string;
    if (typeof field === 'string') title = text(field);
    else if ('link' in field) title = propertyLabel({ name:text(field.link), kind:'link', options:[] });
    else title = propertyLabel({ name:text(field.name), kind:'choice', options:field.options.map(text) });
    return '- ' + title + '：';
  }).join('\n');
}

export function validOptions(values: string[]) {
  return values.length >= 2 && values.length <= 24 && new Set(values).size === values.length &&
    values.every(value => value.length > 0 && value.length <= 64 && !/[|：:\r\n〔〕]/.test(value));
}

/** 约定只占字段名末尾。无法识别的标签留给原本的自由文本编辑器。 */
export function propertySpec(label: string): PropertySpec {
  const match = /^(.+?) (↗|〔([^〔〕]+)〕)$/.exec(label);
  if (match?.[2] === '↗') return { name:match[1], kind:'link', options:[] };
  if (match?.[3]) {
    const options = match[3].split('|').map(value => value.trim());
    if (validOptions(options)) return { name:match[1], kind:'choice', options };
  }
  return { name:label, kind:'text', options:[] };
}

export function propertyLabel({ name, kind, options }: PropertySpec) {
  if (kind === 'choice') return name + ' 〔' + options.join(' | ') + '〕';
  if (kind === 'link') return name + ' ↗';
  return name;
}

export function propertyIssue(spec: PropertySpec, value:string, titles:Map<string, number | null>, owner:number) {
  if (!value) return;
  if (spec.kind === 'choice' && !spec.options.includes(value)) return 'unlisted';
  if (spec.kind === 'link') {
    const end = titles.get(value);
    if (end == null || end === owner) return 'broken';
  }
}

export type CardReference = { section:number; line:number; name:string };

export function worldLinks(sections: WorldviewSection[]) {
  const titles = new Map<string, number | null>();
  const incoming = new Map<string, CardReference[]>();
  const issues: { section:number; line:number; name:string; value:string; reason:'broken'|'unlisted' }[] = [];
  for (const {legacy,title,index} of sections) {
    if (!legacy) titles.set(title, titles.has(title) ? null : index);
  }
  for (const section of sections) {
    if (section.legacy) continue;
    for (const { label, value, lineIndex } of parseWorldviewFields(section.body)) {
      if (!value) continue;
      const spec = propertySpec(label);
      const reason = propertyIssue(spec, value, titles, section.index);
      if (reason) issues.push({section:section.index, line:lineIndex, name:spec.name, value, reason});
      else if (spec.kind === 'link') {
        if (!incoming.has(value)) incoming.set(value, []);
        incoming.get(value)!.push({section:section.index, line:lineIndex, name:spec.name});
      }
    }
  }
  return { titles, incoming, issues };
}
