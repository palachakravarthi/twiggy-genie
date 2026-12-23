import { rupees } from "../format";
import type { CartView } from "../types";

interface Props {
  cart: CartView;
  clearing: boolean;
  onClear: () => void;
}

export function Cart({ cart, clearing, onClear }: Props) {
  const pct = cart.budget && cart.total != null ? Math.min(100, Math.round((cart.total / cart.budget) * 100)) : 0;

  return (
    <section className="panel panel-cart" aria-label="Your order">
      <h2>Your order</h2>
      <div className="receipt" aria-live="polite">
        {cart.empty ? (
          <p className="receipt-empty">Nothing here yet. Ask Genie for a dish and it lands on this receipt.</p>
        ) : (
          <>
            {cart.restaurant && <p className="receipt-from">{cart.restaurant}</p>}
            <ul className="lines">
              {cart.lines.map((l) => (
                <li key={l.id} className="line">
                  <span className="qty">{l.qty}×</span>
                  <span className="dish">{l.name}</span>
                  <span className="leader" aria-hidden="true" />
                  <span className="amt">{rupees(l.total)}</span>
                </li>
              ))}
            </ul>
            <div className="sum">
              <span>Total</span>
              <span className="sum-amt">{rupees(cart.total)}</span>
            </div>

            {cart.budget != null && (
              <div className={`budget${cart.over ? " over" : ""}`}>
                <div className="meter" role="img" aria-label={`${pct}% of your ${rupees(cart.budget)} budget`}>
                  <span style={{ width: `${pct}%` }} />
                </div>
                <p>
                  {cart.over
                    ? `Over your ${rupees(cart.budget)} budget. Genie will ask before ordering.`
                    : `Within your ${rupees(cart.budget)} budget.`}
                </p>
              </div>
            )}
            {cart.needsApproval && <p className="budget-note">Over ₹2,000, so Genie needs your explicit approval.</p>}

            <button type="button" className="textbtn" onClick={onClear} disabled={clearing}>
              {clearing ? "Clearing…" : "Clear cart"}
            </button>
          </>
        )}
      </div>
    </section>
  );
}
