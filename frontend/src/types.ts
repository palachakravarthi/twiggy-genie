export type Diet = "veg" | "jain" | "eggetarian" | "nonveg";

export interface Profile {
  diet: Diet;
  allergens: string[];
  city: string;
  budget?: number | null;
  address?: string | null;
}

export interface Session {
  token: string;
  profile: Profile;
  /** Used to keep each account's chat history separate in this browser. */
  userId: string;
  /** Set for real accounts; quick-start users have no password. */
  email?: string;
}

export interface Msg {
  id: string;
  role: "user" | "assistant";
  text: string;
  turn: number;
  streaming?: boolean;
}

export type ToolStatus = "running" | "ok" | "error" | "blocked";

export interface ToolCall {
  id: string;
  turn: number;
  name: string;
  args: unknown;
  status: ToolStatus;
  result?: unknown;
  startedAt: number;
  ms?: number;
}

export interface Usage {
  input: number;
  output: number;
}

export interface CartLine {
  id: string;
  name: string;
  qty: number;
  total?: number;
}

export interface CartView {
  empty: boolean;
  restaurant?: string;
  lines: CartLine[];
  total?: number;
  budget?: number;
  over: boolean;
  needsApproval: boolean;
}

export interface OrderView {
  id: string;
  status: string;
  restaurant?: string;
  total?: number;
  etaMinutes?: number;
}
