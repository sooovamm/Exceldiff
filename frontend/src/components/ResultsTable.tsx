import { Fragment, useMemo, useState } from "react";
import { ChevronDown, ChevronRight, Search, ArrowRight } from "lucide-react";
import type { RecordOut, RecordStatus } from "@/types/comparison";
import { STATUS_META, fmt } from "@/lib/status";
import { cn } from "@/lib/utils";

interface Props {
  records: RecordOut[];
  filter: RecordStatus | "all";
}

const PAGE_SIZE = 25;

export function ResultsTable({ records, filter }: Props) {
  const [query, setQuery] = useState("");
  const [page, setPage] = useState(0);
  const [expanded, setExpanded] = useState<Set<number>>(new Set());

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    return records.filter((r) => {
      if (filter === "all" && r.status === "unchanged") return false;
      if (filter !== "all" && r.status !== filter) return false;
      if (q && !r.key.toLowerCase().includes(q)) return false;
      return true;
    });
  }, [records, filter, query]);

  const pageCount = Math.max(1, Math.ceil(filtered.length / PAGE_SIZE));
  const current = Math.min(page, pageCount - 1);
  const pageRows = filtered.slice(current * PAGE_SIZE, current * PAGE_SIZE + PAGE_SIZE);

  function toggle(i: number) {
    setExpanded((prev) => {
      const next = new Set(prev);
      next.has(i) ? next.delete(i) : next.add(i);
      return next;
    });
  }

  return (
    <div className="rounded-xl border bg-card shadow-sm">
      <div className="flex items-center gap-2 border-b p-3">
        <div className="relative flex-1">
          <Search className="pointer-events-none absolute left-2.5 top-2.5 h-4 w-4 text-muted-foreground" />
          <input
            value={query}
            onChange={(e) => {
              setQuery(e.target.value);
              setPage(0);
            }}
            placeholder="Search by record key…"
            className="w-full rounded-md border bg-background py-2 pl-8 pr-3 text-sm"
          />
        </div>
        <span className="text-xs text-muted-foreground">
          {filtered.length} record{filtered.length !== 1 ? "s" : ""}
        </span>
      </div>

      <div className="overflow-x-auto">
        <table className="w-full text-sm">
          <thead>
            <tr className="border-b text-left text-xs uppercase text-muted-foreground">
              <th className="w-8 p-3" />
              <th className="p-3">Record</th>
              <th className="p-3">Status</th>
              <th className="p-3 text-right">Row F1</th>
              <th className="p-3 text-right">Row F2</th>
              <th className="p-3">Changed columns</th>
            </tr>
          </thead>
          <tbody>
            {pageRows.length === 0 && (
              <tr>
                <td colSpan={6} className="p-8 text-center text-muted-foreground">
                  No records match this filter.
                </td>
              </tr>
            )}
            {pageRows.map((r, idx) => {
              const globalIdx = current * PAGE_SIZE + idx;
              const meta = STATUS_META[r.status];
              const isOpen = expanded.has(globalIdx);
              return (
                <Fragment key={globalIdx}>
                  <tr
                    className="cursor-pointer border-b hover:bg-muted/40"
                    onClick={() => toggle(globalIdx)}
                  >
                    <td className="p-3 text-muted-foreground">
                      {isOpen ? (
                        <ChevronDown className="h-4 w-4" />
                      ) : (
                        <ChevronRight className="h-4 w-4" />
                      )}
                    </td>
                    <td className="p-3 font-medium">
                      {r.key}
                      {r.is_duplicate && (
                        <span className="ml-2 rounded bg-amber-100 px-1.5 py-0.5 text-[10px] font-medium text-amber-800">
                          DUP
                        </span>
                      )}
                    </td>
                    <td className="p-3">
                      <span className={cn("inline-block rounded-full border px-2 py-0.5 text-xs font-medium", meta.badge)}>
                        {meta.label}
                      </span>
                    </td>
                    <td className="p-3 text-right tabular-nums text-muted-foreground">
                      {r.row1 ?? "—"}
                    </td>
                    <td className="p-3 text-right tabular-nums text-muted-foreground">
                      {r.row2 ?? "—"}
                    </td>
                    <td className="p-3 text-muted-foreground">
                      {r.changes.map((c) => c.column).join(", ") || "—"}
                    </td>
                  </tr>
                  {isOpen && (
                    <tr className="border-b bg-muted/20">
                      <td />
                      <td colSpan={5} className="p-4">
                        <RecordDetail record={r} />
                      </td>
                    </tr>
                  )}
                </Fragment>
              );
            })}
          </tbody>
        </table>
      </div>

      {pageCount > 1 && (
        <div className="flex items-center justify-between border-t p-3 text-sm">
          <span className="text-muted-foreground">
            Page {current + 1} of {pageCount}
          </span>
          <div className="flex gap-2">
            <button
              disabled={current === 0}
              onClick={() => setPage(current - 1)}
              className="rounded-md border px-3 py-1 disabled:opacity-40"
            >
              Previous
            </button>
            <button
              disabled={current >= pageCount - 1}
              onClick={() => setPage(current + 1)}
              className="rounded-md border px-3 py-1 disabled:opacity-40"
            >
              Next
            </button>
          </div>
        </div>
      )}
    </div>
  );
}

function RecordDetail({ record }: { record: RecordOut }) {
  if (record.status === "missing" || record.status === "added") {
    const vals = record.status === "missing" ? record.values1 : record.values2;
    const which = record.status === "missing" ? "File 1" : "File 2";
    return (
      <div>
        <p className="mb-2 text-xs font-medium text-muted-foreground">
          Only in {which}
        </p>
        <div className="grid grid-cols-2 gap-x-6 gap-y-1 sm:grid-cols-3">
          {Object.entries(vals).map(([k, v]) => (
            <div key={k} className="text-sm">
              <span className="text-muted-foreground">{k}: </span>
              {fmt(v)}
            </div>
          ))}
        </div>
      </div>
    );
  }

  const changedCols = new Set(record.changes.map((c) => c.column));
  const allCols = Object.keys({ ...record.values1, ...record.values2 });

  return (
    <div className="space-y-3">
      {(record.row1 !== record.row2) && (
        <div className="flex items-center gap-2 text-sm">
          <span className="font-medium">Row movement:</span>
          <span className="tabular-nums">{record.row1 ?? "—"}</span>
          <ArrowRight className="h-3.5 w-3.5 text-muted-foreground" />
          <span className="tabular-nums">{record.row2 ?? "—"}</span>
        </div>
      )}
      <table className="w-full max-w-xl text-sm">
        <thead>
          <tr className="text-left text-xs uppercase text-muted-foreground">
            <th className="py-1 pr-4">Column</th>
            <th className="py-1 pr-4">File 1</th>
            <th className="py-1 pr-4">File 2</th>
          </tr>
        </thead>
        <tbody>
          {allCols.map((col) => {
            const changed = changedCols.has(col);
            return (
              <tr key={col} className={changed ? "bg-orange-50" : ""}>
                <td className="py-1 pr-4 font-medium">{col}</td>
                <td className="py-1 pr-4">{fmt(record.values1[col])}</td>
                <td className={cn("py-1 pr-4", changed && "font-semibold text-orange-700")}>
                  {fmt(record.values2[col])}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
