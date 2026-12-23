import { rupees } from "../format";
import { canCancel, isTerminal, ORDER_STEPS } from "../normalize";
import type { OrderView } from "../types";

interface Props {
  orders: OrderView[];
  cancelling: string | null;
  onCancel: (id: string) => void;
}

export function Orders({ orders, cancelling, onCancel }: Props) {
  return (
    <section className="panel panel-orders" aria-label="Order status">
      <h2>Order status</h2>
      {orders.length === 0 ? (
        <p className="empty">Placed orders show up here and update on their own.</p>
      ) : (
        <ul className="orders">
          {[...orders].sort((a, b) => Number(isTerminal(a.status)) - Number(isTerminal(b.status))).map((o) => {
            const idx = ORDER_STEPS.findIndex((s) => s.id === o.status);
            const cancelled = o.status === "CANCELLED";
            const label = cancelled ? "Cancelled" : ORDER_STEPS[idx]?.label ?? o.status;
            return (
              <li key={o.id} className={`order${cancelled ? " cancelled" : ""}`}>
                <div className="order-head">
                  <strong>{o.restaurant ?? "Your order"}</strong>
                  <span className="order-amt">{rupees(o.total)}</span>
                </div>
                <div className="order-state">
                  {o.status === "DELIVERED" || cancelled ? (
                    <span className={`stamp${cancelled ? " no" : ""}`}>{label}</span>
                  ) : (
                    <span className="order-label">{label}</span>
                  )}
                  {o.etaMinutes != null && !cancelled && o.status !== "DELIVERED" && (
                    <span className="order-eta">about {o.etaMinutes} min</span>
                  )}
                </div>
                <div className="steps" role="img" aria-label={`Status: ${label}`}>
                  {ORDER_STEPS.map((s, i) => (
                    <span key={s.id} className={!cancelled && i <= idx ? "done" : ""} />
                  ))}
                </div>
                <div className="order-foot">
                  <span className="order-id">Order {o.id.slice(0, 8)}</span>
                  {canCancel(o.status) && (
                    <button type="button" className="textbtn" disabled={cancelling === o.id} onClick={() => onCancel(o.id)}>
                      {cancelling === o.id ? "Cancelling…" : "Cancel order"}
                    </button>
                  )}
                </div>
              </li>
            );
          })}
        </ul>
      )}
    </section>
  );
}
