import type { RecordStatus } from "@/types/comparison";

export const STATUS_META: Record<
  RecordStatus,
  { label: string; badge: string; dot: string }
> = {
  unchanged: {
    label: "Unchanged",
    badge: "bg-green-100 text-green-800 border-green-200",
    dot: "bg-green-500",
  },
  moved: {
    label: "Moved",
    badge: "bg-blue-100 text-blue-800 border-blue-200",
    dot: "bg-blue-500",
  },
  modified: {
    label: "Modified",
    badge: "bg-orange-100 text-orange-800 border-orange-200",
    dot: "bg-orange-500",
  },
  moved_modified: {
    label: "Moved + Modified",
    badge: "bg-yellow-100 text-yellow-800 border-yellow-200",
    dot: "bg-yellow-500",
  },
  missing: {
    label: "Missing",
    badge: "bg-red-100 text-red-800 border-red-200",
    dot: "bg-red-500",
  },
  added: {
    label: "Added",
    badge: "bg-purple-100 text-purple-800 border-purple-200",
    dot: "bg-purple-500",
  },
};

export function fmt(v: unknown): string {
  if (v === null || v === undefined || v === "") return "—";
  return String(v);
}
