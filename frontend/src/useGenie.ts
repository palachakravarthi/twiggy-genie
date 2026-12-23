import { useCallback, useEffect, useRef, useState } from "react";
import { ApiError, streamChat } from "./api";
import { newId } from "./format";
import type { SseEvent } from "./sse";
import type { Msg, Session, ToolCall, Usage } from "./types";

/* eslint-disable @typescript-eslint/no-explicit-any */

interface Hooks {
  onCart: () => void;
  onOrder: () => void;
  onUnauthorized: () => void;
}

const CART_TOOLS = new Set(["add_to_cart", "view_cart", "place_order", "cancel_order"]);
const MAX_MESSAGES = 60;
const MAX_TOOLS = 80;

const textOf = (d: any): string => {
  if (typeof d === "string") return d;
  if (!d) return "";
  return String(d.text ?? d.delta ?? d.content ?? d.chunk ?? "");
};

const isBlocked = (v: unknown): boolean => {
  try {
    return JSON.stringify(v ?? "").includes("BLOCKED");
  } catch {
    return false;
  }
};

function resultOf(d: any): unknown {
  if (!d || typeof d !== "object") return d;
  const direct = d.result ?? d.output ?? d.content ?? d.data ?? d.error;
  if (direct !== undefined) return direct;
  // eslint-disable-next-line @typescript-eslint/no-unused-vars
  const { type, name, ok, id, call_id, ms, duration_ms, ...rest } = d;
  return Object.keys(rest).length ? rest : undefined;
}

// ---- per-account chat history, kept in this browser ----
// Each account has an index of its chats plus one entry per chat, so "New chat" never destroys the old one.
interface Saved {
  conv: string;
  messages: Msg[];
  tools: ToolCall[];
  usage: Usage;
}
export interface ChatMeta {
  id: string;
  title: string;
  updatedAt: number;
}
interface Index {
  active: string;
  items: ChatMeta[];
}
const MAX_CHATS = 30;
const indexKey = (u: string) => `twiggy.chats.${u}`;
const chatKey = (u: string, id: string) => `twiggy.chat.${u}.${id}`;
const legacyKey = (u: string) => `twiggy.chat.${u}`; // the single chat saved by the first version

const titleOf = (messages: Msg[]) => {
  const t = messages.find((m) => m.role === "user")?.text.trim() ?? "New chat";
  return t.length > 48 ? t.slice(0, 48) + "…" : t;
};
const lastTurn = (messages: Msg[]) => messages.reduce((m, x) => Math.max(m, x.turn), 0);

function readSaved(raw: string | null): Saved | null {
  if (!raw) return null;
  try {
    const s = JSON.parse(raw) as Saved;
    return {
      conv: s.conv || newId(),
      messages: (s.messages ?? []).map((m) => ({ ...m, streaming: false })),
      tools: (s.tools ?? []).map((t) => (t.status === "running" ? { ...t, status: "error" as const } : t)),
      usage: s.usage ?? { input: 0, output: 0 },
    };
  } catch {
    return null;
  }
}

function readChat(userId: string, id: string): Saved | null {
  try {
    return readSaved(localStorage.getItem(chatKey(userId, id)));
  } catch {
    return null;
  }
}

function writeIndex(userId: string, idx: Index) {
  try {
    localStorage.setItem(indexKey(userId), JSON.stringify(idx));
  } catch {
    /* storage full or unavailable */
  }
}

function loadIndex(userId: string): Index {
  try {
    const raw = localStorage.getItem(indexKey(userId));
    if (raw) {
      const i = JSON.parse(raw) as Index;
      if (i && i.active && Array.isArray(i.items)) return i;
    }
    const legacy = readSaved(localStorage.getItem(legacyKey(userId)));
    if (legacy && legacy.messages.length) {
      const id = legacy.conv;
      localStorage.setItem(chatKey(userId, id), JSON.stringify(legacy));
      localStorage.removeItem(legacyKey(userId));
      const idx: Index = { active: id, items: [{ id, title: titleOf(legacy.messages), updatedAt: Date.now() }] };
      writeIndex(userId, idx);
      return idx;
    }
  } catch {
    /* fall through to a fresh index */
  }
  return { active: newId(), items: [] };
}

function slimTool(t: ToolCall): ToolCall {
  let result = t.result;
  try {
    const s = typeof result === "string" ? result : JSON.stringify(result);
    if (s && s.length > 1500) result = s.slice(0, 1500) + "…";
  } catch {
    result = undefined;
  }
  return { ...t, result };
}

export function useGenie(session: Session | null, hooks: Hooks) {
  const userId = session?.userId ?? null;
  const [messages, setMessages] = useState<Msg[]>([]);
  const [tools, setTools] = useState<ToolCall[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [usage, setUsage] = useState<Usage>({ input: 0, output: 0 });
  const [index, setIndex] = useState<Index>({ active: "", items: [] });
  const [activeId, setActiveId] = useState("");

  const turnRef = useRef(0);
  const seqRef = useRef(0);
  const convRef = useRef(newId()); // the active chat's id, also the conversation id the server remembers it by
  const abortRef = useRef<AbortController | null>(null);
  const hooksRef = useRef(hooks);
  hooksRef.current = hooks;

  const show = (id: string, saved: Saved | null) => {
    setActiveId(id);
    convRef.current = id;
    setMessages(saved?.messages ?? []);
    setTools(saved?.tools ?? []);
    setUsage(saved?.usage ?? { input: 0, output: 0 });
    setError(null);
    turnRef.current = saved ? lastTurn(saved.messages) : 0;
  };

  // Switching account: swap in that account's chats (set during render so effects never see mixed state).
  const [loadedFor, setLoadedFor] = useState<string | null | undefined>(undefined);
  if (userId !== loadedFor) {
    setLoadedFor(userId);
    setBusy(false);
    const idx: Index = userId ? loadIndex(userId) : { active: newId(), items: [] };
    setIndex(idx);
    show(idx.active, userId ? readChat(userId, idx.active) : null);
  }

  // Save the active chat whenever a turn finishes, and keep the index current.
  useEffect(() => {
    if (!userId || busy || messages.length === 0 || !activeId) return;
    try {
      const payload: Saved = {
        conv: activeId,
        messages: messages.slice(-MAX_MESSAGES),
        tools: tools.slice(-MAX_TOOLS).map(slimTool),
        usage,
      };
      localStorage.setItem(chatKey(userId, activeId), JSON.stringify(payload));
      setIndex((prev) => {
        const items = [{ id: activeId, title: titleOf(messages), updatedAt: Date.now() }, ...prev.items.filter((i) => i.id !== activeId)];
        for (const dropped of items.slice(MAX_CHATS)) localStorage.removeItem(chatKey(userId, dropped.id));
        const next: Index = { active: activeId, items: items.slice(0, MAX_CHATS) };
        writeIndex(userId, next);
        return next;
      });
    } catch {
      /* storage full or unavailable: history just won't survive a reload */
    }
  }, [userId, activeId, busy, messages, tools, usage]);

  const handle = useCallback((ev: SseEvent, turn: number, assistantId: string) => {
    const d = ev.data;
    switch (ev.type) {
      case "text": {
        const piece = textOf(d);
        if (piece) setMessages((m) => m.map((x) => (x.id === assistantId ? { ...x, text: x.text + piece } : x)));
        break;
      }
      case "tool_call": {
        const call: ToolCall = {
          id: String(d?.id ?? d?.call_id ?? `${turn}-${++seqRef.current}`),
          turn,
          name: String(d?.name ?? "tool"),
          args: d?.args ?? d?.arguments ?? d?.input ?? {},
          status: "running",
          startedAt: Date.now(),
        };
        setTools((t) => [...t, call]);
        break;
      }
      case "tool_result": {
        const name = String(d?.name ?? "");
        const result = resultOf(d);
        const failed = d?.ok === false || d?.is_error === true;
        const status = isBlocked(result) ? "blocked" : failed ? "error" : "ok";
        const wantedId = d?.id ?? d?.call_id;
        setTools((t) => {
          let idx = wantedId ? t.findIndex((c) => c.id === String(wantedId)) : -1;
          if (idx < 0) idx = t.findIndex((c) => c.turn === turn && c.name === name && c.status === "running");
          if (idx < 0) return t;
          const copy = t.slice();
          const prev = copy[idx];
          copy[idx] = {
            ...prev,
            status,
            result,
            ms: Number(d?.ms ?? d?.duration_ms) || Date.now() - prev.startedAt,
          };
          return copy;
        });
        if (CART_TOOLS.has(name)) hooksRef.current.onCart();
        if (name === "place_order" && status === "ok") hooksRef.current.onOrder();
        if (name === "cancel_order") hooksRef.current.onOrder();
        break;
      }
      case "cart":
        hooksRef.current.onCart();
        break;
      case "order":
        hooksRef.current.onOrder();
        hooksRef.current.onCart();
        break;
      case "done": {
        const u = d?.usage;
        if (u) {
          setUsage((p) => ({
            input: p.input + (Number(u.input_tokens ?? u.prompt_tokens ?? u.input) || 0),
            output: p.output + (Number(u.output_tokens ?? u.completion_tokens ?? u.output) || 0),
          }));
        }
        break;
      }
      case "error":
        setError(typeof d === "string" ? d : String(d?.message ?? d?.error ?? "Something went wrong."));
        break;
      default:
        break;
    }
  }, []);

  const send = useCallback(
    async (text: string) => {
      const t = text.trim();
      if (!t || busy || !session) return;
      const turn = ++turnRef.current;
      const assistantId = `a${turn}`;
      setMessages((m) => [
        ...m,
        { id: `u${turn}`, role: "user", text: t, turn },
        { id: assistantId, role: "assistant", text: "", turn, streaming: true },
      ]);
      setError(null);
      setBusy(true);
      const ac = new AbortController();
      abortRef.current = ac;
      try {
        await streamChat(session.token, t, convRef.current, ac.signal, (ev) => handle(ev, turn, assistantId));
      } catch (e) {
        if (ac.signal.aborted) {
          /* stopped by the user */
        } else if (e instanceof ApiError && e.status === 401) {
          hooksRef.current.onUnauthorized();
        } else {
          setError(e instanceof Error ? e.message : "Something went wrong.");
        }
      } finally {
        setMessages((m) => m.map((x) => (x.id === assistantId ? { ...x, streaming: false } : x)));
        setTools((ts) => ts.map((c) => (c.turn === turn && c.status === "running" ? { ...c, status: "error" } : c)));
        setBusy(false);
        abortRef.current = null;
        hooksRef.current.onCart();
        hooksRef.current.onOrder();
      }
    },
    [busy, session, handle],
  );

  const stop = useCallback(() => abortRef.current?.abort(), []);

  /** Starts a fresh chat. The current one stays saved under "Chats". */
  const newChat = useCallback(() => {
    if (busy || messages.length === 0) return;
    const id = newId();
    show(id, null);
    if (userId) {
      setIndex((prev) => {
        const next = { ...prev, active: id };
        writeIndex(userId, next);
        return next;
      });
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [busy, messages.length, userId]);

  const openChat = useCallback(
    (id: string) => {
      if (busy || !userId || id === activeId) return;
      const saved = readChat(userId, id);
      if (!saved) return;
      show(id, saved);
      setIndex((prev) => {
        const next = { ...prev, active: id };
        writeIndex(userId, next);
        return next;
      });
    },
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [busy, userId, activeId],
  );

  const deleteChat = useCallback(
    (id: string) => {
      if (busy || !userId) return;
      try {
        localStorage.removeItem(chatKey(userId, id));
      } catch {
        /* ignore */
      }
      setIndex((prev) => {
        const next = { ...prev, items: prev.items.filter((i) => i.id !== id) };
        writeIndex(userId, next);
        return next;
      });
      if (id === activeId) show(newId(), null);
    },
    // eslint-disable-next-line react-hooks/exhaustive-deps
    [busy, userId, activeId],
  );

  return { messages, tools, busy, error, usage, send, stop, chats: index.items, activeId, newChat, openChat, deleteChat };
}
