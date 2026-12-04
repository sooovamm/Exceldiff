import type { RecordStatus, Summary } from "@/types/comparison";
import { STATUS_META } from "@/lib/status";

interface Props {
  summary: Summary;
  active: RecordStatus | "all";
  onPick: (s: RecordStatus | "all") => void;
}

export function SummaryCards({ summary, active, onPick }: Props) {
  const cards: { key: RecordStatus | "all"; label: string; value: number; dot?: string }[] = [
    { key: "all", label: "All changes", value:
        summary.moved + summary.modified + summary.moved_modified +
        summary.missing + summary.added },
    { key: "unchanged", label: STATUS_META.unchanged.label, value: summary.unchanged, dot: STATUS_META.unchanged.dot },
    { key: "moved", label: STATUS_META.moved.label, value: summary.moved, dot: STATUS_META.moved.dot },
    { key: "modified", label: STATUS_META.modified.label, value: summary.modified, dot: STATUS_META.modified.dot },
    { key: "moved_modified", label: "Moved + Mod.", value: summary.moved_modified, dot: STATUS_META.moved_modified.dot },
    { key: "missing", label: STATUS_META.missing.label, value: summary.missing, dot: STATUS_META.missing.dot },
    { key: "added", label: STATUS_META.added.label, value: summary.added, dot: STATUS_META.added.dot },
  ];

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap gap-4 text-sm text-muted-foreground">
        <span>File 1: <b className="text-foreground">{summary.total_1}</b> rows</span>
        <span>File 2: <b className="text-foreground">{summary.total_2}</b> rows</span>
        {(summary.duplicate_keys_1 + summary.duplicate_keys_2) > 0 && (
          <span className="text-amber-600">
            Duplicate keys: {summary.duplicate_keys_1 + summary.duplicate_keys_2}
          </span>
        )}
      </div>

      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4 lg:grid-cols-7">
        {cards.map((c) => (
          <button
            key={c.key}
            onClick={() => onPick(c.key)}
            className={[
              "rounded-xl border bg-card p-3 text-left shadow-sm transition-all hover:shadow-md",
              active === c.key ? "ring-2 ring-primary" : "",
            ].join(" ")}
          >
            <div className="flex items-center gap-1.5 text-xs text-muted-foreground">
              {c.dot && <span className={`h-2 w-2 rounded-full ${c.dot}`} />}
              {c.label}
            </div>
            <div className="mt-1 text-2xl font-semibold">{c.value}</div>
          </button>
        ))}
      </div>
    </div>
  );
}
