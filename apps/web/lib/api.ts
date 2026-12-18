const rawApiUrl = (
  process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000/api/v1"
).replace(/\/+$/, "");

export const API_BASE_URL = rawApiUrl.endsWith("/api/v1")
  ? rawApiUrl
  : `${rawApiUrl}/api/v1`;

export class ApiError extends Error {
  status: number;
  detail: string;

  constructor(status: number, detail: string) {
    super(detail);
    this.status = status;
    this.detail = detail;
  }
}

export function getStoredToken(): string | null {
  if (
    typeof window === "undefined" ||
    !window.localStorage ||
    typeof window.localStorage.getItem !== "function"
  ) {
    return null;
  }
  return window.localStorage.getItem("truzon_token");
}

export function setStoredToken(token: string | null): void {
  if (
    typeof window === "undefined" ||
    !window.localStorage ||
    typeof window.localStorage.setItem !== "function"
  ) {
    return;
  }
  if (token) {
    window.localStorage.setItem("truzon_token", token);
  } else {
    window.localStorage.removeItem("truzon_token");
  }
}

async function parseErrorResponse(res: Response): Promise<string> {
  try {
    const data = await res.json();
    if (typeof data?.detail === "string") return data.detail;
    if (Array.isArray(data?.detail)) {
      return data.detail.map((d: { msg?: string }) => d.msg || JSON.stringify(d)).join("; ");
    }
    return data?.message || `Request failed (${res.status})`;
  } catch {
    return `Request failed with status ${res.status}`;
  }
}

export async function apiRequest<T>(
  path: string,
  options: RequestInit & { skipAuth?: boolean } = {}
): Promise<T> {
  const { skipAuth, headers, body, ...rest } = options;
  const reqHeaders = new Headers(headers);

  if (!skipAuth) {
    const token = getStoredToken();
    if (token) {
      reqHeaders.set("Authorization", `Bearer ${token}`);
    }
  }

  if (body && !(body instanceof FormData) && !reqHeaders.has("Content-Type")) {
    reqHeaders.set("Content-Type", "application/json");
  }

  const res = await fetch(`${API_BASE_URL}${path}`, {
    ...rest,
    headers: reqHeaders,
    body,
  });

  if (!res.ok) {
    const detail = await parseErrorResponse(res);
    throw new ApiError(res.status, detail);
  }

  if (res.status === 204) {
    return undefined as T;
  }
  return (await res.json()) as T;
}

export async function apiDownloadBlob(path: string): Promise<Blob> {
  const token = getStoredToken();
  const headers = new Headers();
  if (token) headers.set("Authorization", `Bearer ${token}`);

  const fullUrl = path.startsWith("http")
    ? path
    : path.startsWith("/api/v1")
    ? `${API_BASE_URL.replace(/\/api\/v1$/, "")}${path}`
    : `${API_BASE_URL}${path}`;

  const res = await fetch(fullUrl, { headers });
  if (!res.ok) {
    throw new ApiError(res.status, await parseErrorResponse(res));
  }
  return await res.blob();
}
