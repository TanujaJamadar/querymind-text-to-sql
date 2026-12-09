const API_BASE_URL = 'http://localhost:8000'

export interface QueryResponse {
  status?: string
  generated_sql?: string
  parameters?: Record<string, unknown>
  validation?: {
    valid?: boolean
    message?: string
    [key: string]: unknown
  } | boolean
  results?: Record<string, unknown>[]
  columns?: string[]
  row_count?: number
  detail?: string
  message?: string
  analysis?: Record<string, unknown>
}

export interface ClarificationQuestion {
  type: string
  question: string
  required: boolean
  options: string[]
}

export interface StartConversationResponse {
  session_id: string
  clarification?: {
    needs_clarification: boolean
    questions: ClarificationQuestion[]
  }
  analysis?: Record<string, unknown>
  conversation?: Record<string, unknown>
  execution?: QueryResponse | null
}

export interface AnswerResponse {
  accepted: boolean
  status: string
  original_question: string
  analysis?: Record<string, unknown>
  pending_questions?: ClarificationQuestion[]
  execution?: QueryResponse
  detail?: string
}

async function post<T>(path: string, body: Record<string, unknown>): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })

  const data = await response.json()

  if (!response.ok) {
    throw new Error(data.detail || data.message || 'Request failed')
  }

  return data as T
}

export function startConversation(
  question: string,
): Promise<StartConversationResponse> {
  return post('/query', { question })
}

export async function executeQuery(question: string): Promise<QueryResponse> {
  const data = await post<Record<string, unknown>>('/query/execute', { question })
  const execution = (data.execution ?? data) as QueryResponse

  return {
    ...execution,
    status: execution.status ?? data.status as string | undefined,
    analysis: data.analysis as Record<string, unknown> | undefined,
  }
}

export function submitClarification(
  sessionId: string,
  answer: string,
): Promise<AnswerResponse> {
  return post(`/conversation/${sessionId}/answer`, { answer })
}

export async function submitFollowUp(
  sessionId: string,
  question: string,
): Promise<{
  status: string
  session_id: string
  analysis: Record<string, unknown>
  execution: QueryResponse
}> {
  return post(`/conversation/${sessionId}/follow-up`, { question })
}
