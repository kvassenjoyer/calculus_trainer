export type Mode = "theory";

export interface SourceRef {
  file: string;
  page?: number;
  quote?: string;
}

export interface Task {
  id: number;
  mode: Mode;
  domain: string;
  title: string;
  prompt: string;
  source_file?: string;
  source_page?: number;
  source_id?: number;
  is_generated?: number;
  metadata?: Record<string, unknown>;
}

export interface Evaluation {
  score: number;
  strengths: string[];
  weaknesses: string[];
  reference_answer: string;
  source_refs: SourceRef[];
  raw_response?: string;
  unstructured?: boolean;
}

export interface TestQuestion {
  domain: string;
  question: string;
  options: { id: string; text: string }[];
  correct_option_id: string;
  explanation: string;
  source_refs: SourceRef[];
}

export interface IndexProgress {
  running: boolean;
  phase: string;
  message: string;
  percent: number;
  current_file?: string | null;
  current_page: number;
  total_pages: number;
  processed_pages: number;
  sources_total: number;
  sources_done: number;
  chunks: number;
  tasks: number;
  error?: string | null;
  started_at?: string | null;
  finished_at?: string | null;
}

export interface IndexStatus {
  indexed: boolean;
  sources: number;
  chunks: number;
  tasks: number;
  progress?: IndexProgress;
}

export interface IndexFile {
  file_name: string;
  kind: string;
  size: number;
  indexed: boolean;
  page_count?: number | null;
  chunks: number;
}

export async function api<T>(path: string, options: RequestInit = {}): Promise<T> {
  const headers = new Headers(options.headers);
  headers.set("Content-Type", "application/json");
  const response = await fetch(path, {
    ...options,
    headers
  });
  if (!response.ok) {
    const payload = await response.json().catch(() => ({}));
    throw new Error(payload.detail || "Произошла ошибка запроса");
  }
  return response.json() as Promise<T>;
}

export const getIndexStatus = () => api<IndexStatus>("/api/index/status");
export const rebuildIndex = () => api<IndexStatus>("/api/index/rebuild", { method: "POST" });
export const getIndexFiles = () => api<IndexFile[]>("/api/index/files");
export const rebuildIndexFile = (fileName: string) =>
  api<IndexStatus & { reindexed_file: string; file_chunks: number; file_tasks: number }>(
    `/api/index/rebuild-file?file_name=${encodeURIComponent(fileName)}`,
    { method: "POST" }
  );
export const getDomains = () => api<{ domain: string; tasks: number }[]>("/api/domains");
export const getTasks = (mode: Mode, domain?: string) =>
  api<Task[]>(`/api/tasks?mode=${mode}${domain ? `&domain=${encodeURIComponent(domain)}` : ""}`);
export const generateTask = (mode: Mode, domain: string, base_task_id?: number, base_prompt?: string) =>
  api<Task>("/api/tasks/generate", { method: "POST", body: JSON.stringify({ mode, domain, base_task_id, base_prompt }) });
export const evaluateAnswer = (payload: { mode: Mode; task_id?: number; domain: string; prompt: string; user_answer: string }) =>
  api<Evaluation>("/api/assistant/evaluate", { method: "POST", body: JSON.stringify(payload) });
export const generateTests = (domain: string, difficulty: string, count: number) =>
  api<{ questions: TestQuestion[] }>("/api/tests/generate", { method: "POST", body: JSON.stringify({ domain, difficulty, count }) });
export const startInterview = (domain: string) =>
  api<{ id: number; domain: string; history: InterviewItem[]; current_question: string }>("/api/interview/start", {
    method: "POST",
    body: JSON.stringify({ domain })
  });
export const answerInterview = (interview_id: number, user_answer: string) =>
  api<{ id: number; history: InterviewItem[]; current_question: string; step: Evaluation & { next_question: string; next_strategy: string } }>(
    "/api/interview/answer",
    { method: "POST", body: JSON.stringify({ interview_id, user_answer }) }
  );
export const finishInterview = (id: number) =>
  api<{ id: number; report: Record<string, unknown> }>(`/api/interview/${id}/finish`, { method: "POST" });
export const getHistory = () => api<HistoryItem[]>("/api/history");
export const clearHistory = () =>
  api<{ cleared: boolean; attempts: number; interviews: number; generations: number }>("/api/history", { method: "DELETE" });

export interface InterviewItem {
  role: "assistant" | "user";
  question?: string;
  answer?: string;
  score?: number;
  strengths?: string[];
  weaknesses?: string[];
  reference_answer?: string;
  next_question?: string;
  next_strategy?: string;
  source_refs?: SourceRef[];
}

export interface HistoryItem {
  id: number;
  mode: string;
  domain?: string;
  prompt: string;
  user_answer: string;
  score?: number;
  result?: Evaluation;
  created_at: string;
}
