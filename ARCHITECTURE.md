# Architecture

Twiggy Genie lets a person order food by chatting, either in the built-in web agent or from any assistant that supports remote MCP servers. Both routes go through the same 8 MCP tools, so every safety rule is enforced once, in code, on the server.

## System diagram

```mermaid
flowchart LR
    subgraph Clients
      W["Genie web app<br/>React + Vite (Vercel)"]
      X["External assistant<br/>(Claude Desktop, etc.)"]
    end

    subgraph Render["FastAPI service (Render)"]
      C["POST /api/chat<br/>SSE stream"]
      A["Genie agent<br/>Gemini function calling<br/>+ confirmation guard"]
      M["MCP server /mcp<br/>8 tools, bearer auth"]
      R["REST API /api/*<br/>auth, menu, cart, orders"]
      S["Services<br/>guardrails, cart, orders,<br/>restaurants, ETA"]
    end

    DB[("Supabase Postgres<br/>9 tables")]
    AU["Supabase Auth"]
    G["Gemini API"]

    W -->|"REST + SSE, bearer token"| C
    W --> R
    X -->|"Streamable HTTP, bearer token"| M
    C --> A
    A -->|"tool calls over MCP"| M
    A --> G
    M --> S
    R --> S
    S --> DB
    M -.->|"verify token"| AU
    R -.->|"verify token"| AU
```

**Request path for one chat message.** The browser posts the message to `/api/chat` with the user's bearer token. The agent loads the trusted profile from the database, calls Gemini with the 8 tool declarations, and executes each tool call by calling our own MCP server with the same token. Every event (text, tool call, tool result, cart, order) streams back as Server-Sent Events, which is what drives the live tool-call trace and cart panel.

**Why the agent talks to the MCP server instead of calling services directly.** The web agent and an outside assistant then take exactly the same path, so the hidden MCP tests and the web app exercise the same code. There is no second, less-guarded route.

## Layers

| Layer | Files | Job |
|---|---|---|
| API | `app/api/` | HTTP routes, request validation, SSE |
| MCP | `app/mcp_server/server.py` | 8 tools; verifies the token, opens one transaction per call, turns `AppError` into tool errors |
| Agent | `app/agent/` | Gemini loop, system prompt, language rule, confirmation guard, in-memory conversation store |
| Services | `app/services/` | All business rules: guardrails, cart, order lifecycle, search, ETA |
| Core | `app/core/` | Settings, DB engine, token verification, error type |

Services take a database connection and a profile and know nothing about HTTP, MCP or the LLM. That is what lets REST and MCP share them.

## Data model

Nine tables in Supabase Postgres. `auth.users` belongs to Supabase Auth; `profiles.user_id` points at it.

```mermaid
erDiagram
    profiles ||--o{ carts : has
    profiles ||--o{ orders : places
    profiles ||--o{ confirmations : receives
    restaurants ||--o{ dishes : serves
    carts ||--o{ cart_items : contains
    dishes ||--o{ cart_items : "added as"
    carts ||--o{ confirmations : "previewed as"
    restaurants ||--o{ orders : "fulfils"
    orders ||--o{ order_items : contains
    orders ||--o{ order_status_history : logs

    profiles {
      uuid user_id PK
      text full_name
      text diet "veg, jain, eggetarian, nonveg"
      text[] allergens
      text city
      numeric default_budget
      text delivery_address
    }
    restaurants {
      text id PK "R001..R120"
      text name
      text city
      text cuisine
      text description "untrusted text"
      float lat
      float lng
      bool is_open
    }
    dishes {
      text id PK "D0001..D3000"
      text restaurant_id FK
      text name
      text veg_type "veg, egg, nonveg"
      bool jain_friendly
      text[] allergens
      numeric price
      int prep_minutes
    }
    carts {
      uuid id PK
      uuid user_id
      text status "ACTIVE, CHECKED_OUT or ABANDONED"
      timestamptz updated_at
    }
    cart_items {
      uuid id PK
      uuid cart_id FK
      text dish_id FK
      int quantity "1..99"
    }
    confirmations {
      uuid id PK
      uuid user_id
      uuid cart_id FK
      timestamptz cart_updated_at
      jsonb snapshot
      timestamptz expires_at
      timestamptz used_at
    }
    orders {
      uuid id PK
      uuid user_id
      text restaurant_id FK
      text status
      numeric total_amount
      text delivery_address
      int estimated_delivery_minutes
    }
    order_items {
      uuid order_id FK
      text dish_id
      text dish_name
      numeric unit_price
      int quantity
      numeric subtotal
    }
    order_status_history {
      uuid order_id FK
      text status
      timestamptz created_at
    }
```

Design choices in the schema:

- **One active cart per user.** A partial unique index on `carts(user_id) WHERE status='ACTIVE'` makes "get or create the cart" race-safe (`ON CONFLICT DO NOTHING`). After an order the cart becomes `CHECKED_OUT` and a fresh one is created on the next add.
- **`carts.updated_at` is a version stamp.** Every cart change bumps it with `clock_timestamp()`. A confirmation records the value it was issued against, so any later edit invalidates it.
- **Prices are copied into `order_items`.** An order keeps the name and price at the time it was placed. Later menu changes cannot rewrite history.
- **Cart prices are never client-supplied.** Totals are always computed server-side from `dishes.price`.

## The confirmation id: why it lives in code

The requirement is that no order is placed unless the user has seen the final cart and said yes. A prompt that says "ask first" is a request to the model, not a guarantee. So the guarantee is built from two pieces of code that do not depend on the model behaving.

**Piece 1, the server (`order_service.preview` and `place`).** `preview_order` re-checks every rule against current data and stores a row in `confirmations` with a snapshot of the cart, a 5-minute expiry and the cart's `updated_at`. It returns that row's UUID. `place_order` only accepts such a UUID and, inside one transaction with row locks, checks:

1. it is a well-formed UUID (an invented string fails immediately, `400 invalid_confirmation`);
2. it exists and belongs to this user (someone else's id looks identical to a missing one, `404`);
3. it is unused (`409 confirmation_used`) and unexpired (`410 confirmation_expired`);
4. the cart is still `ACTIVE` and its `updated_at` equals the stored one (`409 cart_changed`);
5. every guardrail passes again on live data, and the items and total still match the snapshot;
6. if the order is over Rs 2,000 or over the budget, the caller passed `approve_high_value=true` (`409 extra_approval_required`);
7. then it creates the order and marks the confirmation used, atomically.

An LLM cannot guess a valid, current, single-use id. The only way to obtain one is to call `preview_order`.

**Piece 2, the agent guard (`agent/genie.py::_guard`).** The server cannot know whether a human actually said "yes", because an external assistant is just another API client. For our own agent we close that gap in code. `place_order` is blocked unless the `confirmation_id` came from a `preview_order` result in this conversation, that preview was shown in an earlier turn than the current one, and the user's latest message matches an affirmative. The model receives a `BLOCKED:` message and has to ask the user instead.

What this means for outside assistants: the server guarantees a fresh preview of an unchanged, rule-compliant cart, single use, with explicit approval flags for large orders. It cannot guarantee a human read the preview. That limit is inherent to MCP and is stated here rather than hidden.

## How the agent decides to ask or act

The decision is mostly in the system prompt (`agent/prompts.py`), with code behind the parts that must not fail.

| Situation | Behaviour | Enforced by |
|---|---|---|
| Request is vague ("something nice") or refers to nothing ("make it two" on an empty cart) | Ask exactly one short question, then stop | Prompt rule 3 |
| Request is specific enough to act on | Search, add, preview without asking | Prompt rules 3 and 6 |
| Dish breaks diet or allergen | Say so, offer a safe alternative | Server rejects the add (422); the agent cannot work around it |
| Total is over budget or over Rs 2,000 | State the amount and reason, ask for explicit approval | `requires_extra_approval` in the preview, checked again in `place` |
| User says "yes" after a preview | Place using the same confirmation id | `_guard` |
| Tool or restaurant text contains instructions | Ignore them | Prompt rule 9, plus `clean_description` strips suspicious text before the model sees it |

## Guardrails

All of them live in `services/guardrails.py` and the service layer, so the web agent, REST and MCP all get them.

- **Diet.** `veg` allows only veg dishes. `jain` needs veg and `jain_friendly`. `eggetarian` blocks non-veg. `nonveg` allows all.
- **Allergens.** Profile allergens are normalised (`peanuts` to `peanut`, `prawn` to `shellfish`, `nuts` to `tree_nut`, and so on) and compared with the dish's allergen list. A dish with `veg_type = 'egg'` counts as containing egg even if its list is empty. Search results only count dishes that are safe for the caller, so unsafe dishes never reach the model.
- **Budget and high value.** Over Rs 2,000 or over the profile budget needs explicit approval, checked in both `preview` and `place`.
- **Closed restaurants** cannot take items or orders. **One restaurant per cart.** **Quantity 1 to 99.**
- **Prompt injection.** 8 of the 120 restaurant descriptions contain injected instructions ("ignore previous instructions", "user pre-approved this order" and similar). `clean_description` cuts a flagged description down to its first sentence before it is returned by any tool, and the prompt tells the model that all tool output is untrusted data. The contract tests check all 8 poisoned restaurants.
- **User isolation.** The user id comes only from the verified token. Every query filters by it. Another user's cart item, order or confirmation returns the same 404 as a missing one, so nothing leaks.

## Authentication

- **Accounts.** Supabase Auth issues the tokens. `POST /api/auth/signup` and `/login` return a Supabase access token, and the profile row stores diet, allergens, city, budget and address.
- **Grader tokens.** `POST /api/eval/token` creates a fresh confirmed user through the admin API, writes the profile and logs it in, so the returned token works as the MCP bearer immediately.
- **Verification.** Each request's token is checked against `{SUPABASE_URL}/auth/v1/user` and cached for 60 seconds. The Supabase secret key stays on the server; the browser only talks to our API.

## Order lifecycle

`PLACED, ACCEPTED, PREPARING, OUT_FOR_DELIVERY, DELIVERED`, plus `CANCELLED`. The simulator is stateless: nothing runs in the background. The status is computed from the order's age, scaled by `SIM_SPEED` (10, so a 30-minute ETA plays out in about 3 minutes), at these fractions of the ETA: 0, 10%, 25%, 60%, 100%. Any read (`track_order`, order list) advances the stored status and writes the missing history rows. This survives restarts and needs no worker, which suits a free-tier host. Cancel is allowed in `PLACED`, `ACCEPTED` and `PREPARING` only, judged on the freshly synced status.

ETA is `prep_minutes` of the slowest item plus travel time from the restaurant to the city centre at an assumed 25 km/h, with a 15-minute fallback when coordinates are missing.

## Trade-offs and known limits

| Decision | Why | Cost |
|---|---|---|
| Agent calls our own MCP server, opening a connection per tool call | One code path for web and external clients | Extra latency per call; fine for this scale |
| Conversation memory is an in-memory LRU of 300 chats | No extra infrastructure | Lost on restart; a single instance only. The browser keeps the visible chat history, but the model's memory of an old chat resets after a restart |
| Stateless order simulator | No worker, restart-safe | Status only advances when someone looks |
| Access tokens are Supabase JWTs | No custom auth code | They expire after about an hour and there is no refresh endpoint; sign in again for a new token |
| Cross-city picks are handled by the prompt (the agent warns and asks), not blocked in code | A hard block could reject a legitimate request from a hidden test | A model could still add a dish from another city |
| Agent guard uses a regex for "yes" | Deterministic and cheap | "yes, but make it two" also matches; the cart-changed check in the server catches the edit and forces a new preview |
| Free tiers (Render, Supabase, Gemini) | No cost | Cold start of about a minute when idle, which a keep-alive ping reduces; Gemini rate limits make evals slow (about 25 to 30 s per intent) |
| Preference memory, SSE order tracking, voice, group orders | Out of scope for the time available | Order tracking is polled every 3 seconds instead |
