import { request } from './client';
import type { Workspace, WorkspaceUpdate } from './types';

export function getWorkspace(signal?: AbortSignal): Promise<Workspace> {
  return request('/workspace', { signal });
}

export function updateWorkspace(body: WorkspaceUpdate, signal?: AbortSignal): Promise<Workspace> {
  return request('/workspace', { method: 'PATCH', body, signal });
}
