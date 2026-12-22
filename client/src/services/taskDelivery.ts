type ReceiptKind = 'committed' | 'partial' | 'write_reported' | 'background_started';

export type DeliveryReceipt = {
  kind: ReceiptKind;
  versions: string[];
  writes: string[];
  children: string[];
};

function list(items: unknown, key: string) {
  if (!Array.isArray(items)) return [];
  return items.map(item => item?.[key]).filter((value): value is string =>
    typeof value === 'string' && value.length > 0 && value.length <= 256);
}

export function deliveryReceipt(metadata: Record<string, any> | undefined): DeliveryReceipt | null {
  const delivery = metadata?.delivery;
  if (!delivery || !['completed', 'error', 'cancelled'].includes(metadata?.stream_status)) return null;
  const { kind } = delivery;
  if (!['committed', 'partial', 'write_reported', 'background_started'].includes(kind)) return null;
  const versions = list(delivery.versions, 'revision').filter(value => /^[0-9a-f]{64}$/.test(value));
  const writes = list(delivery.writes, 'tool_name');
  const children = list(delivery.children, 'runId');
  if (kind === 'committed' && !versions.length) return null;
  return { kind, versions, writes, children };
}
