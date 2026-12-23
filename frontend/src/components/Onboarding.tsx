import { useState } from "react";
import type { AccountDetails } from "../api";
import { ALLERGENS, CITIES, DIETS } from "../format";
import type { Diet, Profile } from "../types";
import { Logo } from "./Logo";

type Mode = "quick" | "signup" | "login";

interface Props {
  busy: boolean;
  error: string | null;
  notice: string | null;
  onQuick: (p: Profile) => void;
  onSignup: (p: Profile, a: AccountDetails) => void;
  onLogin: (email: string, password: string) => void;
  onToken: (token: string) => void;
  onModeChange: () => void;
}

const MODES: { id: Mode; label: string }[] = [
  { id: "quick", label: "Quick start" },
  { id: "signup", label: "Create account" },
  { id: "login", label: "Sign in" },
];

export function Onboarding({ busy, error, notice, onQuick, onSignup, onLogin, onToken, onModeChange }: Props) {
  const [mode, setMode] = useState<Mode>("quick");
  const [diet, setDiet] = useState<Diet>("veg");
  const [allergens, setAllergens] = useState<string[]>([]);
  const [city, setCity] = useState("");
  const [budget, setBudget] = useState("500");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [fullName, setFullName] = useState("");
  const [address, setAddress] = useState("");
  const [token, setToken] = useState("");
  const [localError, setLocalError] = useState<string | null>(null);

  const toggle = (id: string) => setAllergens((a) => (a.includes(id) ? a.filter((x) => x !== id) : [...a, id]));

  const profile = (): Profile => {
    const b = Number(budget);
    return { diet, allergens, city, budget: budget.trim() && Number.isFinite(b) && b > 0 ? b : null };
  };

  const submit = (e: React.FormEvent) => {
    e.preventDefault();
    setLocalError(null);
    if (mode !== "login" && !city) return setLocalError("Choose your city so Genie searches the right restaurants.");
    if (mode === "quick") return onQuick(profile());
    if (!/^\S+@\S+\.\S+$/.test(email.trim())) return setLocalError("Enter a valid email address.");
    if (mode === "login") {
      if (!password) return setLocalError("Enter your password.");
      return onLogin(email.trim(), password);
    }
    if (password.length < 8) return setLocalError("Use a password with at least 8 characters.");
    onSignup(profile(), { email: email.trim(), password, fullName, address });
  };

  const showProfile = mode !== "login";
  const submitLabel = { quick: "Start ordering", signup: "Create account", login: "Sign in" }[mode];
  const busyLabel = { quick: "Setting up your profile…", signup: "Creating your account…", login: "Signing in…" }[mode];

  return (
    <main className="welcome">
      <section className="welcome-copy">
        <Logo size={44} />
        <h1>Genie asks before it orders.</h1>
        <p>
          Say what you want to eat. Genie searches menus that are safe for your diet and allergies, fills your cart,
          shows you the order, and waits for your yes.
        </p>
        <p className="welcome-fine">You'll see every search, menu lookup and cart change Genie makes, as it happens.</p>
      </section>

      <form className="welcome-form" onSubmit={submit}>
        <div className="modes" role="tablist" aria-label="How to start">
          {MODES.map((m) => (
            <button
              key={m.id}
              type="button"
              role="tab"
              aria-selected={mode === m.id}
              className={mode === m.id ? "on" : ""}
              onClick={() => {
                setMode(m.id);
                setLocalError(null);
                onModeChange();
              }}
            >
              {m.label}
            </button>
          ))}
        </div>
        {mode === "quick" && (
          <p className="fine">
            A throwaway profile with no password, so you can't sign back in to it later. Use Create account to keep your cart,
            orders and chat.
          </p>
        )}

        {mode !== "quick" && (
          <>
            <label className="field">
              <span>Email</span>
              <input type="email" autoComplete="email" value={email} onChange={(e) => setEmail(e.target.value)} />
            </label>
            <label className="field">
              <span>Password</span>
              <input
                type="password"
                autoComplete={mode === "signup" ? "new-password" : "current-password"}
                value={password}
                onChange={(e) => setPassword(e.target.value)}
              />
            </label>
          </>
        )}

        {mode === "signup" && (
          <div className="pair">
            <label className="field">
              <span>Name (optional)</span>
              <input autoComplete="name" value={fullName} onChange={(e) => setFullName(e.target.value)} />
            </label>
            <label className="field">
              <span>Delivery address (optional)</span>
              <input value={address} placeholder={city ? `Home address, ${city}` : "Home address"} onChange={(e) => setAddress(e.target.value)} />
            </label>
          </div>
        )}

        {showProfile && (
          <>
            <fieldset>
              <legend>Diet</legend>
              <div className="seg" role="radiogroup" aria-label="Diet">
                {DIETS.map((d) => (
                  <label key={d.id} className={diet === d.id ? "on" : ""}>
                    <input type="radio" name="diet" checked={diet === d.id} onChange={() => setDiet(d.id)} />
                    {d.label}
                  </label>
                ))}
              </div>
            </fieldset>

            <fieldset>
              <legend>Allergies</legend>
              <div className="toggles">
                {ALLERGENS.map((a) => (
                  <label key={a.id} className={allergens.includes(a.id) ? "on" : ""}>
                    <input type="checkbox" checked={allergens.includes(a.id)} onChange={() => toggle(a.id)} />
                    {a.label}
                  </label>
                ))}
              </div>
            </fieldset>

            <div className="pair">
              <label className="field">
                <span>City</span>
                <select value={city} onChange={(e) => setCity(e.target.value)}>
                  <option value="" disabled>
                    Choose your city
                  </option>
                  {CITIES.map((c) => (
                    <option key={c}>{c}</option>
                  ))}
                </select>
              </label>
              <label className="field">
                <span>Budget per order (₹)</span>
                <input inputMode="numeric" value={budget} onChange={(e) => setBudget(e.target.value.replace(/[^\d]/g, ""))} />
              </label>
            </div>
          </>
        )}

        {notice && <p className="note">{notice}</p>}
        {(localError || error) && (
          <p className="alert" role="alert">
            {localError ?? error}
          </p>
        )}

        <button className="primary" type="submit" disabled={busy}>
          {busy ? busyLabel : submitLabel}
        </button>
        {busy && <p className="fine">The first request can take up to a minute while the server wakes up.</p>}

        <details className="token">
          <summary>I already have a token</summary>
          <div className="token-row">
            <input
              aria-label="Bearer token"
              placeholder="Paste a bearer token"
              value={token}
              onChange={(e) => setToken(e.target.value.trim())}
            />
            <button type="button" className="ghost" disabled={!token || busy} onClick={() => onToken(token)}>
              Use token
            </button>
          </div>
        </details>
      </form>
    </main>
  );
}
