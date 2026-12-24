export class ApiError extends Error {
  status: number;
  constructor(message: string, status: number) {
    super(message);
    this.status = status;
  }
}

async function rawRequest<T>(
  path: string,
  init: RequestInit & { json?: unknown } = {}
): Promise<T> {
  const headers = new Headers(init.headers);
  let body = init.body;
  if (init.json !== undefined) {
    headers.set("Content-Type", "application/json");
    body = JSON.stringify(init.json);
  }

  const res = await fetch(path, {
    ...init,
    headers,
    body,
    credentials: "include",
  });

  if (res.status === 204) {
    return undefined as T;
  }

  let data: Record<string, unknown> | null = null;
  try {
    data = (await res.json()) as Record<string, unknown>;
  } catch {
    data = null;
  }

  if (!res.ok) {
    const msg =
      data && typeof data.detail === "string"
        ? data.detail
        : `خطای ارتباط با سرور (HTTP ${res.status})`;
    throw new ApiError(msg, res.status);
  }
  return data as T;
}

export async function apiFetch<T>(
  path: string,
  init: RequestInit & { json?: unknown } = {}
): Promise<T> {
  try {
    return await rawRequest<T>(path, init);
  } catch (err) {
    if (err instanceof ApiError && err.status === 401 && !path.includes("/auth/")) {
      try {
        await rawRequest("/api/v1/auth/refresh", {
          method: "POST",
          json: { set_cookies: true },
        });
        return await rawRequest<T>(path, init);
      } catch {
        throw err;
      }
    }
    throw err;
  }
}

export function hasPerm(perms: string[] | undefined, required: string): boolean {
  if (!perms) return false;
  return perms.includes("*") || perms.includes(required);
}

export function hasAnyPerm(perms: string[] | undefined, options: string[]): boolean {
  return options.some((opt) => hasPerm(perms, opt));
}

export function formatIrr(value: string | number | null | undefined): string {
  if (value === null || value === undefined || value === "") return "-";
  const num = Number(value);
  if (Number.isNaN(num)) return String(value);
  return num.toLocaleString("fa-IR");
}

export function formatNumberFa(value: string | number | null | undefined): string {
  if (value === null || value === undefined || value === "") return "-";
  const num = Number(value);
  if (Number.isNaN(num)) return String(value);
  return num.toLocaleString("fa-IR");
}

export function formatJalaliDate(iso: string | Date | null | undefined): string {
  if (!iso) return "-";
  const d = iso instanceof Date ? iso : new Date(iso);
  if (Number.isNaN(d.getTime())) return String(iso);
  try {
    return new Intl.DateTimeFormat("fa-IR-u-ca-persian", {
      year: "numeric",
      month: "long",
      day: "numeric",
    }).format(d);
  } catch {
    return d.toLocaleDateString("fa-IR");
  }
}

export function formatJalaliDateTime(iso: string | Date | null | undefined): string {
  if (!iso) return "-";
  const d = iso instanceof Date ? iso : new Date(iso);
  if (Number.isNaN(d.getTime())) return String(iso);
  try {
    return new Intl.DateTimeFormat("fa-IR-u-ca-persian", {
      month: "short",
      day: "numeric",
      hour: "2-digit",
      minute: "2-digit",
    }).format(d);
  } catch {
    return d.toLocaleString("fa-IR");
  }
}
