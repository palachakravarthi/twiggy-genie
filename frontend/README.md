# Twiggy Genie: web agent

React + TypeScript (Vite) frontend for the Twiggy Genie backend. It talks only to the FastAPI backend; it never sees a Supabase key.

- **Streaming chat** over `POST /api/chat` (SSE, read with `fetch`).
- **Tool-call trace**: every tool Genie calls, with input, result, timing and a "Blocked" state when a server-side rule stops an action.
- **Live cart** drawn as a receipt, refreshed from `GET /api/cart` on every cart or order event.
- **Order tracker** that polls `GET /api/orders` while an order is in flight, with cancel.
- A **Place order** button that sends "yes"; the confirmation itself is still enforced by the backend.
- **Accounts**: Quick start (a throwaway test profile), Create account and Sign in (`/api/auth/signup`, `/api/auth/login`). The same account always gets the same profile, cart and orders back, and its chat history is restored in this browser.
- **Connect assistant**: shows the MCP server URL and your bearer token, plus a ready-to-paste config, so any assistant that supports remote MCP servers can order through Genie.

## Run it

```bash
cd frontend
cp .env.example .env        # set VITE_API_URL to your backend
npm install
npm run dev                 # http://localhost:5173
npm test                    # SSE parser checks
npm run build               # typecheck + production build into dist/
```

The backend's `CORS_ORIGINS` must include the frontend's origin (`http://localhost:5173` in development, your deployed URL in production).

## Deploy (Render Static Site, free)

- Build command: `npm install && npm run build`
- Publish directory: `dist`
- Environment variable: `VITE_API_URL=https://<your-backend>.onrender.com`

`VITE_API_URL` is baked in at build time, so rebuild after changing it.

## Where the backend contract is read

If a field name differs from what the backend sends, fix it in one place:

| What | File |
|---|---|
| Chat request body (`message`, `conversation_id`) | `src/api.ts`, `buildChatBody` |
| SSE events (`text`, `tool_call`, `tool_result`, `cart`, `order`, `done`, `error`) | `src/useGenie.ts`, `handle` |
| Cart and order JSON shapes | `src/normalize.ts` |
| Profile from `/api/auth/me` (`user_id`, `default_budget`, `delivery_address`) | `src/api.ts`, `getMe` |

Tokens are Supabase access tokens and expire (about an hour by default). The app then returns to the sign-in screen; signing in again to the same account restores the cart, orders and chat.

Both SSE styles are accepted: named events (`event: text`) and a `type` field inside the JSON.

## Chats

Each account keeps up to 30 chats in this browser. **New chat** saves the current one; **Chats** lists them all so you can reopen or delete any. An empty new chat also shows a “Back to …” link to the previous one. Reopening restores the messages and trace; Genie's own memory of that chat lasts while the backend process stays up.
