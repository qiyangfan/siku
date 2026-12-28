export type ApiError = {
  code: string;
  message: string;
};

/** 后端稳定错误码与前端合成码的单点字面量；消费方禁止裸字符串比对。 */
export const ApiErrorCode = {
  /** 前端合成码：网络层失败（非后端响应） */
  connectionError: "connection_error",
  /** 后端兜底码：未映射的 HTTP 错误 */
  httpError: "http_error",
  /** 读取面 404：图谱产物缺失 */
  graphMissing: "graph_missing",
  /** 构建面 409：wiki 生成前置校验发现图谱产物缺失 */
  graphArtifactsMissing: "graph_artifacts_missing",
  /** 读取面 404：wiki 尚未生成 */
  wikiMissing: "wiki_missing",
  /** 设置面 503：配置文件对模型供给无效 */
  invalidConfigFile: "invalid_config_file",
} as const;

export function isApiError(error: unknown): error is ApiError {
  return (
    typeof error === "object" &&
    error !== null &&
    "code" in error &&
    typeof error.code === "string" &&
    "message" in error &&
    typeof error.message === "string"
  );
}

export function connectionFallback(caught: unknown): string {
  return isApiError(caught)
    ? caught.message
    : "无法连接本地服务，请确认 siku serve --with-ui 正在运行。";
}

/** HTTP 错误载体：保留稳定 code 字段，同时满足 Error 抛出约定。 */
class ApiHttpError extends Error implements ApiError {
  readonly code: string;

  constructor(code: string, message: string) {
    super(message);
    this.name = "ApiError";
    this.code = code;
  }
}

type AskCitation = {
  citation_id: string;
  source_name: string;
  note_path: string;
  anchor: string;
  chunk_id: string;
  source_hash: string;
  text: string;
};

export type AskResponse = {
  request_id: string;
  question: string;
  answer: string;
  insufficient_evidence: boolean;
  citations: AskCitation[];
  retrieval: {
    top_k: number;
    candidate_k: number;
    result_count: number;
  };
  model: string;
};

export type HealthResponse = {
  status: string;
  version: string;
};

export type ChannelName = "llm" | "embedding" | "rerank";

export type ChannelSettingsView = {
  base_url: string | null;
  model: string | null;
  api_key_env: string | null;
  // 仅 LLM 通道有值（openai-chat / anthropic / openai-responses）；其余通道恒 null
  protocol: string | null;
  api_key_set: boolean;
  env_overrides: string[];
};

export type AskReadiness = {
  ready: boolean;
  // 稳定机器 token（如 "llm.api_key"），中文话术由界面生成
  missing: string[];
  // 跨层合并后取值非法的稳定 token；保存覆盖不了，话术由界面生成。
  invalid?: string[];
};

/**
 * 就绪字段缺失或形状非法时按「不可得」处理（返回 null）：不置灰，避免展示空指引。
 * 解析层唯一入口：App 门控与空态提示都经此归一，禁止各组件手写宽严不一的校验。
 * 严校验 `!ready && missing.length === 0` 视为自相矛盾拒收；
 * invalid 非必需：形状合法才保留，供界面区分「缺失」与「无效」话术。
 */
export function normalizeReadiness(value: unknown): AskReadiness | null {
  if (typeof value !== "object" || value === null) {
    return null;
  }
  const candidate = value as Partial<AskReadiness>;
  if (
    typeof candidate.ready !== "boolean" ||
    !Array.isArray(candidate.missing)
  ) {
    return null;
  }
  if (!candidate.ready && candidate.missing.length === 0) {
    return null;
  }
  // invalid 非必需：形状合法才保留，供界面区分「缺失」与「无效」话术
  const invalid = Array.isArray(candidate.invalid)
    ? candidate.invalid
    : undefined;
  return invalid === undefined
    ? { ready: candidate.ready, missing: candidate.missing }
    : { ready: candidate.ready, missing: candidate.missing, invalid };
}

// LLM 通道厂商环境变量回退的端点描述（不含凭证明文）；旧内核缺失该字段时按无回退处理
type LlmEnvFallback = {
  vendor: string;
  base_url: string;
  model: string;
  api_key_env: string;
};

export type SettingsResponse = {
  config_path: string;
  llm: ChannelSettingsView;
  embedding: ChannelSettingsView;
  rerank: ChannelSettingsView;
  ask_readiness: AskReadiness;
  llm_env_fallback: LlmEnvFallback | null;
};

export type SettingsWriteResponse = SettingsResponse & {
  warnings: string[];
  /** 保存前本机配置文件不可解析，已以空配置为基底原子覆盖（坏文件自救告知）。
   *  契约里该字段带 `default: false` 且不入 `required`，故按可选建模。 */
  invalid_config_file_overwritten?: boolean;
};

export type ChannelSettingsPayload = {
  base_url?: string | null;
  model?: string | null;
  api_key?: string | null;
  api_key_env?: string | null;
  protocol?: string | null;
};

export type SettingsUpdatePayload = {
  llm?: ChannelSettingsPayload;
  embedding?: ChannelSettingsPayload;
  rerank?: ChannelSettingsPayload;
};

export type SettingsTestPayload = {
  channel: ChannelName;
} & ChannelSettingsPayload;

export type SettingsTestResponse = {
  ok: boolean;
  channel: string;
  latency_ms: number;
};

export type LibraryIngestStatus =
  | "ingested"
  | "stale"
  | "pending"
  | "ignored"
  | "missing"
  | "superseded"
  | "removing";

export type LibraryIndexStatus = "indexed" | "stale" | "missing";

export type LibrarySource = {
  name: string;
  path: string;
  source_hash: string;
  /** 真实库域来源身份（服务端给出）；无法推导时为 null */
  source_id: string | null;
  /** 服务端判定：仅无同步登记引用的手动来源可单项移除；不从路径推断 */
  removable: boolean;
  ingest_status: LibraryIngestStatus;
  index_status: LibraryIndexStatus;
  origin_path: string | null;
};

export type LibraryResponse = {
  sources: LibrarySource[];
};

export type LibraryJobItemStatus =
  "created" | "updated" | "skipped" | "ignored" | "failed" | "removed";

type LibraryJobItem = {
  name: string;
  path: string;
  status: LibraryJobItemStatus;
  detail: string | null;
};

export type LibraryJobKind = "ingest" | "rebuild" | "scan" | "purge" | "remove";

type LibraryJobState = "running" | "succeeded" | "failed" | "cancelled";

type LibraryJobPhase = "scanning" | "ingesting" | "purging" | "indexing";

export type LibraryJob = {
  job_id: string;
  kind: LibraryJobKind;
  state: LibraryJobState;
  phase: LibraryJobPhase;
  total: number;
  done: number;
  failed: number;
  current: string | null;
  items: LibraryJobItem[];
  error: string | null;
  // 图谱自动刷新结果通知；旧服务端可能缺失
  notice?: string | null;
};

export type LibrarySyncSource = {
  id: string;
  path: string;
  enabled: boolean;
  created_at: string;
  last_scan_at: string | null;
};

export type LibrarySyncSources = {
  sources: LibrarySyncSource[];
};

export type NoteSummary = {
  source_id: string;
  source_name: string;
  note_path: string;
  source_hash: string;
  extractor: string;
};

export type NotesPage = {
  notes: NoteSummary[];
  total: number;
  page: number;
  page_size: number;
};

export type NoteDetail = NoteSummary & {
  anchors: string[];
  content: string;
};

export type GraphStats = {
  nodes: number;
  edges: number;
  communities: number;
  types: Record<string, number>;
};

export type GraphNode = {
  entity_id: string;
  name: string;
  type: string;
  degree: number;
  community_id: number | null;
};

export type GraphEdge = {
  source: string;
  target: string;
  type: string;
};

export type GraphSubgraph = {
  nodes: GraphNode[];
  edges: GraphEdge[];
  truncated: boolean;
  total_nodes: number;
  total_edges: number;
};

export type GraphSearchResult = GraphSubgraph & {
  query: string;
  limit: number;
};

type GraphExtractorInfo = {
  id: string;
  model: string;
  prompt_version: string;
};

// 与 POST /api/graph 响应（siku graph --json）同构的构建体检报告
export type GraphBuildResponse = {
  chunks: number;
  nodes: number;
  edges: number;
  communities: number;
  ambiguous_entities: number;
  cache_hits: number;
  llm_calls: number;
  warnings: string[];
  empty_corpus: boolean;
  extractor: GraphExtractorInfo;
};

// 与 POST /api/wiki 响应（siku wiki --json）同构的生成统计
export type WikiGenerateResponse = {
  entries: number;
  cache_hits: number;
  llm_calls: number;
  empty_graph: boolean;
};

type WikiEntrySummary = {
  community_id: number;
  title: string;
  generated_at: string;
};

export type WikiEntries = {
  entries: WikiEntrySummary[];
};

export type WikiEntryDetail = {
  community_id: number;
  title: string;
  content: string;
  generated_at: string;
};

/** 全部请求函数共用的 fetch + 错误归一中间层；禁止各函数重复 fetch/parse 模板。 */
async function request<T>(path: string, init?: RequestInit): Promise<T> {
  return parseResponse<T>(await fetch(path, init));
}

/** JSON 请求形态：payload 缺省时不带 Content-Type 与 body（与既有契约一致）。 */
function jsonRequest<T>(
  path: string,
  method: "POST" | "PUT" | "DELETE",
  payload?: unknown,
): Promise<T> {
  const init: RequestInit =
    payload === undefined
      ? { method }
      : {
          method,
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload),
        };
  return request<T>(path, init);
}

async function parseResponse<T>(response: Response): Promise<T> {
  // 非 JSON 响应体（代理 502 HTML 等）不得让语法错误冒泡成「无法连接」：
  // 解析失败时按错误状态回退稳定错误体
  let payload: unknown;
  try {
    payload = await response.json();
  } catch {
    payload = null;
  }
  if (!response.ok) {
    const error =
      typeof payload === "object" && payload !== null ? payload : {};
    throw new ApiHttpError(
      "code" in error && typeof error.code === "string"
        ? error.code
        : ApiErrorCode.httpError,
      "message" in error && typeof error.message === "string"
        ? error.message
        : "请求失败，请稍后重试。",
    );
  }
  return payload as T;
}

const HEALTH_REQUEST_TIMEOUT_MS = 3_000;

export async function checkHealth(): Promise<HealthResponse> {
  const controller = new AbortController();
  const timeoutId = setTimeout(
    () => controller.abort(),
    HEALTH_REQUEST_TIMEOUT_MS,
  );
  try {
    return await request<HealthResponse>("/api/health", {
      signal: controller.signal,
    });
  } finally {
    clearTimeout(timeoutId);
  }
}

export async function askQuestion(question: string): Promise<AskResponse> {
  return jsonRequest<AskResponse>("/api/ask", "POST", { question });
}

export async function getSettings(): Promise<SettingsResponse> {
  return request<SettingsResponse>("/api/settings");
}

export async function updateSettings(
  update: SettingsUpdatePayload,
): Promise<SettingsWriteResponse> {
  return jsonRequest<SettingsWriteResponse>("/api/settings", "PUT", update);
}

export async function testChannel(
  payload: SettingsTestPayload,
): Promise<SettingsTestResponse> {
  return jsonRequest<SettingsTestResponse>(
    "/api/settings/test",
    "POST",
    payload,
  );
}

export async function getLibrary(): Promise<LibraryResponse> {
  return request<LibraryResponse>("/api/library");
}

export async function ingestFiles(files: File[]): Promise<LibraryJob> {
  const body = new FormData();
  for (const file of files) {
    body.append("files", file, file.name);
  }
  return request<LibraryJob>("/api/library/ingest", { method: "POST", body });
}

export async function getLibraryJob(jobId: string): Promise<LibraryJob> {
  return request<LibraryJob>(`/api/library/jobs/${encodeURIComponent(jobId)}`);
}

export async function cancelLibraryJob(jobId: string): Promise<LibraryJob> {
  return request<LibraryJob>(
    `/api/library/jobs/${encodeURIComponent(jobId)}/cancel`,
    { method: "POST" },
  );
}

export async function rebuildIndex(): Promise<LibraryJob> {
  return jsonRequest<LibraryJob>("/api/library/rebuild", "POST", {
    confirm: true,
  });
}

export async function getLibrarySources(): Promise<LibrarySyncSources> {
  return request<LibrarySyncSources>("/api/library/sources");
}

export async function addLibrarySource(
  path: string,
  enabled: boolean,
): Promise<LibrarySyncSource> {
  return jsonRequest<LibrarySyncSource>("/api/library/sources", "POST", {
    path,
    enabled,
  });
}

export async function setLibrarySourceEnabled(
  sourceId: string,
  enabled: boolean,
): Promise<LibrarySyncSource> {
  return jsonRequest<LibrarySyncSource>(
    `/api/library/sources/${encodeURIComponent(sourceId)}`,
    "PUT",
    { enabled },
  );
}

export async function removeLibrarySource(
  sourceId: string,
): Promise<{ removed: boolean }> {
  return request<{ removed: boolean }>(
    `/api/library/sources/${encodeURIComponent(sourceId)}`,
    { method: "DELETE" },
  );
}

export async function scanLibrarySources(full: boolean): Promise<LibraryJob> {
  return jsonRequest<LibraryJob>("/api/library/scan", "POST", { full });
}

export type LibraryScanSettings = {
  interval_secs: number;
  // 图谱自动刷新开关（缺省关闭：内容变更后增量维护已构建的图谱）
  graph_auto_refresh: boolean;
};

export type LibraryScanSettingsUpdate = {
  interval_secs?: number;
  graph_auto_refresh?: boolean;
};

export async function getScanSettings(): Promise<LibraryScanSettings> {
  return request<LibraryScanSettings>("/api/library/scan-settings");
}

export async function updateScanSettings(
  update: LibraryScanSettingsUpdate,
): Promise<LibraryScanSettings> {
  return jsonRequest<LibraryScanSettings>(
    "/api/library/scan-settings",
    "PUT",
    update,
  );
}

export async function purgeLibrary(): Promise<LibraryJob> {
  return jsonRequest<LibraryJob>("/api/library/purge", "POST", {
    confirm: true,
  });
}

// 单来源确认移除：服务端先行资格判定，进度沿既有 LibraryJobs 契约轮询
export async function removeLibraryDocument(
  sourceId: string,
): Promise<LibraryJob> {
  return jsonRequest<LibraryJob>("/api/library/remove", "POST", {
    source_id: sourceId,
    confirm: true,
  });
}

export async function getNotes(
  page: number,
  pageSize: number,
): Promise<NotesPage> {
  const params = new URLSearchParams({
    page: String(page),
    page_size: String(pageSize),
  });
  return request<NotesPage>(`/api/notes?${params.toString()}`);
}

export async function getNote(sourceId: string): Promise<NoteDetail> {
  return request<NoteDetail>(`/api/notes/${encodeURIComponent(sourceId)}`);
}

export async function getGraphStats(): Promise<GraphStats> {
  return request<GraphStats>("/api/graph/stats");
}

// 走服务端默认幂等缓存路径（等价 `siku graph` 默认行为），不暴露 rebuild/目录覆写
export async function buildGraph(): Promise<GraphBuildResponse> {
  return jsonRequest<GraphBuildResponse>("/api/graph", "POST", {});
}

export async function getGraphOverview(limit: number): Promise<GraphSubgraph> {
  const params = new URLSearchParams({ limit: String(limit) });
  return request<GraphSubgraph>(`/api/graph/overview?${params.toString()}`);
}

export async function searchGraphEntities(
  query: string,
  limit: number,
): Promise<GraphSearchResult> {
  const params = new URLSearchParams({ q: query, limit: String(limit) });
  return request<GraphSearchResult>(`/api/graph/search?${params.toString()}`);
}

export async function getGraphNeighbors(
  entityId: string,
  limit: number,
  depth: number,
): Promise<GraphSubgraph> {
  const params = new URLSearchParams({
    limit: String(limit),
    depth: String(depth),
  });
  return request<GraphSubgraph>(
    `/api/graph/neighbors/${encodeURIComponent(entityId)}?${params.toString()}`,
  );
}

export async function getWikiEntries(): Promise<WikiEntries> {
  return request<WikiEntries>("/api/wiki/entries");
}

export async function getWikiEntry(
  communityId: number,
): Promise<WikiEntryDetail> {
  return request<WikiEntryDetail>(`/api/wiki/entries/${communityId}`);
}

// 全量幂等生成（等价 `siku wiki`），图谱产物缺失时后端返回 graph_artifacts_missing
export async function generateWiki(): Promise<WikiGenerateResponse> {
  return jsonRequest<WikiGenerateResponse>("/api/wiki", "POST", {});
}
