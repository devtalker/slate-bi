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
  meta_db?: {
    engine: string;
    path: string;
  };
}

export interface AuditLogItem {
  id: number;
  user_id: string;
  action: string;
  subject_code: string;
  dataset_id: string;
  datasource: string;
  row_count: number;
  elapsed_ms: number;
  rls_applied: boolean;
  status: string;
  error_msg: string;
  created_at: string;
}

export type DatasourceKind = "sqlite" | "clickhouse" | "dm8" | "inceptor";

export interface DatasourceItem {
  name: string;
  dialect: DatasourceKind;
  placeholder_style: string;
  description: string;
  summary: string;
  config: Record<string, unknown>;
  is_builtin: boolean;
  updated_at: string;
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
  id: string;
  code: string;
  name: string;
  description: string;
  datasource: string;
  allowed_tables: string[];
  extra_datasources?: Record<string, string[]>;
  dataset_count?: number;
  board_count?: number;
  boards?: BoardItem[];
}

export interface DatasetItem {
  id: string;
  code: string;
  name: string;
  datasource?: string | null;
  sql: string;
  params: string[];
  row_perm_field?: string | null;
  rls_target_tables: string[];
  forbid_select_star?: boolean;
  max_rows?: number | null;
  export_columns?: Record<string, string>;
  source_tables?: string[];
  sql_parse_error?: string | null;
  used_by_boards?: Array<{ id: string; code: string; name: string }>;
}

export type VisibilityType = "owner" | "authenticated" | "allowlist";

export interface BoardItem {
  id: string;
  code: string;
  name: string;
  description: string;
  owner_id: string;
  visibility: VisibilityType;
  allowlist: string[];
  datasets: string[];
  effective_datasets?: string[];
  undeclared_datasets?: string[];
  missing_datasets?: string[];
  subject_id?: string;
  subject_code?: string;
  subject_name?: string;
  board_url?: string;
}

export interface DependencyRef {
  kind: "datasource" | "subject" | "dataset" | "board" | string;
  id: string;
  code?: string;
  name: string;
  source?: "declared" | "html" | "both" | string;
  datasource?: string;
  table?: string;
}

export interface LineageIssue {
  level: "error" | "warning" | "info";
  code: string;
  message: string;
}

export interface LineageNode {
  id: string;
  kind: "datasource" | "table" | "dataset" | "board";
  raw_id: string;
  code?: string;
  label: string;
  meta: Record<string, unknown>;
  issues: LineageIssue[];
}

export interface LineageEdge {
  source: string;
  target: string;
  kind: "contains" | "reads" | "feeds";
  status: "ok" | "warning" | "broken";
  label?: string;
}

export interface LineageGraphResponse {
  subject_id: string;
  subject_name: string;
  focus_node_id?: string;
  focus_node?: LineageNode;
  nodes: LineageNode[];
  edges: LineageEdge[];
  upstream?: LineageNode[];
  downstream?: LineageNode[];
  summary: Record<string, number>;
}

export class ApiError extends Error {
  status: number;
  code?: string;
  resource?: Record<string, unknown>;
  dependents?: DependencyRef[];

  constructor(
    message: string,
    status: number,
    extra?: {
      code?: string;
      resource?: Record<string, unknown>;
      dependents?: DependencyRef[];
    }
  ) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = extra?.code;
    this.resource = extra?.resource;
    this.dependents = extra?.dependents;
  }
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
    let code: string | undefined;
    let resource: Record<string, unknown> | undefined;
    let dependents: DependencyRef[] | undefined;
    try {
      const data = await resp.json();
      detail = data.detail || detail;
      code = data.code;
      resource = data.resource;
      dependents = data.dependents;
    } catch {
      // ignore parse failure
    }
    throw new ApiError(detail || `HTTP ${resp.status}`, resp.status, {
      code,
      resource,
      dependents,
    });
  }
  return resp.json() as Promise<T>;
}

export const api = {
  // Portal
  listPortalSubjects: () => request<{ subjects: SubjectItem[] }>("/api/subjects"),

  // Admin overview & audit
  getOverview: () => request<OverviewResponse>("/api/admin/overview"),
  listAuditLogs: (limit = 20) => request<{ logs: AuditLogItem[] }>(`/api/admin/audit-logs?limit=${limit}`),

  // Datasources
  listDatasources: () => request<{ datasources: DatasourceItem[] }>("/api/admin/datasources"),
  getDatasource: (name: string) =>
    request<DatasourceItem>(`/api/admin/datasources/${encodeURIComponent(name)}`),
  upsertDatasource: (payload: {
    name: string;
    dialect: DatasourceKind;
    description: string;
    config: Record<string, unknown>;
  }) =>
    request<{ saved: boolean; datasource: DatasourceItem }>("/api/admin/datasources", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  deleteDatasource: (name: string) =>
    request<{ deleted: boolean; name: string }>(
      `/api/admin/datasources/${encodeURIComponent(name)}`,
      { method: "DELETE" }
    ),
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
    id?: string;
    code?: string;
    name: string;
    description: string;
    datasource: string;
    allowed_tables: string[];
    extra_datasources?: Record<string, string[]>;
  }) =>
    request<{ saved: boolean; subject: SubjectItem }>("/api/admin/subjects", {
      method: "POST",
      body: JSON.stringify(payload),
    }),
  deleteSubject: (subjectId: string) =>
    request<{ deleted: boolean }>(
      `/api/admin/subjects/${encodeURIComponent(subjectId)}`,
      { method: "DELETE" }
    ),
  getSubjectLineage: (subjectId: string, nodeId?: string) => {
    const q = nodeId ? `?node_id=${encodeURIComponent(nodeId)}` : "";
    return request<LineageGraphResponse>(
      `/api/admin/subjects/${encodeURIComponent(subjectId)}/lineage${q}`
    );
  },

  // Datasets & SQL Trial
  listDatasets: (subjectId: string) =>
    request<{ subject_id: string; datasets: DatasetItem[] }>(
      `/api/admin/subjects/${encodeURIComponent(subjectId)}/datasets`
    ),
  upsertDataset: (
    subjectId: string,
    payload: {
      id?: string;
      code?: string;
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
      `/api/admin/subjects/${encodeURIComponent(subjectId)}/datasets`,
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
  listBoards: (subjectCode?: string) => {
    const q = subjectCode ? `?subject_code=${encodeURIComponent(subjectCode)}` : "";
    return request<{ boards: BoardItem[] }>(`/api/admin/boards${q}`);
  },
  getBoard: (subject: string, id: string) =>
    request<{ board: BoardItem; html: string }>(
      `/api/admin/subjects/${encodeURIComponent(subject)}/boards/${encodeURIComponent(id)}`
    ),
  previewBoard: (html: string) =>
    request<{ datasets: string[] }>("/api/admin/boards/preview", {
      method: "POST", body: JSON.stringify({ html }),
    }),
  saveBoard: (subject: string, payload: Omit<BoardItem, "owner_id" | "id"> & { id?: string; html: string }) =>
    request<{ board: BoardItem }>(`/api/admin/subjects/${encodeURIComponent(subject)}/boards`, {
      method: "POST", body: JSON.stringify(payload),
    }),
  deleteBoard: (subjectCode: string, boardCode: string) =>
    request<{ deleted: boolean }>(
      `/api/admin/subjects/${encodeURIComponent(subjectCode)}/boards/${encodeURIComponent(boardCode)}`,
      { method: "DELETE" }
    ),
};
