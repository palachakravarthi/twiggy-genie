import { useEffect, useRef, useState } from "react";
import type { Msg } from "../types";
import type { ChatMeta } from "../useGenie";
import { Prose } from "./Prose";

const IDEAS = [
  "Something spicy under ₹300, no peanuts",
  "A light lunch",
  "Chicken biryani for two",
  "Order from Dosa Junction 7, whatever you recommend",
];

interface Props {
  messages: Msg[];
  busy: boolean;
  error: string | null;
  awaitingConfirm: boolean;
  onSend: (text: string) => void;
  onStop: () => void;
  previous: ChatMeta | null;
  onOpenChat: (id: string) => void;
}

export function Chat({ messages, busy, error, awaitingConfirm, onSend, onStop, previous, onOpenChat }: Props) {
  const [draft, setDraft] = useState("");
  const logRef = useRef<HTMLDivElement>(null);
  const taRef = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    const el = logRef.current;
    if (el) el.scrollTop = el.scrollHeight;
  }, [messages, busy, error]);

  useEffect(() => {
    const ta = taRef.current;
    if (!ta) return;
    ta.style.height = "auto";
    ta.style.height = Math.min(ta.scrollHeight, 150) + "px";
  }, [draft]);

  const submit = () => {
    if (!draft.trim() || busy) return;
    onSend(draft);
    setDraft("");
  };

  return (
    <section className="chat" aria-label="Chat with Genie">
      <div className="log" ref={logRef} role="log">
        <div className="log-inner">
          {messages.length === 0 && (
            <div className="ideas">
              {previous && (
                <button type="button" className="back-link" disabled={busy} onClick={() => onOpenChat(previous.id)}>
                  ← Back to “{previous.title}”
                </button>
              )}
              <p className="ideas-title">Try asking for</p>
              <ul>
                {IDEAS.map((idea) => (
                  <li key={idea}>
                    <button type="button" onClick={() => onSend(idea)} disabled={busy}>
                      {idea}
                    </button>
                  </li>
                ))}
              </ul>
            </div>
          )}

          {messages.map((m) =>
            m.role === "user" ? (
              <div key={m.id} className="msg user">
                <p>{m.text}</p>
              </div>
            ) : m.text || m.streaming ? (
              <div key={m.id} className={`msg genie${m.streaming ? " live" : ""}`}>
                <span className="who">Genie</span>
                {m.text ? <Prose text={m.text} /> : <p className="working">Working on it…</p>}
              </div>
            ) : null,
          )}

          {error && (
            <p className="alert" role="alert">
              {error}
            </p>
          )}
        </div>
      </div>

      <div className="composer">
        {awaitingConfirm && !busy && (
          <div className="confirm">
            <span>Genie is waiting for your confirmation.</span>
            <div>
              <button type="button" className="primary small" onClick={() => onSend("yes")}>
                Place order
              </button>
              <button type="button" className="ghost small" onClick={() => taRef.current?.focus()}>
                Change something
              </button>
            </div>
          </div>
        )}
        <div className="box">
          <textarea
            ref={taRef}
            rows={1}
            value={draft}
            placeholder="What would you like to eat?"
            aria-label="Message Genie"
            onChange={(e) => setDraft(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey) {
                e.preventDefault();
                submit();
              }
            }}
          />
          {busy ? (
            <button type="button" className="ghost" onClick={onStop}>
              Stop
            </button>
          ) : (
            <button type="button" className="primary" onClick={submit} disabled={!draft.trim()}>
              Send
            </button>
          )}
        </div>
      </div>
    </section>
  );
}
