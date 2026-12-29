import { fetchWithAuth } from './apiClient';

type ProjectApiResult = {
  success?: boolean;
  message?: string;
  [key: string]: unknown;
};

type ProjectWorkspaceMode = 'script' | 'novel';

export async function fetchProjects(): Promise<string[]> {
  const response = await fetchWithAuth('/api/projects');
  if (!response.ok) throw new Error('无法加载项目列表');
  return await response.json() as string[];
}

export async function createProject(projectName: string, workspaceMode: ProjectWorkspaceMode = 'script'): Promise<ProjectApiResult> {
  const response = await fetchWithAuth('/api/projects', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ projectName, workspaceMode }),
  });
  if (!response.ok) {
    const result = await response.json() as ProjectApiResult;
    throw new Error(result.message || '创建项目失败');
  }
  return await response.json() as ProjectApiResult;
}

export async function deleteProject(projectName: string): Promise<ProjectApiResult> {
  const response = await fetchWithAuth(`/api/projects/${projectName}`, {
    method: 'DELETE',
  });
  if (!response.ok) {
    const result = await response.json() as ProjectApiResult;
    throw new Error(result.message || '删除项目失败');
  }
  return await response.json() as ProjectApiResult;
}

export async function renameProject(projectName: string, newName: string): Promise<ProjectApiResult & { newName?: string }> {
  const response = await fetchWithAuth(`/api/projects/${projectName}`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ newName }),
  });
  if (!response.ok) {
    const result = await response.json() as ProjectApiResult;
    throw new Error(result.message || '重命名项目失败');
  }
  return await response.json() as ProjectApiResult & { newName?: string };
}

export async function exportProjectToSQLite(projectName: string, reset = true): Promise<ProjectApiResult> {
  const response = await fetchWithAuth('/api/export-to-sqlite', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ projectName, reset }),
  });
  const result = await response.json() as ProjectApiResult;
  if (!response.ok || result.success === false) {
    throw new Error(result.message || '导出失败');
  }
  return result;
}

/** 导出项目为 .spark 文件（触发浏览器下载） */
export async function exportProjectAsSpark(projectName: string): Promise<void> {
  const response = await fetchWithAuth(`/api/project/${encodeURIComponent(projectName)}/export`);
  if (!response.ok) {
    const result = await response.json().catch(() => ({ message: '导出失败' })) as ProjectApiResult;
    throw new Error(result.message || '导出失败');
  }
  // 从 Content-Disposition 提取文件名（优先 RFC 5987 filename*）
  const disposition = response.headers.get('Content-Disposition') || '';
  let filename = `${projectName}.spark`;
  const utf8Match = disposition.match(/filename\*=UTF-8''(.+?)(?:;|$)/);
  if (utf8Match) {
    filename = decodeURIComponent(utf8Match[1]);
  } else {
    const match = disposition.match(/filename="?([^"]+)"?/);
    if (match) filename = match[1];
  }

  const blob = await response.blob();
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  document.body.removeChild(a);
  URL.revokeObjectURL(url);
}

type ImportProjectResult = ProjectApiResult & {
  projectName: string;
  importedStyle?: { styleName?: string };
  warnings?: string[];
};

export type ImportPreview = {
  name: string;
  digest: string;
  conflict: boolean;
  indexed: boolean;
  bytes: number;
  counts: Record<'chapters' | 'scripts' | 'media' | 'other', number>;
  unknown: string[];
  unknown_count: number;
};

export class ProjectPackageError extends Error {
  constructor(readonly reason: 'large' | 'changed' | 'invalid' | 'failed') {
    super(reason);
  }
}

export type RestoreCheck = { files:number; identities:number; indexed:boolean; bytes:number };

async function uploadPackage<T>(file: File, preview?: ImportPreview, rehearse = false): Promise<T> {
  const form = new FormData();
  form.append('file', file);
  if (preview) {
    form.append('digest', preview.digest);
    form.append('expected_name', preview.name);
  }
  // 旧服务端不认识演练参数，仍必须停在预览，不能误创建项目。
  if (!preview || rehearse) form.append('preview', 'true');
  if (rehearse) form.append('rehearse', 'true');
  const response = await fetchWithAuth('/api/project/import', { method: 'POST', body: form });
  if (!response.ok) {
    const code = response.status;
    throw new ProjectPackageError(code === 413 ? 'large' : code === 409 ? 'changed' : code === 400 ? 'invalid' : 'failed');
  }
  return await response.json() as T;
}

export function previewProjectFromSpark(file: File) {
  return uploadPackage<ImportPreview>(file);
}

export async function rehearseProjectCopy(file: File, preview: ImportPreview) {
  const { rehearsal } = await uploadPackage<{rehearsal?:RestoreCheck}>(file, preview, true);
  if (!rehearsal || rehearsal.bytes !== preview.bytes || rehearsal.indexed !== preview.indexed ||
      rehearsal.files !== Object.values(preview.counts).reduce((total,n)=>total+n,0)) {
    throw new ProjectPackageError('failed');
  }
  return rehearsal;
}

export function importProjectFromSpark(file: File, preview: ImportPreview) {
  return uploadPackage<ImportProjectResult>(file, preview);
}
