/** Typed API client. In dev, Vite proxies `/api` to the FastAPI backend. */

import type {
  ColumnMapResponse,
  ColumnOverride,
  CompareRequest,
  CompareResponse,
  PreviewResponse,
  UploadResponse,
} from "@/types/comparison";

const BASE = import.meta.env.VITE_API_BASE ?? "";

export interface HealthResponse {
  status: string;
  app: string;
  version: string;
  environment: string;
}

async function parseError(resp: Response): Promise<string> {
  let message = `Request failed (${resp.status})`;
  try {
    const body = await resp.json();
    message = body?.error?.message ?? body?.detail ?? message;
  } catch {
    /* ignore */
  }
  return message;
}

async function getJson<T>(path: string): Promise<T> {
  const resp = await fetch(`${BASE}${path}`);
  if (!resp.ok) throw new Error(await parseError(resp));
  return resp.json() as Promise<T>;
}

async function postJson<T>(path: string, body: unknown): Promise<T> {
  const resp = await fetch(`${BASE}${path}`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!resp.ok) throw new Error(await parseError(resp));
  return resp.json() as Promise<T>;
}

export const api = {
  health: () => getJson<HealthResponse>("/api/health"),

  async upload(file: File): Promise<UploadResponse> {
    const form = new FormData();
    form.append("file", file);
    const resp = await fetch(`${BASE}/api/upload`, {
      method: "POST",
      body: form,
    });
    if (!resp.ok) throw new Error(await parseError(resp));
    return resp.json() as Promise<UploadResponse>;
  },

  preview: (
    fileId: string,
    sheet: string | null,
    headerRow: number,
    limit = 10,
  ) => {
    const params = new URLSearchParams({
      header_row: String(headerRow),
      limit: String(limit),
    });
    if (sheet) params.set("sheet", sheet);
    return getJson<PreviewResponse>(
      `/api/workbook/${fileId}/preview?${params.toString()}`,
    );
  },

  detectHeader: (fileId: string, sheet: string | null) => {
    const q = sheet ? `?sheet=${encodeURIComponent(sheet)}` : "";
    return getJson<{ header_row: number }>(
      `/api/workbook/${fileId}/detect-header${q}`,
    );
  },

  columnMap: (req: {
    file_id_1: string;
    file_id_2: string;
    sheet_1?: string | null;
    sheet_2?: string | null;
    header_row_1: number;
    header_row_2: number;
    column_overrides: ColumnOverride[];
  }) => postJson<ColumnMapResponse>("/api/column-map", req),

  compare: (req: CompareRequest) =>
    postJson<CompareResponse>("/api/compare", req),

  exportUrl: (comparisonId: string) =>
    `${BASE}/api/compare/${comparisonId}/export`,
};
