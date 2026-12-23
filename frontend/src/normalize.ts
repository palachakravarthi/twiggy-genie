// The backend's JSON is read defensively here, in one place, so a renamed field
// shows up as a blank in the UI instead of a crash.
import type { CartView, OrderView } from "./types";

/* eslint-disable @typescript-eslint/no-explicit-any */

const num = (v: any): number | undefined => {
  if (v === null || v === undefined || v === "") return undefined;
  const n = Number(v);
  return Number.isFinite(n) ? n : undefined;
};

export const emptyCart = (): CartView => ({ empty: true, lines: [], over: false, needsApproval: false });

export function normalizeCart(raw: any): CartView {
  const cart = raw?.cart ?? raw;
  const items: any[] = cart?.items ?? cart?.lines ?? [];
  if (!cart || !Array.isArray(items) || items.length === 0) return emptyCart();

  const lines = items.map((it, i) => {
    const qty = num(it.quantity ?? it.qty) ?? 1;
    const unit = num(it.unit_price ?? it.price ?? it.dish?.price);
    return {
      id: String(it.id ?? it.item_id ?? it.dish_id ?? i),
      name: String(it.name ?? it.dish_name ?? it.dish?.name ?? it.dish_id ?? "Item"),
      qty,
      total: num(it.line_total ?? it.total ?? it.subtotal) ?? (unit !== undefined ? unit * qty : undefined),
    };
  });
  const sum = lines.reduce((s, l) => s + (l.total ?? 0), 0);
  const total = num(cart.total ?? cart.subtotal ?? cart.total_amount) ?? sum;
  const budget = num(cart.budget);
  const rest = cart.restaurant;
  return {
    empty: false,
    restaurant: cart.restaurant_name ?? (typeof rest === "string" ? rest : rest?.name),
    lines,
    total,
    budget,
    over: Boolean(cart.over_budget ?? (budget !== undefined && total > budget)),
    needsApproval: Boolean(cart.requires_extra_approval ?? total > 2000),
  };
}

export function normalizeOrders(raw: any): OrderView[] {
  const arr: any[] = Array.isArray(raw) ? raw : raw?.orders ?? raw?.items ?? [];
  return arr.map((o) => ({
    id: String(o.id ?? o.order_id),
    status: String(o.status ?? "PLACED").toUpperCase(),
    restaurant: o.restaurant_name ?? o.restaurant?.name,
    total: num(o.total ?? o.total_amount),
    etaMinutes: num(o.eta_minutes ?? o.eta),
  }));
}

export const ORDER_STEPS = [
  { id: "PLACED", label: "Placed" },
  { id: "ACCEPTED", label: "Accepted" },
  { id: "PREPARING", label: "Preparing" },
  { id: "OUT_FOR_DELIVERY", label: "Out for delivery" },
  { id: "DELIVERED", label: "Delivered" },
];

export const isTerminal = (s: string) => s === "DELIVERED" || s === "CANCELLED";
export const canCancel = (s: string) => s === "PLACED" || s === "ACCEPTED" || s === "PREPARING";
