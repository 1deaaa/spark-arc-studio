export type RenameReceipt = { id: string; count: number };

export class RenamePending extends Error {
  constructor(readonly receipt: RenameReceipt | null) {
    super('改名操作需要核对');
  }
}
