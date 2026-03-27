export interface User {
  id: string
  email: string
  full_name: string
  role: 'admin' | 'analyst' | 'viewer' | 'api_user'
  is_active: boolean
  created_at: string
  last_login_at: string | null
}

export interface TokenResponse {
  access_token: string
  refresh_token: string
  token_type: string
  expires_in: number
}

export type DatasetStatus = 'pending' | 'profiling' | 'ready' | 'error'

export interface ColumnProfile {
  dtype: 'numeric' | 'categorical' | 'datetime' | 'boolean' | 'text'
  null_count: number
  null_pct: number
  unique_count: number
  min?: number
  max?: number
  mean?: number
  median?: number
  std?: number
  top_values?: Array<{ value: string; count: number }>
}

export interface DatasetProfile {
  row_count: number
  column_count: number
  memory_mb: number
  columns: Record<string, ColumnProfile>
  correlations: Record<string, Record<string, number>>
  suggested_analyses: string[]
  duplicate_row_count: number
}

export interface Dataset {
  id: string
  name: string
  original_filename: string
  file_extension: string
  file_size_bytes: number
  status: DatasetStatus
  row_count: number | null
  column_count: number | null
  profile_json: DatasetProfile | null
  created_at: string
}

export type JobStatus = 'queued' | 'running' | 'complete' | 'failed' | 'cancelled'

export interface AnalysisJob {
  id: string
  dataset_id: string
  problem_statement: string
  status: JobStatus
  current_step: string | null
  progress_pct: number
  error_message: string | null
  started_at: string | null
  completed_at: string | null
  duration_seconds: number | null
  created_at: string
}

export type WsEvent =
  | { type: 'progress'; data: { status: string; step: string; pct: number } }
  | { type: 'complete'; data: { job_id: string; report_id: string | null } }
  | { type: 'error'; data: { message: string } }

export interface Report {
  id: string
  job_id: string
  title: string
  executive_summary: string | null
  findings_json: { findings: string[] } | null
  recommendations_json: { recommendations: string[] } | null
  is_shared: boolean
  created_at: string
}

export interface ReportDownload {
  report_id: string
  pdf_url: string | null
  html_url: string | null
  expires_at: string
}

export interface AuditLog {
  id: string
  user_id: string | null
  user_email: string | null
  action: string
  resource_type: string | null
  resource_id: string | null
  ip_address: string | null
  success: boolean
  created_at: string
}

export interface HealthService {
  name: string
  status: 'ok' | 'degraded' | 'down'
  detail?: string
}

export interface HealthResponse {
  status: string
  version: string
  environment: string
  services: HealthService[]
}
