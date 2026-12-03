import { REQUEST_TIMEOUT_MS } from './constants'

export interface RuleViolation {
  rule: string
  message: string
  sequence_numbers?: number[]
  details?: Record<string, unknown>
}
export interface SequenceAnalysis { number: number; sequence: string; middle_start: number; middle_length: number }
export interface Analysis {
  valid: boolean
  prefix: string
  postfix: string
  sequences: SequenceAnalysis[]
  errors: RuleViolation[]
}
export interface ExperimentSummary { id: string; name: string; created_at: string; sequence_count: number }
export interface ExperimentDetail extends ExperimentSummary { sequences: string[]; analysis: Analysis }
export type ApiResult<T> = { ok: true; value: T } | { ok: false; status: number; errors: RuleViolation[] }

const NETWORK_ERROR: RuleViolation = { rule: 'network', message: 'Cannot reach the server' }
const TIMEOUT_ERROR: RuleViolation = {
  rule: 'timeout',
  message: `The server did not answer within ${REQUEST_TIMEOUT_MS / 1000} seconds`,
}

// The error body is not always the expected shape (for example a proxy error page).
function unexpectedResponse(status: number): RuleViolation {
  return { rule: 'unexpected_response', message: `The server answered with status ${status}` }
}

async function readErrors(response: Response): Promise<RuleViolation[]> {
  try {
    const body = await response.json()
    if (Array.isArray(body?.errors) && body.errors.length > 0) return body.errors
  } catch {
    // The body is not JSON: use the fallback below.
  }
  return [unexpectedResponse(response.status)]
}

async function request<T>(path: string, init?: RequestInit): Promise<ApiResult<T>> {
  let response: Response
  const timeout = AbortSignal.timeout(REQUEST_TIMEOUT_MS)
  const signal = init?.signal ? AbortSignal.any([init.signal, timeout]) : timeout
  try {
    response = await fetch(path, { ...init, signal })
  } catch (error) {
    // An aborted request must reach the caller, so that latestOnly can ignore it.
    if (error instanceof DOMException && error.name === 'AbortError') throw error
    if (error instanceof DOMException && error.name === 'TimeoutError') {
      return { ok: false, status: 0, errors: [TIMEOUT_ERROR] }
    }
    return { ok: false, status: 0, errors: [NETWORK_ERROR] }
  }
  if (!response.ok) return { ok: false, status: response.status, errors: await readErrors(response) }
  try {
    return { ok: true, value: (await response.json()) as T }
  } catch {
    return { ok: false, status: response.status, errors: [unexpectedResponse(response.status)] }
  }
}

function postJson<T>(path: string, body: unknown, signal?: AbortSignal): Promise<ApiResult<T>> {
  return request<T>(path, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
    signal,
  })
}

export function validateSequences(sequences: string[], signal?: AbortSignal): Promise<ApiResult<Analysis>> {
  return postJson<Analysis>('/api/validate', { sequences }, signal)
}

export function createExperiment(name: string, sequences: string[]): Promise<ApiResult<ExperimentDetail>> {
  return postJson<ExperimentDetail>('/api/experiments', { name, sequences })
}

export function listExperiments(signal?: AbortSignal): Promise<ApiResult<ExperimentSummary[]>> {
  return request<ExperimentSummary[]>('/api/experiments', { signal })
}

export function getExperiment(id: string, signal?: AbortSignal): Promise<ApiResult<ExperimentDetail>> {
  return request<ExperimentDetail>(`/api/experiments/${encodeURIComponent(id)}`, { signal })
}
