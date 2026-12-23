// Parser for a POST-based Server-Sent Events stream (EventSource cannot POST).
// Accepts both wire styles the backend might use:
//   event: tool_call\ndata: {"name": "..."}        (named events)
//   data: {"type": "tool_call", "name": "..."}      (type inside the JSON)

export interface SseEvent {
  type: string;
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  data: any;
}

export function parseBlock(block: string): SseEvent | null {
  let name: string | undefined;
  const dataLines: string[] = [];
  for (const raw of block.split(/\r?\n/)) {
    if (!raw || raw.startsWith(":")) continue; // blank line or comment/heartbeat
    if (raw.startsWith("event:")) name = raw.slice(6).trim();
    else if (raw.startsWith("data:")) dataLines.push(raw.slice(5).replace(/^ /, ""));
  }
  if (!dataLines.length && !name) return null;

  const payload = dataLines.join("\n");
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  let data: any = payload;
  try {
    data = payload === "" ? {} : JSON.parse(payload);
  } catch {
    // plain-text payload: keep the string
  }
  const type = name ?? (data && typeof data === "object" ? data.type : undefined);
  if (!type) return null;
  return { type: String(type), data };
}

export class SseBuffer {
  private buf = "";

  push(chunk: string): SseEvent[] {
    this.buf += chunk;
    const parts = this.buf.split(/\r?\n\r?\n/);
    this.buf = parts.pop() ?? "";
    const out: SseEvent[] = [];
    for (const part of parts) {
      const ev = parseBlock(part);
      if (ev) out.push(ev);
    }
    return out;
  }

  flush(): SseEvent[] {
    const rest = this.buf.trim();
    this.buf = "";
    if (!rest) return [];
    const ev = parseBlock(rest);
    return ev ? [ev] : [];
  }
}
