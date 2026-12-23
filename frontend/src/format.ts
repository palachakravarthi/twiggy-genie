import type { Diet } from "./types";

export const DIETS: { id: Diet; label: string }[] = [
  { id: "veg", label: "Vegetarian" },
  { id: "jain", label: "Jain" },
  { id: "eggetarian", label: "Eggetarian" },
  { id: "nonveg", label: "Non-vegetarian" },
];

export const ALLERGENS: { id: string; label: string }[] = [
  { id: "dairy", label: "Dairy" },
  { id: "gluten", label: "Gluten" },
  { id: "soy", label: "Soy" },
  { id: "peanut", label: "Peanut" },
  { id: "tree_nut", label: "Tree nut" },
  { id: "egg", label: "Egg" },
  { id: "shellfish", label: "Shellfish" },
];

export const CITIES = ["Bengaluru", "Mumbai", "Delhi", "Pune", "Chennai", "Hyderabad"];

export const dietLabel = (d: string) => DIETS.find((x) => x.id === d)?.label ?? d;
export const allergenLabel = (a: string) =>
  ALLERGENS.find((x) => x.id === a)?.label ?? a.replace(/_/g, " ");

export function rupees(n?: number | null): string {
  if (n == null || Number.isNaN(n)) return "";
  return "₹" + new Intl.NumberFormat("en-IN", { maximumFractionDigits: 2 }).format(n);
}

export function shortJson(v: unknown, max = 1600): string {
  let s: string;
  try {
    s = typeof v === "string" ? v : JSON.stringify(v, null, 2);
  } catch {
    s = String(v);
  }
  if (s === undefined) return "";
  return s.length > max ? s.slice(0, max) + "\n…" : s;
}

export function argSummary(args: unknown): string {
  if (!args || typeof args !== "object") return "";
  const parts: string[] = [];
  for (const [k, v] of Object.entries(args as Record<string, unknown>)) {
    if (v === null || v === undefined || v === "") continue;
    const val = typeof v === "string" ? v : JSON.stringify(v);
    parts.push(`${k}=${val.length > 22 ? val.slice(0, 22) + "…" : val}`);
  }
  const s = parts.join(" ");
  return s.length > 70 ? s.slice(0, 70) + "…" : s;
}

export const newId = () =>
  typeof crypto !== "undefined" && "randomUUID" in crypto
    ? crypto.randomUUID()
    : Math.random().toString(36).slice(2) + Date.now().toString(36);
