const BASE_URL = '/api';

type ParamValue = string | number | boolean | undefined | readonly (string | number)[];
type Params = Record<string, ParamValue>;

/** Normalised error for every failed request: {detail, code} from the backend. */
export class ApiError extends Error {
  readonly status: number;
  readonly code: string;

  constructor(status: number, code: string, message: string) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
    this.code = code;
  }
}

function buildUrl(path: string, params?: Params): string {
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params ?? {})) {
    if (value === undefined) continue;
    // Repeated keys (e.g. account_ids=1&account_ids=2) need append, not set.
    if (Array.isArray(value)) {
      for (const item of value) search.append(key, String(item));
    } else {
      search.set(key, String(value));
    }
  }
  const query = search.toString();
  return `${BASE_URL}${path}${query ? `?${query}` : ''}`;
}

async function readError(response: Response): Promise<{ code: string; detail: string }> {
  try {
    const body: unknown = await response.json();
    if (
      typeof body === 'object' &&
      body !== null &&
      'detail' in body &&
      'code' in body &&
      typeof body.detail === 'string' &&
      typeof body.code === 'string'
    ) {
      return { code: body.code, detail: body.detail };
    }
  } catch {
    // Body was not JSON; fall through to the generic message.
  }
  return { code: 'HTTP_ERROR', detail: `Request failed (${response.status}).` };
}

interface RequestOptions {
  params?: Params;
  signal?: AbortSignal;
  method?: 'GET' | 'POST' | 'PUT' | 'PATCH' | 'DELETE';
  body?: unknown;
}

/** Runs the fetch and turns any failure into an `ApiError`. */
async function send(path: string, options: RequestOptions): Promise<Response> {
  const { body } = options;
  let response: Response;
  try {
    response = await fetch(buildUrl(path, options.params), {
      method: options.method ?? 'GET',
      headers: {
        Accept: 'application/json',
        ...(body === undefined ? {} : { 'Content-Type': 'application/json' }),
      },
      body: body === undefined ? undefined : JSON.stringify(body),
      signal: options.signal,
    });
  } catch (err) {
    if (err instanceof DOMException && err.name === 'AbortError') throw err;
    throw new ApiError(0, 'NETWORK_ERROR', 'Cannot reach the API. Is the backend running?');
  }

  if (!response.ok) {
    const { code, detail } = await readError(response);
    throw new ApiError(response.status, code, detail);
  }
  return response;
}

export async function request<T>(path: string, options: RequestOptions = {}): Promise<T> {
  const response = await send(path, options);
  // 204 No Content (e.g. DELETE) has an empty body and nothing to parse.
  if (response.status === 204) return undefined as T;
  return (await response.json()) as T;
}

/** Fetches a text response such as the transactions CSV export. */
export async function requestText(path: string, options: RequestOptions = {}): Promise<string> {
  const response = await send(path, options);
  return await response.text();
}

export function getHealth(signal?: AbortSignal): Promise<{ status: string }> {
  return request('/health', { signal });
}
