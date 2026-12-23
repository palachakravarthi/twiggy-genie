import { useEffect, useRef } from "react";
import type { ChatMeta } from "../useGenie";

interface Props {
  open: boolean;
  onClose: () => void;
  chats: ChatMeta[];
  activeId: string;
  busy: boolean;
  onOpen: (id: string) => void;
  onDelete: (id: string) => void;
  onNew: () => void;
}

export function Chats({ open, onClose, chats, activeId, busy, onOpen, onDelete, onNew }: Props) {
  const ref = useRef<HTMLDialogElement>(null);

  useEffect(() => {
    const d = ref.current;
    if (!d) return;
    if (open && !d.open) d.showModal();
    if (!open && d.open) d.close();
  }, [open]);

  return (
    <dialog ref={ref} className="dlg" onClose={onClose} onClick={(e) => e.target === ref.current && onClose()}>
      <div className="dlg-body">
        <div className="dlg-head">
          <h2>Your chats</h2>
          <button type="button" className="textbtn" onClick={onClose}>
            Close
          </button>
        </div>
        {busy && <p className="fine">Genie is replying. You can switch chats once it finishes.</p>}
        {chats.length === 0 ? (
          <p className="dlg-intro">Chats you start appear here, so you can come back to any of them.</p>
        ) : (
          <ul className="chat-list">
            {chats.map((c) => {
              const current = c.id === activeId;
              return (
                <li key={c.id} className={current ? "current" : ""}>
                  <button
                    type="button"
                    className="chat-open"
                    disabled={busy || current}
                    onClick={() => {
                      onOpen(c.id);
                      onClose();
                    }}
                  >
                    <span className="chat-title">{c.title}</span>
                    <span className="chat-meta">
                      {current ? "Current chat" : new Date(c.updatedAt).toLocaleString("en-IN", { day: "numeric", month: "short", hour: "numeric", minute: "2-digit" })}
                    </span>
                  </button>
                  <button
                    type="button"
                    className="textbtn danger"
                    disabled={busy}
                    onClick={() => {
                      if (window.confirm(`Delete “${c.title}”? This cannot be undone.`)) onDelete(c.id);
                    }}
                  >
                    Delete
                  </button>
                </li>
              );
            })}
          </ul>
        )}
        <div>
          <button
            type="button"
            className="primary small"
            disabled={busy}
            onClick={() => {
              onNew();
              onClose();
            }}
          >
            Start a new chat
          </button>
        </div>
      </div>
    </dialog>
  );
}
