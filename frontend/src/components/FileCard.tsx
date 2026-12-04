import { useRef, useState } from "react";
import {
  FileSpreadsheet,
  Loader2,
  UploadCloud,
  X,
  CheckCircle2,
} from "lucide-react";
import { api } from "@/services/api";
import type { UploadResponse } from "@/types/comparison";
import { cn } from "@/lib/utils";

interface Props {
  label: string;
  value: UploadResponse | null;
  sheet: string | null;
  headerRow: number;
  detectedColumns: string[];
  columnsBusy: boolean;
  onUploaded: (res: UploadResponse) => void;
  onSheetChange: (sheet: string) => void;
  onHeaderRowChange: (row: number) => void;
  onClear: () => void;
}

function humanSize(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`;
}

export function FileCard({
  label,
  value,
  sheet,
  headerRow,
  detectedColumns,
  columnsBusy,
  onUploaded,
  onSheetChange,
  onHeaderRowChange,
  onClear,
}: Props) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [dragging, setDragging] = useState(false);

  async function handleFile(file: File) {
    setError("");
    setBusy(true);
    try {
      const res = await api.upload(file);
      onUploaded(res);
      if (res.sheets[0]) onSheetChange(res.sheets[0].name);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="rounded-xl border bg-card p-5 shadow-sm">
      <div className="mb-3 flex items-center justify-between">
        <h3 className="text-sm font-semibold">{label}</h3>
        {value && (
          <button
            onClick={onClear}
            className="inline-flex items-center gap-1 rounded-md px-2 py-1 text-xs text-muted-foreground hover:bg-muted"
          >
            <X className="h-3.5 w-3.5" /> Remove
          </button>
        )}
      </div>

      {!value ? (
        <div
          onClick={() => inputRef.current?.click()}
          onDragOver={(e) => {
            e.preventDefault();
            setDragging(true);
          }}
          onDragLeave={() => setDragging(false)}
          onDrop={(e) => {
            e.preventDefault();
            setDragging(false);
            const f = e.dataTransfer.files?.[0];
            if (f) void handleFile(f);
          }}
          className={cn(
            "flex cursor-pointer flex-col items-center justify-center gap-2 rounded-lg border-2 border-dashed p-8 text-center transition-colors",
            dragging ? "border-primary bg-primary/5" : "border-border hover:border-primary/50",
          )}
        >
          {busy ? (
            <Loader2 className="h-7 w-7 animate-spin text-primary" />
          ) : (
            <UploadCloud className="h-7 w-7 text-muted-foreground" />
          )}
          <div className="text-sm font-medium">
            {busy ? "Uploading…" : "Drop .xlsx / .xls / .csv here"}
          </div>
          <div className="text-xs text-muted-foreground">or click to browse</div>
          <input
            ref={inputRef}
            type="file"
            accept=".xlsx,.xls,.csv,.tsv"
            className="hidden"
            onChange={(e) => {
              const f = e.target.files?.[0];
              if (f) void handleFile(f);
              e.target.value = "";
            }}
          />
        </div>
      ) : (
        <div className="space-y-3">
          <div className="flex items-start gap-3 rounded-lg border bg-muted/40 p-3">
            <FileSpreadsheet className="mt-0.5 h-5 w-5 text-primary" />
            <div className="min-w-0 flex-1">
              <div className="truncate text-sm font-medium">
                {value.original_name}
              </div>
              <div className="text-xs text-muted-foreground">
                {humanSize(value.size)} · {value.sheets.length} sheet
                {value.sheets.length !== 1 ? "s" : ""}
              </div>
            </div>
            <CheckCircle2 className="h-5 w-5 text-green-600" />
          </div>

          {value.sheets.length > 1 && (
            <label className="block text-xs font-medium">
              Sheet
              <select
                value={sheet ?? ""}
                onChange={(e) => onSheetChange(e.target.value)}
                className="mt-1 w-full rounded-md border bg-background px-2 py-1.5 text-sm"
              >
                {value.sheets.map((s) => (
                  <option key={s.name} value={s.name}>
                    {s.name} ({s.rows} rows)
                  </option>
                ))}
              </select>
            </label>
          )}

          <div className="flex items-end gap-3">
            <label className="block text-xs font-medium">
              Header row (Excel)
              <input
                type="number"
                min={1}
                value={headerRow}
                onChange={(e) =>
                  onHeaderRowChange(Math.max(1, Number(e.target.value) || 1))
                }
                className="mt-1 w-24 rounded-md border bg-background px-2 py-1.5 text-sm"
              />
            </label>
            <p className="pb-1.5 text-[11px] leading-tight text-muted-foreground">
              The row your column titles are on. Increase it if the detected
              columns below look wrong (e.g. a title banner is on row 1).
            </p>
          </div>

          <div className="rounded-md border bg-muted/30 p-2">
            <div className="mb-1 flex items-center gap-1.5 text-[11px] font-medium text-muted-foreground">
              Detected columns
              {columnsBusy && <Loader2 className="h-3 w-3 animate-spin" />}
            </div>
            {detectedColumns.length === 0 ? (
              <p className="text-xs text-muted-foreground">
                {columnsBusy ? "Reading…" : "No columns found at this row."}
              </p>
            ) : (
              <div className="flex flex-wrap gap-1">
                {detectedColumns.map((c) => (
                  <span
                    key={c}
                    className={cn(
                      "rounded border bg-background px-1.5 py-0.5 text-[11px]",
                      c.startsWith("Unnamed:") && "border-amber-300 text-amber-700",
                    )}
                  >
                    {c}
                  </span>
                ))}
              </div>
            )}
          </div>
        </div>
      )}

      {error && <p className="mt-2 text-xs text-destructive">{error}</p>}
    </div>
  );
}
