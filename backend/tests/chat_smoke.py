import json
import sys
import httpx
import os

BASE = "http://localhost:8000"
profile = json.loads(os.environ.get("PROFILE", '{"diet":"veg","allergens":["peanut"],"city":"Bengaluru","budget":600}'))
tok = httpx.post(f"{BASE}/api/eval/token", timeout=60, json=profile).json()["token"]

cid = None


def say(msg):
    global cid
    print("\nYOU:", msg)
    text = ""
    with httpx.stream("POST", f"{BASE}/api/chat", timeout=180, headers={"Authorization": f"Bearer {tok}"},
                      json={"message": msg, "conversation_id": cid}) as r:
        for line in r.iter_lines():
            if not line.startswith("data: "):
                continue
            ev = json.loads(line[6:])
            t = ev["type"]
            if t == "start":
                cid = ev["conversation_id"]
            elif t == "text":
                text += ev["delta"]
            elif t == "tool_call":
                print("  -> tool", ev["name"], json.dumps(ev["args"]))
            elif t == "tool_result":
                print("  <-", ev["name"], "ok" if ev["ok"] else "ERROR " + str(ev["result"])[:140])
            elif t == "error":
                print("  !!", ev["message"])
            elif t == "done":
                print("  usage", ev["usage"])
    print("GENIE:", text)


turns = sys.argv[1:] or [
    "Find me a good south indian restaurant",
    "Show its menu, nothing too spicy and under 300 each",
    "Add two of the cheapest ones",
    "Make it just one",
    "Show my cart",
    "Place the order",
    "yes",
]
for m in turns:
    say(m)