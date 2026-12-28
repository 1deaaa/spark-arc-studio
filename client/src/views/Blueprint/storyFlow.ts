import type { ArcDialogueNode, ArcScene } from '@/services/arcParser';

export interface PathStep {
  labels: string[];
  target?: string;
  excerpt?: string;
  rejoins?: boolean;
}
export interface FlowScene {
  name: string;
  index: number;
  guide: string;
  steps: PathStep[];
  gated: boolean;
  changes: boolean;
}

// 按原文顺序列出决策点。分支走完会回到外层续句，场景结束不代表自动进入下一场。
function collect(nodes: ArcDialogueNode[], labels: string[], resume: boolean, output: PathStep[]) {
  for (const [i, node] of nodes.entries()) {
    const continues = resume || i + 1 < nodes.length;
    if (node.next) output.push({ labels, target: node.next });
    for (const option of node.opt ?? []) {
      const path = [...labels, option.optn];
      const before = output.length;
      collect(option.dia, path, continues, output);
      if (before === output.length) {
        output.push({ labels: path, excerpt: option.dia[0]?.txt?.slice(0, 70), rejoins: continues });
      }
    }
  }
}

export function mapScenes(scenes: ArcScene[]): FlowScene[] {
  return scenes.map((scene, index) => {
    const steps: PathStep[] = [];
    collect(scene.dia, [], false, steps);
    return {
      name: scene.scene, index, steps,
      guide: (scene.guide || scene.intro || scene.dia[0]?.txt || '').slice(0, 120),
      gated: !!(scene.trigger_event || scene.once_key || scene.conditions),
      changes: !!scene.effects,
    };
  });
}

export function targetIndex(scenes: FlowScene[]) {
  const byName = new Map<string, number>();
  for (const scene of scenes) byName.set(scene.name, byName.has(scene.name) ? -1 : scene.index);
  return byName;
}

// 只反查同一份剧本里可唯一定位的显式跳转，不能把相邻场景当作因果关系。
export function sceneLinks(scenes:FlowScene[]) {
  const index=targetIndex(scenes);
  const incoming=new Map<number,{from:number;name:string;labels:string[]}[]>();
  for (const scene of scenes) {
    for (const step of scene.steps) {
      if (!step.target) continue;
      const to=index.get(step.target);
      if (to===undefined || to<0) continue;
      const paths=incoming.get(to)??[];
      paths.push({from:scene.index,name:scene.name,labels:step.labels});
      incoming.set(to,paths);
    }
  }
  return {index,incoming};
}

export function matchingPath(scene:FlowScene,term:string) {
  if (scene.name.toLowerCase().includes(term)) return scene.name;
  for (const step of scene.steps) {
    const path=step.target?[...step.labels,step.target]:step.labels;
    if (path.some(part=>part.toLowerCase().includes(term))) return path.join(' › ');
  }
  return null;
}
