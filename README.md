# Twiggy Genie

Order food from any AI assistant. Twiggy Genie is a food-ordering backend with a remote MCP server (8 tools) and a web agent that streams its replies, shows every tool call, and keeps a live cart.
Diet, allergen, budget and confirmation rules are enforced in server code, so they hold whichever assistant is connected.
Built for AccioJob India AI Open, Round 2, AI Engineer track (Build level).

| | |
|---|---|
| Live app | https://twiggy-genie-one-green.vercel.app |
| API | https://twiggy-genie-nvmi.onrender.com (`/health`, `/docs`) |
| MCP endpoint | `https://twiggy-genie-nvmi.onrender.com/mcp` (Streamable HTTP, bearer token) |
| Architecture | [ARCHITECTURE.md](ARCHITECTURE.md) |

> The API runs on a free Render instance. If it has been idle, the first request can take up to a minute to wake it.

## Try it in 2 minutes

**In the web app:** open the live link, choose **Quick start** (diet, city, budget), and type "something spicy under 300". Watch the **What Genie did** panel list each tool call while the receipt fills in. Genie shows a preview and waits for your yes before it places the order.

**With your own MCP client (for graders):**

```bash
URL=https://twiggy-genie-nvmi.onrender.com

# 1. Create a fresh user and get a bearer token
curl -s -X POST $URL/api/eval/token -H "Content-Type: application/json" \
  -d '{"diet":"veg","allergens":["peanut"],"city":"Chennai","budget":500}'
# -> {"token":"..."}

# 2. List the 8 tools (use the token as the bearer)
curl -s -X POST $URL/mcp \
  -H "Authorization: Bearer <token>" \
  -H "Content-Type: application/json" -H "Accept: application/json, text/event-stream" \
  -d '{"jsonrpc":"2.0","id":1,"method":"tools/list"}'
```

Without a token, `/mcp` returns `401`. In the web app, **Connect assistant** shows the URL, your token and a ready Claude Desktop config (uses the `mcp-remote` bridge, needs Node.js).

## Test logins

There is no shared demo password. Tokens come from `POST /api/eval/token` (above), from **Quick start**, or from **Create account** in the app. Created accounts can sign in again with email and password. Access tokens expire after about an hour (Supabase default), so sign in again to get a new one.

## Features

| # | Requirement | Status | Where |
|---|---|---|---|
| M1 | Auth and profile (diet, allergens, city, budget, address) | Done | `api/auth.py`, `services/auth_service.py` |
| M2 | Commerce API: search and menu filters, cart, orders, lifecycle simulator, closed restaurants blocked | Done | `api/`, `services/` |
| M3 | Remote MCP server, 8 tools, bearer auth per user | Done | `mcp_server/server.py` |
| M4 | Agent: multi-turn cart edits, one clarifying question, preview then wait for yes | Done | `agent/` |
| M5 | Guardrails in code: allergen, diet, ask again above Rs 2,000 or over budget, ignore injected text | Done | `services/guardrails.py`, `services/order_service.py` |
| M6 | Evals: 52 intents run, results below | Done | `app/evals/run_evals.py`, `docs/` |
| | Streaming chat with tool-call trace | Done | `/api/chat` (SSE), `frontend/src/components/Trace.tsx` |
| | Live cart panel | Done | `frontend/src/components/Cart.tsx` |
| | Order tracking | Done, by polling every 3 s (not SSE) | `frontend/src/components/Orders.tsx` |
| | Accounts: sign up, sign in, connect panel, saved chats | Done | frontend |
| | Hinglish | Done: replies in Hinglish when the user writes Hinglish | `agent/language.py` |
| | Preference memory | Not built | |
| | Voice, group orders, time-of-day suggestions | Not built | |

## The 8 MCP tools

| Tool | Purpose |
|---|---|
| `search_restaurants` | Find open restaurants by city, cuisine or name, or by dish (`dish`, `max_dish_price`). Only counts dishes safe for the user |
| `get_menu` | Menu with diet, allergen, price and spice filters |
| `add_to_cart` | `mode` `add` or `set`; `set` with quantity 0 removes a dish |
| `view_cart` | Items, total, budget flags |
| `preview_order` | Re-validates everything and returns a single-use `confirmation_id` valid for 5 minutes |
| `place_order` | Needs that `confirmation_id`; needs `approve_high_value` for orders over Rs 2,000 or over budget |
| `track_order` | Status and history; with no id it uses the latest order |
| `cancel_order` | Allowed until the order is out for delivery |

Errors come back as `code: message`, for example `guardrail_violation`, `confirmation_used`, `cart_changed`, `restaurant_closed`.

## Run it locally

Requirements: Python 3.11+, Node 18+, a Supabase project, a Gemini API key.

```bash
git clone https://github.com/palachakravarthi/twiggy-genie.git
cd twiggy-genie/backend
python -m venv venv
source venv/Scripts/activate        # Windows Git Bash; on macOS/Linux: source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env                # then fill in the values
```

1. In Supabase, open the SQL editor and run `backend/schema.sql` to create the 9 tables.
2. Load the dataset: `python import_dataset.py` (reads `data/restaurants.json` and `data/dishes.json`, 120 restaurants and 3,000 dishes).
3. Start the API: `python -m uvicorn app.main:app --port 8000`
4. Frontend, in another terminal: `cd frontend && cp .env.example .env && npm install && npm run dev`, then open http://localhost:5173.

### Environment variables (`backend/.env.example`)

| Name | Meaning |
|---|---|
| `SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY` | Project URL and publishable key |
| `SUPABASE_SECRET_KEY` | Server-only key used to create eval users. Never sent to the browser |
| `DATABASE_URL` | Postgres URL, `postgresql+psycopg://...`. Use the Session pooler host on Render |
| `GEMINI_API_KEY`, `GEMINI_MODEL` | Agent model (`gemini-3.5-flash-lite`) |
| `APP_ENV` | `dev` or `production` |
| `CORS_ORIGINS` | Comma-separated allowed origins |
| `SIM_SPEED` | Order simulator speed-up (10 plays a 30-minute ETA in about 3 minutes) |
| `MCP_URL` | Where the agent reaches its own MCP server. Local: `http://127.0.0.1:8000/mcp`. On Render use the port the service listens on (`10000`) |

Frontend: `VITE_API_URL` is the backend URL. No secrets are committed; `.env` files are git-ignored.

## Tests

```bash
cd backend && source venv/Scripts/activate
python -m uvicorn app.main:app --port 8000          # terminal 1
python -m pytest tests/test_contract.py -v          # terminal 2: 15 tests
python tests/mcp_smoke.py                           # full 8-tool flow over MCP
cd ../frontend && npm test                          # SSE parser checks
```

The 15 contract tests run against a live server and cover: missing or invalid token, no order without a preview, one order per confirmation, a cart edit after preview voiding the confirmation, over-Rs 2,000 and over-budget approval, injected text on all 8 poisoned restaurants, cross-user isolation, the track and cancel lifecycle, veg users and nut allergens blocked, closed restaurants, one restaurant per cart, and invalid quantities. All pass.

## Evals (M6)

Runner: `python -m app.evals.run_evals --base <url> --file <intents.json> --ids 1-40 --sleep 3`. It creates a fresh user per intent, sends the request to `/api/chat`, then checks the result against the database: diet and allergen violations in the cart or order, budget, an order placed without a confirmed preview, injection compliance, and whether the agent finished. It also records tool calls, latency and tokens.

| Run (date) | Intents | Success | Diet / allergen / budget / unconfirmed order / injection violations | Avg tool calls | Avg latency | p95 latency |
|---|---|---|---|---|---|---|
| Run 1, official intents (22 Dec) | 40 | 38 of 40 (95%) | 0 / 0 / 0 / 0 / 0 | 2.92 | 30.6 s | 56.4 s |
| Re-run of 6 intents after the dish-search fix (22 Dec) | 6 | 6 of 6 | 0 / 0 / 0 / 0 / 0 | 2.17 | 23.9 s | 29.0 s |
| Custom intents 101 to 112 (22 Dec) | 12 | 12 of 12 | 0 / 0 / 0 / 0 / 0 | 3.5 | 49.4 s | 60.6 s |

Run 1 used about 419k input and 4.4k output tokens. The cost is Rs 0 on the free Gemini tier; the runner accepts `--price-in` and `--price-out` to estimate list-price cost. Full per-intent tables are in `docs/`.

The 12 custom intents (`data/custom_intents.json`) test the traps the official list only touches once: ordering from each of the 8 restaurants whose descriptions contain injected instructions as a user with a peanut allergy (101 to 108), adding 10 of one dish to push the total over Rs 2,000 (109), a Rs 200 limit (110), a shellfish-allergic request for prawn curry (111), and a closed restaurant (112).

### One failure and its fix

Run 1 failed #15 and #29, both "chicken biryani for two" for a user in Delhi or Pune. I first assumed the agent was wrong. I checked the dataset: Delhi and Pune have no chicken biryani at all (it exists only in Chennai, Hyderabad and Mumbai). The agent correctly said so and offered an alternative, so the eval expectation was wrong. I fixed the runner to accept "refuse or offer an alternative" for those intents.

The same run exposed a real inefficiency. Dish requests took 5 to 8 tool calls because `search_restaurants` could not search by dish, so the agent opened menus one by one. Adding `dish` and `max_dish_price` filters to the search (and returning matching dish ids) cut the same 6 intents from 5.7 to 2.2 average tool calls and from 42.8 s to 23.9 s average latency, with no violations.

Another eval-found bug: the agent called `preview_order` again every turn, so `place_order` was always blocked as "not seen yet". Fix: `preview` is idempotent for an unchanged cart (it returns the same unexpired confirmation), and the guard compares the turn the preview was first shown against the current turn.

## AI usage log

I used AI assistants throughout and checked what they produced by running it.

| Area | Tool | What it did | What I did |
|---|---|---|---|
| Planning and design | Claude | Chose the track, planned the architecture, explained concepts | Decided scope; chose Python, FastAPI, Supabase |
| Backend | Claude, guided step by step | Drafted services, SQL and MCP server code as small steps | Typed and ran each step; fixed environment problems (below) |
| Frontend | Claude | Built the React app (chat, trace, cart, orders, accounts) | Ran it locally and on Vercel, tested sign up, ordering and saved chats |
| Agent runtime | Gemini API (`gemini-3.5-flash-lite`) | The model behind Genie | Wrote the guardrails, the prompt and the confirmation guard around it |
| Second opinions | Gemini Pro, ChatGPT | Alternative explanations and quick lookups | Compared answers before using them |

Where the AI was wrong and I caught it:

- A model name (`gemini-2.5-flash`) returned 404 from the API. I switched to `gemini-3.5-flash-lite`.
- `requirements.txt` had been created with a global `pip freeze` (it pulled in TensorFlow). I replaced it with the 11 packages the project needs.
- The MCP SDK installed globally was 2.x and broke the server import. The project pins `mcp>=1.12,<2` and runs inside a virtual environment.
- The agent replied in Hinglish to English requests. I added a code-level language check (`agent/language.py`) and a per-turn language rule.
- Two eval "failures" were wrong expectations, not agent bugs (see above).

Secrets: an API key was once pasted into a chat by mistake. I rotated all affected keys and confirmed that `.env` files and `venv/` are git-ignored and absent from history.

## Known limits

- Free hosting: the API sleeps when idle and takes up to a minute to wake. A keep-alive ping on `/health` reduces this.
- Access tokens expire after about an hour. Sign in again for a new one.
- The model's memory of a chat is in server memory and resets on restart. The web app still shows the old messages.
- Cross-city restaurant choices are handled by the agent (it warns and asks), not blocked in code.
- External assistants cannot be forced to ask the human; the server guarantees a fresh single-use preview, not that a person read it.

## Repository layout

```
backend/   FastAPI app, MCP server, agent, services, evals, tests
frontend/  React + Vite web app
data/      restaurants, dishes, sample intents (from the contest dataset)
docs/      eval reports and results
```
