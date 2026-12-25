export interface UserInfo {
  user_id: string;
  role: string;
}

export interface OverviewResponse {
  user: UserInfo;
  counts: {
    datasources: number;
    subjects: number;
    datasets: number;
    boards: number;
  };
  mcp: {
    endpoint: string;
    auth_hint: string;
  };
}

export interface DatasourceItem {
  name: string;
  dialect: string;
  placeholder_style: string;
}

export interface DatasourceTestResult {
  ok: boolean;
  datasource: string;
  dialect: string;
  elapsed_ms: number;
  sample_table_count?: number;
  error?: string;
}

export interface TableItem {
  table: string;
  engine?: string;
  comment?: string;
}

export interface ColumnItem {
  name: string;
  type: string;
  nullable: boolean;
  comment?: string;
}

export interface SubjectItem {
  code: string;
  name: string;
  description: string;
  datasource: string;
  allowed_tables: string[];
  dataset_count?: number;
  board_count?: number;
  boards?: BoardItem[];
}

export interface DatasetItem {
  id: string;
  name: string;
  datasource?: string | null;
  sql: string;
  params: string[];
  row_perm_field?: string | null;
  rls_target_tables: string[];
  forbid_select_star?: boolean;
  max_rows?: number | null;
  export_columns?: Record<string, string>;
}

export type VisibilityType = "owner" | "authenticated" | "allowlist";

export interface BoardItem {
  code: string;
  name: string;
  description: string;
  owner_id: string;
  visibility: VisibilityType;
  allowlist: string[];
  datasets: string[];
  subject_code?: string;
  subject_name?: string;
  board_url?: string;
}

export interface SqlTrialResult {
  columns: string[];
  rows: Record<string, unknown>[];
  row_count: number;
  elapsed_ms: number;
}

async function request<T>(url: string, options: RequestInit = {}): Promise<T> {
  const headers: Record<string, string> = {
    "Content-Type": "application/json",
    ...(options.headers as Record<string, string> | undefined),
  };
  const resp = await fetch(url, {
    ...options,
    headers,
    credentials: "same-origin",
  });
  if (!resp.ok) {
    let detail = resp.statusText;
    try {
      const data = await resp.json();
      detail = data.detail || detail;
    } catch {
      // ignore parse failure
    }
    throw new Error(detail || `HTTP ${resp.status}`);
  }
  return resp.json() as Promise<T>;
}

export const api = {
  // Portal
  listPortalSubjects: () => request<{ subjects: SubjectItem[] }>("/api/subjects"),

  // Admin overview
  getOverview: () => request<OverviewResponse>("/api/admin/overview"),

  // Datasources
  listDatasources: () => request<{ datasources: DatasourceItem[] }>("/api/admin/datasources"),
  testDatasource: (name: string) =>
    request<DatasourceTestResult>(`/api/admin/datasources/${encodeURIComponent(name)}/test`, {
      method: "POST",
    }),
  listTables: (name: string, keyword = "") => {
    const q = new URLSearchParams();
    if (keyword.trim()) q.set("keyword", keyword.trim());
    q.set("limit", "200");
    return request<{ datasource: string; tables: TableItem[] }>(
      `/api/admin/datasources/${encodeURIComponent(name)}/tables?${q.toString()}`
    );
  },
  describeTable: (name: string, table: string) =>
    request<{ datasource: string; table: string; columns: ColumnItem[] }>(
      `/api/admin/datasources/${encodeURIComponent(name)}/tables/${encodeURIComponent(table)}/columns`
    ),

  // Subjects
  listAdminSubjects: () => request<{ subjects: SubjectItem[] }>("/api/admin/subjects"),
  upsertSubject: (payload: {
    code: string;
    name: string;
    description: string;
    datasource: string;
    allowed_tables: string[];
  }) =>
    request<{ saved: boolean; subject: SubjectItem }>("/api/admin/subjects", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  deleteSubject: (code: string, force = false) =>
    request<{ deleted: boolean }>(
      `/api/admin/subjects/${encodeURIComponent(code)}?force=${force ? "true" : "false"}`,
      { method: "DELETE" }
    ),

  // Datasets & SQL Trial
  listDatasets: (subjectCode: string) =>
    request<{ subject_code: string; datasets: DatasetItem[] }>(
      `/api/admin/subjects/${encodeURIComponent(subjectCode)}/datasets`
    ),
  upsertDataset: (
    subjectCode: string,
    payload: {
      id: string;
      name: string;
      datasource?: string | null;
      sql: string;
      params: string[];
      row_perm_field?: string | null;
      rls_target_tables?: string[];
      max_rows?: number | null;
      export_columns?: Record<string, string>;
    }
  ) =>
    request<{ saved: boolean; dataset: DatasetItem }>(
      `/api/admin/subjects/${encodeURIComponent(subjectCode)}/datasets`,
      { method: "POST", body: JSON.stringify(payload) }
    ),
  deleteDataset: (subjectCode: string, datasetId: string) =>
    request<{ deleted: boolean }>(
      `/api/admin/subjects/${encodeURIComponent(subjectCode)}/datasets/${encodeURIComponent(datasetId)}`,
      { method: "DELETE" }
    ),
  trialSql: (payload: {
    subject_code: string;
    sql: string;
    datasource?: string | null;
    params?: Record<string, unknown>;
    declared_params?: string[] | null;
    row_perm_field?: string | null;
    limit?: number;
  }) =>
    request<SqlTrialResult>("/api/admin/sql/trial", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  // Boards
  listBoards: () => request<{ boards: BoardItem[] }>("/api/admin/boards"),
  updateBoardMeta: (
    subjectCode: string,
    boardCode: string,
    payload: {
      name?: string;
      description?: string;
      visibility?: VisibilityType;
      allowlist?: string[];
    }
  ) =>
    request<{ saved: boolean; board: BoardItem }>(
      `/api/admin/subjects/${encodeURIComponent(subjectCode)}/boards/${encodeURIComponent(boardCode)}`,
      { method: "PATCH", body: JSON.stringify(payload) }
    ),
  deleteBoard: (subjectCode: string, boardCode: string) =>
    request<{ deleted: boolean }>(
      `/api/admin/subjects/${encodeURIComponent(subjectCode)}/boards/${encodeURIComponent(boardCode)}`,
      { method: "DELETE" }
    ),
};
