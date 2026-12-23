import { useEffect, useRef, useState } from "react";

interface Props {
  open: boolean;
  onClose: () => void;
  mcpUrl: string;
  token: string;
}

async function copy(text: string): Promise<boolean> {
  try {
    await navigator.clipboard.writeText(text);
    return true;
  } catch {
    // clipboard API unavailable (plain http, older browser): fall back to a hidden textarea
    const ta = document.createElement("textarea");
    ta.value = text;
    ta.style.position = "fixed";
    ta.style.opacity = "0";
    document.body.appendChild(ta);
    ta.select();
    let ok = false;
    try {
      ok = document.execCommand("copy");
    } catch {
      ok = false;
    }
    document.body.removeChild(ta);
    return ok;
  }
}

function CopyButton({ text, label }: { text: string; label: string }) {
  const [done, setDone] = useState(false);
  return (
    <button
      type="button"
      className="ghost small"
      onClick={async () => {
        if (await copy(text)) {
          setDone(true);
          window.setTimeout(() => setDone(false), 1500);
        }
      }}
    >
      {done ? "Copied" : label}
    </button>
  );
}

export function Connect({ open, onClose, mcpUrl, token }: Props) {
  const ref = useRef<HTMLDialogElement>(null);
  const [show, setShow] = useState(false);

  useEffect(() => {
    const d = ref.current;
    if (!d) return;
    if (open && !d.open) d.showModal();
    if (!open && d.open) d.close();
    if (!open) setShow(false);
  }, [open]);

  const snippet = (secret: string) =>
    JSON.stringify(
      {
        mcpServers: {
          "twiggy-genie": {
            command: "npx",
            args: ["-y", "mcp-remote", mcpUrl, "--header", "Authorization:${AUTH_HEADER}"],
            env: { AUTH_HEADER: `Bearer ${secret}` },
          },
        },
      },
      null,
      2,
    );

  return (
    <dialog ref={ref} className="dlg" onClose={onClose} onClick={(e) => e.target === ref.current && onClose()}>
      <div className="dlg-body">
        <div className="dlg-head">
          <h2>Use Genie from another assistant</h2>
          <button type="button" className="textbtn" onClick={onClose}>
            Close
          </button>
        </div>
        <p className="dlg-intro">
          Genie is a remote MCP server. Any assistant that supports remote MCP servers can search, build a cart and order
          through it, with the same safety rules and your profile.
        </p>

        <div className="kv">
          <p className="k">Server URL</p>
          <div className="kv-row">
            <code>{mcpUrl}</code>
            <CopyButton text={mcpUrl} label="Copy" />
          </div>
        </div>

        <div className="kv">
          <p className="k">Bearer token</p>
          <div className="kv-row">
            <code>{show ? token : "•".repeat(24)}</code>
            <button type="button" className="ghost small" onClick={() => setShow((s) => !s)}>
              {show ? "Hide" : "Show"}
            </button>
            <CopyButton text={token} label="Copy" />
          </div>
          <p className="fine">
            Send it as <code>Authorization: Bearer &lt;token&gt;</code>. It acts as you, so keep it private. It expires after a while;
            sign in again to get a fresh one.
          </p>
        </div>

        <div className="kv">
          <p className="k">Claude Desktop config</p>
          <pre className="snippet">{snippet(show ? token : "<your token>")}</pre>
          <CopyButton text={snippet(token)} label="Copy config with token" />
          <p className="fine">Paste into your assistant's MCP settings. This uses the <code>mcp-remote</code> bridge, which needs Node.js.</p>
        </div>
      </div>
    </dialog>
  );
}
