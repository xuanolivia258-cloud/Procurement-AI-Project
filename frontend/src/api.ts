export class ApiError extends Error {
  status: number;
  code?: string;
  constructor(status: number, message: string, code?: string) {
    super(message); this.status = status; this.code = code;
  }
}

export const AUTH_REQUIRED_EVENT = 'cari:authentication-required';

let workspaceAccount: string | undefined;
export function bindWorkspaceAccount(account: string) {
  workspaceAccount = account;
  return () => { workspaceAccount = undefined; };
}

export const appBase = (import.meta.env.BASE_URL || '/').replace(/\/$/, '');

export function appUrl(path: string) {
  if (!appBase || path === appBase || path.startsWith(`${appBase}/`)) return path;
  return `${appBase}${path.startsWith('/') ? path : `/${path}`}`;
}

export async function api<T>(path: string, options: RequestInit = {}): Promise<T> {
  const headers = new Headers(options.headers);
  if (!headers.has('Content-Type')) headers.set('Content-Type', 'application/json');
  if (workspaceAccount && path.startsWith('/api/') && !path.startsWith('/api/auth/')) {
    headers.set('X-Procurement-Account', workspaceAccount);
  }
  const response = await fetch(appUrl(path), {
    credentials: 'include',
    ...options,
    headers,
  });
  if (!response.ok) {
    const body = await response.json().catch(() => ({}));
    const detail = body.error || body.detail || body;
    if (
      ((response.status === 401 && detail.code === 'AUTHENTICATION_REQUIRED')
        || (response.status === 409 && detail.code === 'ACCOUNT_CHANGED')
        || (response.status === 403 && detail.code === 'ACCESS_DENIED'))
      && !path.startsWith('/api/auth/')
      && typeof window !== 'undefined'
    ) {
      // Recheck both identity and procurement grants after a session change.
      window.dispatchEvent(new Event(AUTH_REQUIRED_EVENT));
    }
    throw new ApiError(response.status, detail.message || 'Request failed.', detail.code);
  }
  if (response.status === 204) return undefined as T;
  return response.json();
}

export function queryString(values: Record<string, string | number | boolean | undefined>) {
  const params = new URLSearchParams();
  Object.entries(values).forEach(([key, value]) => {
    if (value !== undefined && value !== '') params.set(key, String(value));
  });
  return params.toString();
}
