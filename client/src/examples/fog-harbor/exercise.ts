import { exercise } from './manifest.json';
import type { ReplayLine } from '@/services/arcReplay';

// 只给教学样句提供可选替换，不加载示例播放器、不自动改动作者的副本。
export function exerciseSuggestion(scene: string, position: ReplayLine) {
  const node = position.node;
  return scene === exercise.scene && node.speaker === exercise.speaker && node.txt === exercise.original
    ? exercise.replacement : undefined;
}
