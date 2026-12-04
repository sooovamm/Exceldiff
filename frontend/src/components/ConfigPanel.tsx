import { useState } from "react";
import { Link2, X } from "lucide-react";
import { cn } from "@/lib/utils";
import type { ColumnOverride, ColumnPair } from "@/types/comparison";

export interface CompareConfig {
  keyColumns: string[];
  caseSensitive: boolean;
  trimWhitespace: boolean;
  ignoreRowPosition: boolean;
}

interface Props {
  pairs: ColumnPair[];
  onlyIn1: string[];
  onlyIn2: string[];
  cols1: string[];
  cols2: string[];
  overrides: ColumnOverride[];
  onOverridesChange: (o: ColumnOverride[]) => void;
  mapBusy: boolean;
  config: CompareConfig;
  onChange: (c: CompareConfig) => void;
}

export function ConfigPanel({
  pairs,
  onlyIn1,
  onlyIn2,
  cols1,
  cols2,
  overrides,
  onOverridesChange,
  mapBusy,
  config,
  onChange,
}: Props) {
  // Matched columns are keyed on File 1's name (the canonical spelling the
  // backend renames File 2 to). Fuzzy pairs show their File 2 counterpart so
  // the user can see what was aligned. Manual links are shown separately.
  const fuzzy = pairs.filter((p) => !p.exact && !p.manual);

  const [draft1, setDraft1] = useState("");
  const [draft2, setDraft2] = useState("");

  // Columns available to link manually. A column already in a manual link is
  // excluded (one link each). File 1 / File 2 columns are split into those the
  // auto-matcher left unmatched (the usual thing you want to link) and those it
  // already paired (offered too, so you can re-home a wrong auto-match — e.g.
  // File 1's "GST IN Number*" auto-matched an empty namesake in File 2).
  const linked1 = new Set(overrides.map((o) => o.col1));
  const linked2 = new Set(overrides.map((o) => o.col2));
  const autoPairs = pairs.filter((p) => !p.manual);
  const auto1 = autoPairs.map((p) => p.col1).filter((c) => !linked1.has(c));
  const auto2 = autoPairs.map((p) => p.col2).filter((c) => !linked2.has(c));
  const free1 = onlyIn1.filter((c) => !linked1.has(c));
  const free2 = onlyIn2.filter((c) => !linked2.has(c));
  const canLink =
    draft1 !== "" &&
    draft2 !== "" &&
    cols1.includes(draft1) &&
    cols2.includes(draft2) &&
    !linked1.has(draft1) &&
    !linked2.has(draft2);

  function addLink() {
    if (!canLink) return;
    onOverridesChange([...overrides, { col1: draft1, col2: draft2 }]);
    setDraft1("");
    setDraft2("");
  }

  function removeLink(o: ColumnOverride) {
    onOverridesChange(
      overrides.filter((x) => !(x.col1 === o.col1 && x.col2 === o.col2)),
    );
  }

  function toggleKey(col: string) {
    const has = config.keyColumns.includes(col);
    onChange({
      ...config,
      keyColumns: has
        ? config.keyColumns.filter((c) => c !== col)
        : [...config.keyColumns, col],
    });
  }

  return (
    <div className="rounded-xl border bg-card p-5 shadow-sm">
      <h3 className="text-sm font-semibold">Comparison settings</h3>

      <div className="mt-4">
        <p className="text-xs font-medium">
          Matching key{" "}
          <span className="font-normal text-muted-foreground">
            (records are matched by this — pick one or more)
          </span>
        </p>

        {mapBusy ? (
          <p className="mt-2 text-xs text-muted-foreground">
            Matching columns between the two files…
          </p>
        ) : pairs.length === 0 ? (
          <p className="mt-2 rounded-md bg-red-50 p-2 text-xs text-red-700">
            No columns could be matched between the two sheets — even allowing
            for different spelling. Check you picked the right sheets and header
            rows.
          </p>
        ) : (
          <div className="mt-2 flex flex-wrap gap-2">
            {pairs.map((p) => {
              const active = config.keyColumns.includes(p.col1);
              return (
                <button
                  key={p.col1}
                  onClick={() => toggleKey(p.col1)}
                  title={
                    p.manual
                      ? `Manually linked: File 1 "${p.col1}" ↔ File 2 "${p.col2}"`
                      : p.exact
                        ? `Matches "${p.col2}" in File 2`
                        : `Fuzzy match: File 1 "${p.col1}" ↔ File 2 "${p.col2}" (${Math.round(
                            p.score * 100,
                          )}%)`
                  }
                  className={cn(
                    "inline-flex items-center rounded-full border px-3 py-1 text-xs font-medium transition-colors",
                    active
                      ? "border-primary bg-primary text-primary-foreground"
                      : "hover:bg-muted",
                    !active && p.manual && "border-sky-400",
                    !active && !p.exact && !p.manual && "border-amber-400",
                  )}
                >
                  {p.col1}
                  {p.manual && <Link2 className="ml-1 h-3 w-3 opacity-70" />}
                  {!p.exact && !p.manual && (
                    <span className="ml-1 opacity-70">≈</span>
                  )}
                </button>
              );
            })}
          </div>
        )}
      </div>

      <div className="mt-4 space-y-2">
        <Toggle
          label="Case-insensitive matching"
          checked={!config.caseSensitive}
          onChange={(v) => onChange({ ...config, caseSensitive: !v })}
        />
        <Toggle
          label="Ignore leading/trailing whitespace"
          checked={config.trimWhitespace}
          onChange={(v) => onChange({ ...config, trimWhitespace: v })}
        />
        <Toggle
          label="Ignore row position (don't flag moves)"
          checked={config.ignoreRowPosition}
          onChange={(v) => onChange({ ...config, ignoreRowPosition: v })}
        />
      </div>

      {fuzzy.length > 0 && (
        <div className="mt-4 rounded-md bg-amber-50 p-3 text-xs text-amber-800">
          <p className="font-medium">
            {fuzzy.length} column(s) matched by similar (not identical) names
          </p>
          <ul className="mt-1 space-y-0.5">
            {fuzzy.map((p) => (
              <li key={p.col1}>
                File 1 <span className="font-medium">{p.col1}</span> ↔ File 2{" "}
                <span className="font-medium">{p.col2}</span>{" "}
                <span className="opacity-70">
                  ({Math.round(p.score * 100)}%)
                </span>
              </li>
            ))}
          </ul>
        </div>
      )}

      {!mapBusy && (cols1.length > 0 || cols2.length > 0) && (
        <div className="mt-4 rounded-md border border-sky-200 bg-sky-50/60 p-3">
          <p className="flex items-center gap-1.5 text-xs font-medium text-foreground">
            <Link2 className="h-3.5 w-3.5" /> Link columns that mean the same
            thing
          </p>
          <p className="mt-1 text-xs text-muted-foreground">
            Same field, different names the auto-matcher missed (e.g.{" "}
            <span className="font-medium">GST IN Number*</span> ↔{" "}
            <span className="font-medium">data/GSTIN</span>)? Link them here to
            collapse them into one row.
          </p>

          {overrides.length > 0 && (
            <ul className="mt-2 space-y-1">
              {overrides.map((o) => (
                <li
                  key={`${o.col1}|${o.col2}`}
                  className="flex items-center gap-2 rounded-md bg-background px-2 py-1 text-xs"
                >
                  <span className="font-medium">{o.col1}</span>
                  <span className="text-muted-foreground">↔</span>
                  <span className="font-medium">{o.col2}</span>
                  <button
                    onClick={() => removeLink(o)}
                    title="Remove this link"
                    className="ml-auto rounded p-0.5 text-muted-foreground hover:bg-muted hover:text-foreground"
                  >
                    <X className="h-3.5 w-3.5" />
                  </button>
                </li>
              ))}
            </ul>
          )}

          <div className="mt-2 flex flex-wrap items-center gap-2">
            <ColSelect
              value={draft1}
              onChange={setDraft1}
              placeholder="File 1 column…"
              unmatched={free1}
              matched={auto1}
            />
            <span className="text-muted-foreground">↔</span>
            <ColSelect
              value={draft2}
              onChange={setDraft2}
              placeholder="File 2 column…"
              unmatched={free2}
              matched={auto2}
            />
            <button
              onClick={addLink}
              disabled={!canLink}
              className="inline-flex items-center gap-1 rounded-md border bg-background px-3 py-1.5 text-xs font-medium hover:bg-muted disabled:opacity-40"
            >
              <Link2 className="h-3.5 w-3.5" /> Link
            </button>
          </div>

          {(onlyIn1.length > 0 || onlyIn2.length > 0) && (
            <div className="mt-3 border-t border-sky-200 pt-2 text-xs text-muted-foreground">
              <p className="font-medium text-foreground">
                Still unmatched (compared only where present)
              </p>
              {onlyIn1.length > 0 && (
                <p>Only in File 1: {onlyIn1.join(", ")}</p>
              )}
              {onlyIn2.length > 0 && (
                <p>Only in File 2: {onlyIn2.join(", ")}</p>
              )}
            </div>
          )}
        </div>
      )}
    </div>
  );
}

function ColSelect({
  value,
  onChange,
  placeholder,
  unmatched,
  matched,
}: {
  value: string;
  onChange: (v: string) => void;
  placeholder: string;
  unmatched: string[];
  matched: string[];
}) {
  return (
    <select
      value={value}
      onChange={(e) => onChange(e.target.value)}
      className="max-w-[45%] flex-1 rounded-md border bg-background px-2 py-1.5 text-xs"
    >
      <option value="">{placeholder}</option>
      {unmatched.length > 0 && (
        <optgroup label="Unmatched">
          {unmatched.map((c) => (
            <option key={c} value={c}>
              {c}
            </option>
          ))}
        </optgroup>
      )}
      {matched.length > 0 && (
        <optgroup label="Already matched (re-link)">
          {matched.map((c) => (
            <option key={c} value={c}>
              {c}
            </option>
          ))}
        </optgroup>
      )}
    </select>
  );
}

function Toggle({
  label,
  checked,
  onChange,
}: {
  label: string;
  checked: boolean;
  onChange: (v: boolean) => void;
}) {
  return (
    <label className="flex cursor-pointer items-center gap-2 text-sm">
      <input
        type="checkbox"
        checked={checked}
        onChange={(e) => onChange(e.target.checked)}
        className="h-4 w-4 rounded border-border"
      />
      {label}
    </label>
  );
}
