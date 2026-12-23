import { useCallback, useEffect, useRef, useState } from "react";
import {
  ApiError,
  MCP_URL,
  cancelOrder,
  clearCart,
  createSession,
  getCart,
  getMe,
  listOrders,
  login,
  signup,
  type AccountDetails,
} from "./api";
import { Cart } from "./components/Cart";
import { Chats } from "./components/Chats";
import { Chat } from "./components/Chat";
import { Connect } from "./components/Connect";
import { Logo } from "./components/Logo";
import { Onboarding } from "./components/Onboarding";
import { Orders } from "./components/Orders";
import { Trace } from "./components/Trace";
import { allergenLabel, dietLabel, rupees } from "./format";
import { emptyCart, isTerminal, normalizeCart, normalizeOrders } from "./normalize";
import type { CartView, OrderView, Profile, Session } from "./types";
import { useGenie } from "./useGenie";

type Tab = "chat" | "cart" | "trace" | "orders";
const KEY = "twiggy.session";

function loadSession(): Session | null {
  try {
    const raw = localStorage.getItem(KEY);
    const s = raw ? (JSON.parse(raw) as Session) : null;
    return s && s.token && s.userId ? s : null; // sessions saved by an older version are dropped
  } catch {
    return null;
  }
}
function saveSession(s: Session | null) {
  try {
    if (s) localStorage.setItem(KEY, JSON.stringify(s));
    else localStorage.removeItem(KEY);
  } catch {
    /* storage unavailable: the session just won't survive a reload */
  }
}

export default function App() {
  const [session, setSession] = useState<Session | null>(loadSession);
  const [starting, setStarting] = useState(false);
  const [startError, setStartError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);
  const [cart, setCart] = useState<CartView>(emptyCart());
  const [orders, setOrders] = useState<OrderView[]>([]);
  const [clearing, setClearing] = useState(false);
  const [cancelling, setCancelling] = useState<string | null>(null);
  const [tab, setTab] = useState<Tab>("chat");
  const [connectOpen, setConnectOpen] = useState(false);
  const [chatsOpen, setChatsOpen] = useState(false);

  const token = session?.token ?? null;
  const tokenRef = useRef(token);
  tokenRef.current = token;
  const cartTimer = useRef<number>();

  const expire = useCallback(() => {
    saveSession(null);
    setSession(null);
    setConnectOpen(false);
    setChatsOpen(false);
    setNotice("Your session expired. Sign in again to continue where you left off.");
  }, []);

  const refreshCart = useCallback(() => {
    window.clearTimeout(cartTimer.current);
    cartTimer.current = window.setTimeout(async () => {
      const t = tokenRef.current;
      if (!t) return;
      try {
        setCart(normalizeCart(await getCart(t)));
      } catch (e) {
        if (e instanceof ApiError && e.status === 401) expire();
      }
    }, 120);
  }, [expire]);

  const refreshOrders = useCallback(async () => {
    const t = tokenRef.current;
    if (!t) return;
    try {
      setOrders(normalizeOrders(await listOrders(t)));
    } catch (e) {
      if (e instanceof ApiError && e.status === 401) expire();
    }
  }, [expire]);

  const genie = useGenie(session, { onCart: refreshCart, onOrder: refreshOrders, onUnauthorized: expire });

  useEffect(() => {
    if (!token) return;
    refreshCart();
    refreshOrders();
  }, [token, refreshCart, refreshOrders]);

  // Orders move through their stages on the server; poll while any is still in flight.
  const inFlight = orders.some((o) => !isTerminal(o.status));
  useEffect(() => {
    if (!inFlight || !token) return;
    const id = window.setInterval(refreshOrders, 3000);
    return () => window.clearInterval(id);
  }, [inFlight, token, refreshOrders]);

  /** Every way of getting a token ends here: read the profile from the server and open the app. */
  const finish = async (t: string, email?: string) => {
    const me = await getMe(t);
    const s: Session = { token: t, profile: me.profile, userId: me.userId, email };
    saveSession(s);
    setCart(emptyCart());
    setOrders([]);
    setTab("chat");
    setSession(s);
  };

  const run = async (fn: () => Promise<void>) => {
    setStarting(true);
    setStartError(null);
    setNotice(null);
    try {
      await fn();
    } catch (e) {
      setStartError(e instanceof Error ? e.message : "Something went wrong. Try again.");
    } finally {
      setStarting(false);
    }
  };

  const onQuick = (p: Profile) => run(async () => finish(await createSession(p)));
  const onSignup = (p: Profile, a: AccountDetails) => run(async () => finish(await signup(p, a), a.email));
  const onLogin = (email: string, password: string) => run(async () => finish(await login(email, password), email));
  const onToken = (t: string) => run(() => finish(t));

  const signOut = () => {
    if (session && !session.email) {
      const ok = window.confirm(
        "Quick-start users have no password. Open “Connect assistant” and copy your token first if you want to come back to this user. Sign out anyway?",
      );
      if (!ok) return;
    }
    saveSession(null);
    setSession(null);
    setNotice(null);
    setConnectOpen(false);
    setChatsOpen(false);
  };

  const onClear = async () => {
    if (!token) return;
    setClearing(true);
    try {
      await clearCart(token);
    } catch {
      /* the refresh below shows the real state */
    }
    setClearing(false);
    refreshCart();
  };

  const onCancel = async (id: string) => {
    if (!token) return;
    setCancelling(id);
    try {
      await cancelOrder(token, id);
    } catch {
      /* the refresh below shows the real state */
    }
    setCancelling(null);
    refreshOrders();
  };

  if (!session) {
    return (
      <Onboarding
        busy={starting}
        error={startError}
        notice={notice}
        onQuick={onQuick}
        onSignup={onSignup}
        onLogin={onLogin}
        onToken={onToken}
        onModeChange={() => setStartError(null)}
      />
    );
  }

  // Genie has shown a preview this turn and is waiting for a yes.
  const latestTurn = genie.messages.length ? genie.messages[genie.messages.length - 1].turn : 0;
  const thisTurn = genie.tools.filter((t) => t.turn === latestTurn);
  const awaitingConfirm =
    thisTurn.some((t) => t.name === "preview_order" && t.status === "ok") &&
    !thisTurn.some((t) => t.name === "place_order" && t.status === "ok");

  const p = session.profile;
  const cartCount = cart.lines.reduce((n, l) => n + l.qty, 0);

  return (
    <div className="app" data-tab={tab}>
      <header className="top">
        <div className="brand">
          <Logo size={30} />
          <span>Twiggy Genie</span>
        </div>
        <div className="top-right">
          <ul className="chips" aria-label="Your profile">
            <li className="chip">
              <i /> {dietLabel(p.diet)}
            </li>
            {p.allergens.map((a) => (
              <li key={a} className="chip warn">
                <i /> No {allergenLabel(a).toLowerCase()}
              </li>
            ))}
            {p.city && <li className="chip plain">{p.city}</li>}
            {p.budget != null && <li className="chip plain">Budget {rupees(p.budget)}</li>}
            {p.address && <li className="chip plain">Delivers to {p.address}</li>}
          </ul>
          <div className="actions">
            <button type="button" className="ghost small" onClick={() => setConnectOpen(true)}>
              Connect assistant
            </button>
            <button type="button" className="textbtn" onClick={() => setChatsOpen(true)}>
              Chats{genie.chats.length > 1 ? ` (${genie.chats.length})` : ""}
            </button>
            <button type="button" className="textbtn" onClick={genie.newChat} disabled={genie.busy || genie.messages.length === 0}>
              New chat
            </button>
            <button type="button" className="textbtn" onClick={signOut}>
              Sign out
            </button>
          </div>
        </div>
      </header>

      <div className="body">
        <Chat
          messages={genie.messages}
          busy={genie.busy}
          error={genie.error}
          awaitingConfirm={awaitingConfirm}
          onSend={genie.send}
          onStop={genie.stop}
          previous={genie.chats.find((c) => c.id !== genie.activeId) ?? null}
          onOpenChat={genie.openChat}
        />
        <aside className="side">
          <Cart cart={cart} clearing={clearing} onClear={onClear} />
          <Trace tools={genie.tools} messages={genie.messages} usage={genie.usage} />
          <Orders orders={orders} cancelling={cancelling} onCancel={onCancel} />
        </aside>
      </div>

      <nav className="tabs" aria-label="Sections">
        {(
          [
            ["chat", "Chat"],
            ["cart", cartCount ? `Order (${cartCount})` : "Order"],
            ["trace", "Trace"],
            ["orders", "Status"],
          ] as [Tab, string][]
        ).map(([id, label]) => (
          <button key={id} type="button" className={tab === id ? "on" : ""} aria-current={tab === id} onClick={() => setTab(id)}>
            {label}
          </button>
        ))}
      </nav>

      <Chats
        open={chatsOpen}
        onClose={() => setChatsOpen(false)}
        chats={genie.chats}
        activeId={genie.activeId}
        busy={genie.busy}
        onOpen={genie.openChat}
        onDelete={genie.deleteChat}
        onNew={genie.newChat}
      />
      <Connect open={connectOpen} onClose={() => setConnectOpen(false)} mcpUrl={MCP_URL} token={session.token} />
    </div>
  );
}
