import { compileExcerpt, type StageBranch } from './excerptScene';
import { exact, field, readConsequence } from './ideaFile';

export interface BranchProposal {
  index: number;
  reason: string;
  next: StageBranch;
}

// 仅接收作者能在页面直接审阅的字段。保留原分支的动作和其他宿主信息。
export function parseProposals(value: unknown, branches: StageBranch[]): BranchProposal[] {
  if (!exact(value, ['format', 'baseline', 'changes']) || value.format !== 'sparkarc.proposal.v1' ||
      !Array.isArray(value.changes) || !value.changes.length || value.changes.length > branches.length) {
    throw new Error('invalid_proposal');
  }
  const seen = new Set<number>();
  return value.changes.map((change: unknown) => {
    if (!exact(change, ['choice', 'reason', 'label', 'outcome', 'consequence'])) throw new Error('invalid_change');
    const index = branches.findIndex(branch => branch.label.trim() === change.choice);
    if (index < 0 || seen.has(index)) throw new Error('unknown_choice');
    seen.add(index);
    const next = { ...branches[index], label: field(change.label, 128), outcome: field(change.outcome, 2048) };
    const c = change.consequence;
    if (c === null) delete next.consequence;
    else next.consequence = readConsequence(c);
    return { index, next, reason: field(change.reason, 512) };
  });
}

export function proposedBranches(branches: StageBranch[], changes: BranchProposal[], selected: number[]) {
  const result = branches.slice();
  for (const change of changes) if (selected.includes(change.index)) result[change.index] = change.next;
  // 复用试演的往返检查，避免两个单独有效的改名组合后出现重名，或正文被解释为指令。
  return compileExcerpt('预检', '', '预检', result) ? result : null;
}
