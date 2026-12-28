import { transitions, type QuestStep } from './questRules.ts';
import type { IdeaContent } from './ideaDrafts';
import { compileExcerpt, validConsequence, type StageBranch } from './excerptScene.ts';

export const ideaFormat = 'sparkarc.idea.v1';
export const ideaMaxBytes = 256 * 1024;

export function exact(value: unknown, keys: string[], optional: string[] = []): value is Record<string, unknown> {
  return !!value && typeof value === 'object' && !Array.isArray(value) &&
    keys.every(key => Object.hasOwn(value, key)) &&
    Object.keys(value).every(key => keys.includes(key) || optional.includes(key));
}

export function field(value: unknown, max: number, optional = false) {
  if (typeof value !== 'string' || value.length > max || (!optional && !value.trim())) {
    throw new Error('invalid_field');
  }
  return value;
}

function readQuest(value:unknown):QuestStep {
  if (!exact(value,['name','step'],['requires','excludes']) || typeof value.step !== 'string' ||
      !Object.hasOwn(transitions,value.step)) throw new Error('invalid_quest');
  return { name:field(value.name,48),step:value.step as QuestStep['step'],
    requires:field(value.requires ?? '',48,true),excludes:field(value.excludes ?? '',48,true) };
}

export function readConsequence(c: unknown) {
  if (!exact(c, ['cost', 'event', 'reward', 'text'], ['owned','quest']) ||
      (c.owned !== undefined && typeof c.owned !== 'boolean')) throw new Error('invalid_consequence');
  const result = {
    ...(c.quest !== undefined && {quest:readQuest(c.quest)}),
    ...(c.owned === true && { owned:true }),
    cost: field(c.cost, 48, true), reward: field(c.reward, 48, true),
    event: field(c.event, 48, true), text: field(c.text, 2048),
  };
  if (!validConsequence(result)) throw new Error('invalid_consequence');
  return result;
}

function readBranch(b: unknown, fork: boolean): StageBranch {
  if (!exact(b, ['label', 'outcome'], ['lightMain', 'consequence']) ||
      (b.lightMain !== undefined && typeof b.lightMain !== 'boolean')) throw new Error('invalid_branch');
  return {
    label: field(b.label, 128, !fork), outcome: field(b.outcome, 2048, !fork),
    lightMain: b.lightMain === true,
    ...(b.consequence != null && { consequence: readConsequence(b.consequence) }),
  };
}

export function compileIdea(content: IdeaContent, scene: string) {
  if (!scene.trim() || /[\r\n<>@#]/.test(scene) || /^branch_[12]$/.test(scene.trim())) return null;
  return compileExcerpt(scene.trim(), content.speaker, content.dialogue ?? content.novel,
    content.fork ? content.branches : []);
}

// 完整作品只携带可编辑内容。不能携带项目、保存版本、外部资源或任意动作。
export function parseIdeaFile(value: unknown) {
  if (!exact(value, ['format', 'scene', 'seed', 'novel', 'speaker', 'dialogue', 'fork', 'branches'], ['intent']) ||
      value.format !== ideaFormat || typeof value.fork !== 'boolean' ||
      !Array.isArray(value.branches) || value.branches.length !== 2) throw new Error('invalid_idea');
  const fork = value.fork;
  const content = {
    scene: field(value.scene, 128), seed: field(value.seed, 8192), novel: field(value.novel, 8192, true),
    speaker: field(value.speaker, 64, true), intent: field(value.intent === undefined ? '' : value.intent, 2048, true),
    dialogue: value.dialogue === null ? null : field(value.dialogue, 8192),
    fork, branches: value.branches.map(row => readBranch(row, fork)),
  };
  const compiled = compileIdea(content, content.scene);
  if (!compiled) throw new Error('invalid_script');
  return { content, compiled };
}
