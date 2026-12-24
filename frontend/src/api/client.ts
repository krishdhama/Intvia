/**
 * API client (TDD §6.1): maps `{error:{code,message}}`, retries events 3x with backoff on
 * network errors, and keeps the session id in localStorage for resume (FR-45).
 */
import type {
  ErrorCode,
  EventResult,
  Health,
  Report,
  SessionInfo,
  Turn,
} from "./types";

export class ApiError extends Error {
  constructor(
    readonly code: ErrorCode | "network_error",
    message: string,
    readonly status: number,
  ) {
    super(message);
  }
}

type Fetch = typeof fetch;
const PENDING_KEY = "intvia.pendingSession";
export const pendingSession = () => localStorage.getItem(PENDING_KEY);
export function clearPending(id: string) {
  if (pendingSession() === id) localStorage.removeItem(PENDING_KEY);
}
export function rememberSession(id: string) {
  localStorage.setItem(SESSION_KEY, id);
  clearPending(id);
}
const SESSION_KEY = "intvia.session";

export class Client {
  constructor(
    private readonly base: string = import.meta.env.VITE_API_BASE_URL ?? "/api",
    private readonly fetchFn: Fetch = (...a) => fetch(...a),
    private readonly sleep: (ms: number) => Promise<void> = (ms) =>
      new Promise((r) => setTimeout(r, ms)),
  ) {}

  async request<T>(
    path: string,
    init: RequestInit = {},
    retries = 0,
  ): Promise<{ status: number; body: T }> {
    for (let attempt = 0; ; attempt++) {
      let res: Response;
      try {
        res = await this.fetchFn(this.base + path, init);
      } catch {
        if (attempt < retries) {
          await this.sleep(500 * 2 ** attempt);
          continue;
        }
        throw new ApiError(
          "network_error",
          "We couldn't reach the server. Check your connection.",
          0,
        );
      }
      if (res.status === 204) return { status: 204, body: undefined as T };
      const body = (await res.json()) as T & {
        error?: { code: ErrorCode; message: string };
      };
      if (!res.ok) {
        const err = body.error ?? {
          code: "internal_error" as const,
          message: "Something went wrong.",
        };
        throw new ApiError(err.code, err.message, res.status);
      }
      return { status: res.status, body };
    }
  }

  health = async () => (await this.request<Health>("/health")).body;
  status = async (id: string) =>
    (await this.request<SessionInfo>(`/sessions/${id}`)).body;
  currentTurn = async (id: string) =>
    (await this.request<Turn>(`/sessions/${id}/turn`)).body;
  start = async (id: string) =>
    (await this.request<Turn>(`/sessions/${id}/start`, { method: "POST" }))
      .body;
  remove = async (id: string) =>
    void (await this.request<undefined>(`/sessions/${id}`, {
      method: "DELETE",
    }));

  async createSession(
    resume: File,
    jd: string,
    level: string,
  ): Promise<string> {
    const recovery = pendingSession() || crypto.randomUUID();
    localStorage.setItem(PENDING_KEY, recovery);
    const form = new FormData();
    form.append("recovery_id", recovery);
    form.append("resume", resume);
    form.append("job_description", jd);
    form.append("level", level);
    const { body } = await this.request<{ session_id: string }>("/sessions", {
      method: "POST",
      body: form,
    });
    rememberSession(body.session_id);
    clearPending(recovery);
    return body.session_id;
  }

  async sendEvent(
    id: string,
    fields: Record<string, string | Blob>,
    retries = 3,
  ): Promise<EventResult> {
    const form = new FormData();
    for (const [k, v] of Object.entries(fields)) form.append(k, v);
    return (
      await this.request<EventResult>(
        `/sessions/${id}/events`,
        { method: "POST", body: form },
        retries,
      )
    ).body;
  }

  /** null while the report is still being written (202). */
  async report(id: string): Promise<Report | null> {
    const { status, body } = await this.request<Report>(
      `/sessions/${id}/report`,
    );
    return status === 202 ? null : body;
  }
}

export const savedSession = (): string | null =>
  localStorage.getItem(SESSION_KEY);
export const forgetSession = (): void => localStorage.removeItem(SESSION_KEY);
