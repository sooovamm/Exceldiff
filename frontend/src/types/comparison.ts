export interface SheetMeta {
  name: string;
  rows: number;
  columns: string[];
}

export interface UploadResponse {
  file_id: string;
  original_name: string;
  size: number;
  sheets: SheetMeta[];
}

export interface PreviewResponse {
  columns: string[];
  rows: Record<string, unknown>[];
  total_rows: number;
}

export type RecordStatus =
  | "unchanged"
  | "moved"
  | "modified"
  | "moved_modified"
  | "missing"
  | "added";

export interface CellChange {
  column: string;
  old: unknown;
  new: unknown;
}

export interface RecordOut {
  key: string;
  status: RecordStatus;
  row1: number | null;
  row2: number | null;
  changes: CellChange[];
  is_duplicate: boolean;
  values1: Record<string, unknown>;
  values2: Record<string, unknown>;
}

export interface Summary {
  total_1: number;
  total_2: number;
  unchanged: number;
  moved: number;
  modified: number;
  moved_modified: number;
  missing: number;
  added: number;
  duplicate_keys_1: number;
  duplicate_keys_2: number;
}

export interface ColumnDiff {
  only_in_1: string[];
  only_in_2: string[];
  common: string[];
}

export interface ColumnPair {
  col1: string;
  col2: string;
  score: number;
  exact: boolean;
  manual: boolean;
}

/** A user-declared link: File 1 `col1` is the same field as File 2 `col2`. */
export interface ColumnOverride {
  col1: string;
  col2: string;
}

export interface ColumnMapResponse {
  pairs: ColumnPair[];
  only_in_1: string[];
  only_in_2: string[];
}

export interface CompareResponse {
  comparison_id: string;
  summary: Summary;
  columns: ColumnDiff;
  column_pairs: ColumnPair[];
  warnings: string[];
  records: RecordOut[];
}

export interface CompareRequest {
  file_id_1: string;
  file_id_2: string;
  sheet_1?: string | null;
  sheet_2?: string | null;
  key_columns: string[];
  compare_columns?: string[] | null;
  case_sensitive: boolean;
  trim_whitespace: boolean;
  ignore_row_position: boolean;
  header_row_1: number;
  header_row_2: number;
  column_overrides: ColumnOverride[];
}
