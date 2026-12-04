import { useEffect, useState } from "react";
import {
  FileSpreadsheet,
  GitCompareArrows,
  Download,
  Loader2,
  RotateCcw,
  AlertTriangle,
} from "lucide-react";
import { FileCard } from "@/components/FileCard";
import { ConfigPanel, type CompareConfig } from "@/components/ConfigPanel";
import { SummaryCards } from "@/components/SummaryCards";
import { ResultsTable } from "@/components/ResultsTable";
import { api } from "@/services/api";
import type {
  ColumnOverride,
  ColumnPair,
  CompareResponse,
  RecordStatus,
  UploadResponse,
} from "@/types/comparison";

export default function App() {
  const [file1, setFile1] = useState<UploadResponse | null>(null);
  const [file2, setFile2] = useState<UploadResponse | null>(null);
  const [sheet1, setSheet1] = useState<string | null>(null);
  const [sheet2, setSheet2] = useState<string | null>(null);
  const [headerRow1, setHeaderRow1] = useState(1);
  const [headerRow2, setHeaderRow2] = useState(1);
  const [cols1, setCols1] = useState<string[]>([]);
  const [cols2, setCols2] = useState<string[]>([]);
  const [colsBusy1, setColsBusy1] = useState(false);
  const [colsBusy2, setColsBusy2] = useState(false);
  const [pairs, setPairs] = useState<ColumnPair[]>([]);
  const [onlyIn1, setOnlyIn1] = useState<string[]>([]);
  const [onlyIn2, setOnlyIn2] = useState<string[]>([]);
  const [overrides, setOverrides] = useState<ColumnOverride[]>([]);
  const [mapBusy, setMapBusy] = useState(false);
  const [config, setConfig] = useState<CompareConfig>({
    keyColumns: [],
    caseSensitive: false,
    trimWhitespace: true,
    ignoreRowPosition: false,
  });
  const [result, setResult] = useState<CompareResponse | null>(null);
  const [filter, setFilter] = useState<RecordStatus | "all">("all");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  // Auto-detect the header row when a file is uploaded or its sheet changes,
  // so files with blank/title/banner rows above the headers "just work".
  // Depends only on file/sheet (not headerRow), so a later manual edit stands.
  useEffect(() => {
    if (!file1) return;
    let cancelled = false;
    api
      .detectHeader(file1.file_id, sheet1)
      .then((r) => !cancelled && setHeaderRow1(r.header_row))
      .catch(() => {});
    return () => {
      cancelled = true;
    };
  }, [file1, sheet1]);

  useEffect(() => {
    if (!file2) return;
    let cancelled = false;
    api
      .detectHeader(file2.file_id, sheet2)
      .then((r) => !cancelled && setHeaderRow2(r.header_row))
      .catch(() => {});
    return () => {
      cancelled = true;
    };
  }, [file2, sheet2]);

  // Fetch the real columns for each file whenever its sheet or header row
  // changes, so the user can see (and correct) which row holds the headers.
  useEffect(() => {
    if (!file1) {
      setCols1([]);
      return;
    }
    let cancelled = false;
    setColsBusy1(true);
    api
      .preview(file1.file_id, sheet1, headerRow1)
      .then((p) => !cancelled && setCols1(p.columns))
      .catch(() => !cancelled && setCols1([]))
      .finally(() => !cancelled && setColsBusy1(false));
    return () => {
      cancelled = true;
    };
  }, [file1, sheet1, headerRow1]);

  useEffect(() => {
    if (!file2) {
      setCols2([]);
      return;
    }
    let cancelled = false;
    setColsBusy2(true);
    api
      .preview(file2.file_id, sheet2, headerRow2)
      .then((p) => !cancelled && setCols2(p.columns))
      .catch(() => !cancelled && setCols2([]))
      .finally(() => !cancelled && setColsBusy2(false));
    return () => {
      cancelled = true;
    };
  }, [file2, sheet2, headerRow2]);

  // Ask the backend how the two files' columns line up (matching equivalent
  // headers across different spellings). This drives the key picker so the
  // user can match on columns even when File 2 names them differently.
  useEffect(() => {
    if (!file1 || !file2) {
      setPairs([]);
      setOnlyIn1([]);
      setOnlyIn2([]);
      return;
    }
    let cancelled = false;
    setMapBusy(true);
    api
      .columnMap({
        file_id_1: file1.file_id,
        file_id_2: file2.file_id,
        sheet_1: sheet1,
        sheet_2: sheet2,
        header_row_1: headerRow1,
        header_row_2: headerRow2,
        column_overrides: overrides,
      })
      .then((m) => {
        if (cancelled) return;
        setPairs(m.pairs);
        setOnlyIn1(m.only_in_1);
        setOnlyIn2(m.only_in_2);
      })
      .catch(() => {
        if (cancelled) return;
        setPairs([]);
        setOnlyIn1([]);
        setOnlyIn2([]);
      })
      .finally(() => !cancelled && setMapBusy(false));
    return () => {
      cancelled = true;
    };
  }, [file1, file2, sheet1, sheet2, headerRow1, headerRow2, overrides]);

  // Drop manual column links whose columns no longer exist (e.g. after the
  // header row or sheet changed). The backend ignores stale links too, but
  // pruning keeps the UI honest.
  useEffect(() => {
    if (!cols1.length && !cols2.length) return;
    const s1 = new Set(cols1);
    const s2 = new Set(cols2);
    setOverrides((prev) => {
      const valid = prev.filter((o) => s1.has(o.col1) && s2.has(o.col2));
      return valid.length === prev.length ? prev : valid;
    });
  }, [cols1, cols2]);

  // Drop any selected key columns that are no longer matched across the files.
  useEffect(() => {
    const matched = new Set(pairs.map((p) => p.col1));
    setConfig((c) => {
      const valid = c.keyColumns.filter((k) => matched.has(k));
      return valid.length === c.keyColumns.length
        ? c
        : { ...c, keyColumns: valid };
    });
  }, [pairs]);

  const canCompare =
    file1 && file2 && config.keyColumns.length > 0 && !busy;

  async function runCompare() {
    if (!file1 || !file2) return;
    setBusy(true);
    setError("");
    try {
      const res = await api.compare({
        file_id_1: file1.file_id,
        file_id_2: file2.file_id,
        sheet_1: sheet1,
        sheet_2: sheet2,
        key_columns: config.keyColumns,
        case_sensitive: config.caseSensitive,
        trim_whitespace: config.trimWhitespace,
        ignore_row_position: config.ignoreRowPosition,
        header_row_1: headerRow1,
        header_row_2: headerRow2,
        column_overrides: overrides,
      });
      setResult(res);
      setFilter("all");
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  function reset() {
    setResult(null);
    setError("");
  }

  return (
    <div className="min-h-screen bg-background text-foreground">
      <header className="sticky top-0 z-10 border-b bg-background/80 backdrop-blur">
        <div className="container flex h-16 items-center gap-3">
          <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-primary text-primary-foreground">
            <FileSpreadsheet className="h-5 w-5" />
          </div>
          <div className="flex-1">
            <h1 className="text-lg font-semibold leading-none">ExcelDiff</h1>
            <p className="text-xs text-muted-foreground">
              Compare two spreadsheets, find every difference
            </p>
          </div>
          {result && (
            <>
              <a
                href={api.exportUrl(result.comparison_id)}
                className="inline-flex items-center gap-2 rounded-lg bg-primary px-3 py-2 text-sm font-medium text-primary-foreground hover:bg-primary/90"
              >
                <Download className="h-4 w-4" /> Download report
              </a>
              <button
                onClick={reset}
                className="inline-flex items-center gap-2 rounded-lg border px-3 py-2 text-sm font-medium hover:bg-muted"
              >
                <RotateCcw className="h-4 w-4" /> New
              </button>
            </>
          )}
        </div>
      </header>

      <main className="container space-y-6 py-8">
        {!result && (
          <>
            <div className="grid gap-4 md:grid-cols-2">
              <FileCard
                label="Excel File 1 (original)"
                value={file1}
                sheet={sheet1}
                headerRow={headerRow1}
                detectedColumns={cols1}
                columnsBusy={colsBusy1}
                onUploaded={(res) => {
                  setFile1(res);
                  setHeaderRow1(1);
                }}
                onSheetChange={setSheet1}
                onHeaderRowChange={setHeaderRow1}
                onClear={() => {
                  setFile1(null);
                  setSheet1(null);
                  setConfig((c) => ({ ...c, keyColumns: [] }));
                  setOverrides([]);
                }}
              />
              <FileCard
                label="Excel File 2 (new)"
                value={file2}
                sheet={sheet2}
                headerRow={headerRow2}
                detectedColumns={cols2}
                columnsBusy={colsBusy2}
                onUploaded={(res) => {
                  setFile2(res);
                  setHeaderRow2(1);
                }}
                onSheetChange={setSheet2}
                onHeaderRowChange={setHeaderRow2}
                onClear={() => {
                  setFile2(null);
                  setSheet2(null);
                  setConfig((c) => ({ ...c, keyColumns: [] }));
                  setOverrides([]);
                }}
              />
            </div>

            {file1 && file2 && (
              <ConfigPanel
                pairs={pairs}
                onlyIn1={onlyIn1}
                onlyIn2={onlyIn2}
                cols1={cols1}
                cols2={cols2}
                overrides={overrides}
                onOverridesChange={setOverrides}
                mapBusy={mapBusy}
                config={config}
                onChange={setConfig}
              />
            )}

            {error && (
              <div className="flex items-center gap-2 rounded-lg border border-destructive/30 bg-destructive/5 p-3 text-sm text-destructive">
                <AlertTriangle className="h-4 w-4" /> {error}
              </div>
            )}

            <div className="flex items-center justify-end gap-3">
              {file1 && file2 && config.keyColumns.length === 0 && (
                <span className="text-sm text-muted-foreground">
                  Pick a matching key to continue
                </span>
              )}
              <button
                disabled={!canCompare}
                onClick={runCompare}
                className="inline-flex items-center gap-2 rounded-lg bg-primary px-5 py-2.5 text-sm font-semibold text-primary-foreground transition-opacity hover:bg-primary/90 disabled:opacity-40"
              >
                {busy ? (
                  <Loader2 className="h-4 w-4 animate-spin" />
                ) : (
                  <GitCompareArrows className="h-4 w-4" />
                )}
                Compare Excel files
              </button>
            </div>
          </>
        )}

        {result && (
          <div className="space-y-6">
            {result.warnings.length > 0 && (
              <div className="rounded-lg border border-amber-300 bg-amber-50 p-3 text-sm text-amber-800">
                {result.warnings.map((w, i) => (
                  <div key={i} className="flex items-center gap-2">
                    <AlertTriangle className="h-4 w-4" /> {w}
                  </div>
                ))}
              </div>
            )}
            <SummaryCards
              summary={result.summary}
              active={filter}
              onPick={setFilter}
            />
            <ResultsTable records={result.records} filter={filter} />
          </div>
        )}
      </main>
    </div>
  );
}
