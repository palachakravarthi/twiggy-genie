import { SseBuffer, type SseEvent } from "./sse";
import type { Profile } from "./types";

export const API_URL: string =
  ((import.meta.env.VITE_API_URL as string | undefined) ?? "").replace(/\/+$/, "") ||
  "http://localhost:8000";

export class ApiError extends Error {
  status: number;
  code?: string;
  constructor(status: number, message: string, code?: string) {
    super(message);
    this.status = status;
    this.code = code;
  }
}

async function toError(res: Response): Promise<ApiError> {
  let message = `Request failed (${res.status}).`;
  let code: string | undefined;
  try {
    const body = await res.json();
    const e = body?.error ?? body;
    code = e?.code;
    const detail = typeof body?.detail === "string" ? body.detail : undefined;
    message = e?.message ?? detail ?? message;
  } catch {
    /* not JSON */
  }
  return new ApiError(res.status, message, code);
}

// eslint-disable-next-line @typescript-eslint/no-explicit-any
async function request<T = any>(path: string, token: string | null, init: RequestInit = {}): Promise<T> {
  let res: Response;
  try {
    res = await fetch(API_URL + path, {
      ...init,
      headers: {
        "Content-Type": "application/json",
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
        ...(init.headers ?? {}),
      },
    });
  } catch {
    throw new ApiError(0, `Can't reach the server at ${API_URL}. Check that it is running and that CORS allows this site.`);
  }
  if (!res.ok) throw await toError(res);
  if (res.status === 204) return null as T;
  return (await res.json()) as T;
}

/** Creates a fresh user with this profile and returns a bearer token. */
export async function createSession(p: Profile): Promise<string> {
  const body: Record<string, unknown> = { diet: p.diet, allergens: p.allergens, city: p.city };
  if (p.budget != null) body.budget = p.budget;
  const r = await request("/api/eval/token", null, {
    method: "POST",
    body: JSON.stringify(body),
    signal: AbortSignal.timeout(120_000),
  });
  const token = r?.token ?? r?.access_token;
  if (!token) throw new ApiError(500, "The server did not return a token.");
  return String(token);
}

export const MCP_URL = `${API_URL}/mcp`;

export interface AccountDetails {
  email: string;
  password: string;
  fullName?: string;
  address?: string;
}

/** Creates a real account (email + password) with this profile and returns a bearer token. */
export async function signup(p: Profile, a: AccountDetails): Promise<string> {
  const body: Record<string, unknown> = {
    email: a.email,
    password: a.password,
    diet: p.diet,
    allergens: p.allergens,
    city: p.city,
  };
  if (p.budget != null) body.budget = p.budget;
  if (a.fullName?.trim()) body.full_name = a.fullName.trim();
  if (a.address?.trim()) body.delivery_address = a.address.trim();
  const r = await request("/api/auth/signup", null, { method: "POST", body: JSON.stringify(body), signal: AbortSignal.timeout(120_000) });
  if (!r?.token) throw new ApiError(500, "The server did not return a token.");
  return String(r.token);
}

export async function login(email: string, password: string): Promise<string> {
  const r = await request("/api/auth/login", null, {
    method: "POST",
    body: JSON.stringify({ email, password }),
    signal: AbortSignal.timeout(120_000),
  });
  if (!r?.token) throw new ApiError(500, "The server did not return a token.");
  return String(r.token);
}

/** GET /api/auth/me returns the profile row: user_id, diet, allergens, city, default_budget, delivery_address. */
export async function getMe(token: string): Promise<{ profile: Profile; userId: string }> {
  const r = await request("/api/auth/me", token);
  const p = r?.profile ?? r;
  const budget = p?.default_budget ?? p?.budget;
  return {
    userId: String(p?.user_id ?? p?.id ?? "unknown"),
    profile: {
      diet: p?.diet ?? "nonveg",
      allergens: Array.isArray(p?.allergens) ? p.allergens : [],
      city: p?.city ?? "",
      budget: budget === null || budget === undefined ? null : Number(budget),
      address: p?.delivery_address ?? null,
    },
  };
}

export const getCart = (token: string) => request("/api/cart", token);
export const clearCart = (token: string) => request("/api/cart", token, { method: "DELETE" });
export const listOrders = (token: string) => request("/api/orders", token);
export const cancelOrder = (token: string, id: string) =>
  request(`/api/orders/${encodeURIComponent(id)}/cancel`, token, { method: "POST" });

/** Request body for POST /api/chat. If your chat endpoint names these fields differently, change them here. */
export function buildChatBody(message: string, conversationId: string) {
  return { message, conversation_id: conversationId };
}

/** Streams the agent's turn. Calls onEvent for every SSE event (start, text, tool_call, tool_result, cart, order, done, error). */
export async function streamChat(
  token: string,
  message: string,
  conversationId: string,
  signal: AbortSignal,
  onEvent: (ev: SseEvent) => void,
): Promise<void> {
  let res: Response;
  try {
    res = await fetch(API_URL + "/api/chat", {
      method: "POST",
      signal,
      headers: {
        "Content-Type": "application/json",
        Accept: "text/event-stream",
        Authorization: `Bearer ${token}`,
      },
      body: JSON.stringify(buildChatBody(message, conversationId)),
    });
  } catch (e) {
    if (signal.aborted) throw e;
    throw new ApiError(0, `Can't reach the server at ${API_URL}. Check that it is running and that CORS allows this site.`);
  }
  if (!res.ok || !res.body) throw await toError(res);

  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  const buf = new SseBuffer();
  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    for (const ev of buf.push(decoder.decode(value, { stream: true }))) onEvent(ev);
  }
  for (const ev of buf.flush()) onEvent(ev);
}
