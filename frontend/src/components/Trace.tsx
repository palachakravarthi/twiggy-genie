import { argSummary, shortJson } from "../format";
import type { Msg, ToolCall, ToolStatus, Usage } from "../types";

interface Props {
  tools: ToolCall[];
  messages: Msg[];
  usage: Usage;
}

const STATUS_TEXT: Record<ToolStatus, string> = {
  running: "Running",
  ok: "Done",
  error: "Failed",
  blocked: "Blocked",
};

export function Trace({ tools, messages, usage }: Props) {
  const turns = Array.from(new Set(tools.map((t) => t.turn))).sort((a, b) => b - a);
  const asked = (turn: number) => messages.find((m) => m.role === "user" && m.turn === turn)?.text ?? "";
  const tokens = usage.input + usage.output;

  return (
    <section className="panel panel-trace" aria-label="What Genie did">
      <h2>What Genie did</h2>
      {tools.length > 0 && (
        <p className="trace-total">
          {tools.length} tool {tools.length === 1 ? "call" : "calls"}
          {tokens > 0 ? `, ${tokens.toLocaleString("en-IN")} tokens` : ""}
        </p>
      )}

      {tools.length === 0 ? (
        <p className="empty">Tool calls appear here as Genie searches, adds items and previews your order.</p>
      ) : (
        turns.map((turn) => (
          <div key={turn} className="turn">
            <p className="turn-q">You asked: “{asked(turn).length > 60 ? asked(turn).slice(0, 60) + "…" : asked(turn)}”</p>
            <ol className="trace">
              {tools
                .filter((t) => t.turn === turn)
                .map((t) => (
                  <li key={t.id} className={`call ${t.status}`}>
                    <details>
                      <summary>
                        <span className="dot" aria-hidden="true" />
                        <span className="sr">{STATUS_TEXT[t.status]}: </span>
                        <span className="tname">{t.name}</span>
                        <span className="targs">{argSummary(t.args)}</span>
                        {t.ms != null && <span className="tms">{t.ms >= 1000 ? (t.ms / 1000).toFixed(1) + "s" : t.ms + "ms"}</span>}
                      </summary>
                      <div className="tbody">
                        <p className="tk">Input</p>
                        <pre>{shortJson(t.args)}</pre>
                        <p className="tk">Result</p>
                        <pre>{t.result === undefined ? "Waiting…" : shortJson(t.result)}</pre>
                      </div>
                    </details>
                    {t.status === "blocked" && (
                      <p className="tnote">Stopped by a rule in the server code, not by the model.</p>
                    )}
                  </li>
                ))}
            </ol>
          </div>
        ))
      )}
    </section>
  );
}
