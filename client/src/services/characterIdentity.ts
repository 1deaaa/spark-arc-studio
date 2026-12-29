type Role = { id: string | number; name: string };

// 同名在剧本中仍是同一个称呼。只有按编号选择档案或画面时才展示编号。
export function namesToIds(entries: Iterable<[string,string]>) {
  const ids = new Map<string, string | null>();
  for (const [id, name] of entries) {
    if (name) ids.set(name, ids.has(name) ? null : id);
  }
  return ids;
}

export function characterIdentity(roles: readonly Role[]) {
  const byId = new Map(roles.map(role => [String(role.id), role.name?.trim() || '']));
  const ids = namesToIds(byId);
  const ambiguous = (name: string) => ids.get(name.trim()) === null;
  const label = (key: string | number) => {
    const name = byId.get(String(key)) || '';
    return ambiguous(name) ? `${name} · #${key}` : name;
  };
  return { label, ambiguous };
}

export function speakerOptions(roles: readonly Role[]) {
  return [...new Set(roles.map(role => role.name?.trim() || String(role.id)))]
    .map(value => ({ label: value, value }));
}
