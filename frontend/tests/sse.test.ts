import assert from "node:assert/strict";
import { SseBuffer, parseBlock } from "../src/sse";

// 1. Type inside the JSON, no "event:" line.
assert.deepEqual(parseBlock('data: {"type":"tool_call","name":"search_restaurants","args":{"city":"Pune"}}'), {
  type: "tool_call",
  data: { type: "tool_call", name: "search_restaurants", args: { city: "Pune" } },
});

// 2. Named event + JSON data.
assert.deepEqual(parseBlock('event: text\ndata: {"text":"Hi"}'), { type: "text", data: { text: "Hi" } });

// 3. Named event + plain-text data stays a string.
assert.deepEqual(parseBlock("event: text\ndata: Hello there"), { type: "text", data: "Hello there" });

// 4. Comments / heartbeats are ignored.
assert.equal(parseBlock(": keep-alive"), null);

// 5. Chunks split mid-event and CRLF line endings.
const b = new SseBuffer();
assert.equal(b.push('data: {"type":"te').length, 0);
const first = b.push('xt","text":"A"}\r\n\r\ndata: {"type":"done"}\r\n\r\n');
assert.deepEqual(first.map((e) => e.type), ["text", "done"]);

// 6. A final event without the trailing blank line is delivered by flush().
const c = new SseBuffer();
assert.equal(c.push('data: {"type":"done","usage":{"input_tokens":5}}').length, 0);
assert.deepEqual(c.flush().map((e) => e.type), ["done"]);

// 7. Multi-line data fields are joined.
assert.deepEqual(parseBlock('event: x\ndata: {"a":\ndata: 1}'), { type: "x", data: { a: 1 } });

console.log("sse parser: all 7 checks passed");
