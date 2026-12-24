import { API_BASE_URL, API_PREFIX } from '@/constants'
import { ISearchFilters, ISearchResponse } from '@/types'

/**
 * Basic fetch wrapper for API calls.
 */
export async function searchPapers(filters: ISearchFilters): Promise<ISearchResponse> {
  const params = new URLSearchParams({
    query: filters.query,
  })

  if (filters.source) params.append('source', filters.source)
  if (filters.limit) params.append('limit', filters.limit.toString())

  const url = `${API_BASE_URL}${API_PREFIX}/research/search?${params.toString()}`
  
  const response = await fetch(url, {
    headers: {
      'Content-Type': 'application/json',
    },
  })

  if (!response.ok) {
    const errorData = await response.json().catch(() => null)
    if (response.status === 405 && !errorData) {
      throw new Error(
        'API error: 405 — Backend route not reached. On Vercel, leave Root Directory blank so root vercel.json deploys the FastAPI backend (do not set it to frontend/), or set VITE_API_BASE_URL to your backend URL.'
      )
    }
    throw new Error(errorData?.detail || `API error: ${response.status}`)
  }

  return response.json()
}

export async function fetchCorrelationGraph(query: string): Promise<any> {
  const params = new URLSearchParams({ query, limit: '30' })
  const url = `${API_BASE_URL}${API_PREFIX}/correlation/graph?${params.toString()}`
  
  const response = await fetch(url, {
    headers: { 'Content-Type': 'application/json' },
  })

  if (!response.ok) {
    const errorData = await response.json().catch(() => null)
    if (response.status === 405 && !errorData) {
      throw new Error(
        'API error: 405 — Backend route not reached. On Vercel, leave Root Directory blank so root vercel.json deploys the FastAPI backend (do not set it to frontend/), or set VITE_API_BASE_URL to your backend URL.'
      )
    }
    throw new Error(errorData?.detail || `API error: ${response.status}`)
  }
  return response.json()
}

export async function startWorkflow(
  query: string,
  options?: { domainB?: string; autoDiscover?: boolean }
): Promise<{ run_id: string }> {
  const url = `${API_BASE_URL}${API_PREFIX}/workflow/run`
  const payload: Record<string, any> = {
    query,
    auto_discover: options?.autoDiscover ?? true,
  }
  if (options?.domainB?.trim()) {
    payload.domain_b = options.domainB.trim()
  }
  const response = await fetch(url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })
  if (!response.ok) {
    const errorData = await response.json().catch(() => null)
    throw new Error(errorData?.detail || `API error: ${response.status}`)
  }
  return response.json()
}

export async function exploreTopicStream(
  topic: string,
  extras: { maxResults?: number; maxYear?: number | null; llmProvider?: string; llmApiKey?: string },
  onStep: (step: any) => void
): Promise<any> {
  const url = `${API_BASE_URL}${API_PREFIX}/correlation/explore/stream`
  const response = await fetch(url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      topic,
      max_results: extras?.maxResults ?? 0,
      max_year: extras?.maxYear || null,
      llm_provider: extras?.llmProvider || null,
      llm_api_key: extras?.llmApiKey || null,
    }),
  })
  if (!response.ok || !response.body) {
    // Graceful fallback to non-streaming endpoint if proxy blocks SSE
    return exploreTopic(topic, extras)
  }

  const reader = response.body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''
  let finalResult: any = null

  while (true) {
    const { value, done } = await reader.read()
    if (done) break
    buffer += decoder.decode(value, { stream: true })
    const blocks = buffer.split('\n\n')
    buffer = blocks.pop() || ''

    for (const block of blocks) {
      let eventType = 'message'
      let dataStr = ''
      for (const line of block.split('\n')) {
        if (line.startsWith('event:')) eventType = line.slice(6).trim()
        else if (line.startsWith('data:')) dataStr += line.slice(5).trim()
      }
      if (!dataStr) continue
      const parsed = JSON.parse(dataStr)
      if (eventType === 'step') {
        onStep(parsed)
      } else if (eventType === 'result') {
        finalResult = parsed
      } else if (eventType === 'error') {
        throw new Error(parsed.detail || 'Discovery failed')
      }
    }
  }

  if (!finalResult) {
    throw new Error('Discovery stream closed before returning results.')
  }
  return finalResult
}

export async function exploreTopic(
  topic: string,
  extras?: { maxResults?: number; maxYear?: number | null; llmProvider?: string; llmApiKey?: string }
): Promise<any> {
  const url = `${API_BASE_URL}${API_PREFIX}/correlation/explore`
  const response = await fetch(url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      topic,
      max_results: extras?.maxResults ?? 0,
      max_year: extras?.maxYear || null,
      llm_provider: extras?.llmProvider || null,
      llm_api_key: extras?.llmApiKey || null,
    }),
  })
  if (!response.ok) {
    const errorData = await response.json().catch(() => null)
    if (response.status === 405 && !errorData) {
      throw new Error(
        'API error: 405 — Backend route not reached. On Vercel, leave Root Directory blank so root vercel.json deploys the FastAPI backend (do not set it to frontend/), or set VITE_API_BASE_URL to your backend URL.'
      )
    }
    throw new Error(errorData?.detail || `API error: ${response.status}`)
  }
  return response.json()
}

export async function discoverCrossDomain(
  query: string,
  domainB?: string,
  autoDiscover: boolean = true,
  extras?: { maxYear?: number | null; llmProvider?: string; llmApiKey?: string }
): Promise<any> {
  const url = `${API_BASE_URL}${API_PREFIX}/correlation/cross-domain`
  const response = await fetch(url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      query,
      domain_b: domainB?.trim() || null,
      auto_discover: autoDiscover,
      max_year: extras?.maxYear || null,
      llm_provider: extras?.llmProvider || null,
      llm_api_key: extras?.llmApiKey || null,
    }),
  })
  if (!response.ok) {
    const errorData = await response.json().catch(() => null)
    if (response.status === 405 && !errorData) {
      throw new Error(
        'API error: 405 — Backend route not reached. On Vercel, leave Root Directory blank so root vercel.json deploys the FastAPI backend (do not set it to frontend/), or set VITE_API_BASE_URL to your backend URL.'
      )
    }
    throw new Error(errorData?.detail || `API error: ${response.status}`)
  }
  return response.json()
}

export async function searchDatasets(query: string, limit: number = 12): Promise<any> {
  const params = new URLSearchParams({ query, limit: String(limit) })
  const response = await fetch(`${API_BASE_URL}${API_PREFIX}/research/datasets?${params.toString()}`)
  if (!response.ok) throw new Error(`API error: ${response.status}`)
  return response.json()
}

export async function searchRepositories(query: string, limit: number = 12): Promise<any> {
  const params = new URLSearchParams({ query, limit: String(limit) })
  const response = await fetch(`${API_BASE_URL}${API_PREFIX}/research/repositories?${params.toString()}`)
  if (!response.ok) throw new Error(`API error: ${response.status}`)
  return response.json()
}

export async function getWorkflowStatus(runId: string): Promise<any> {
  const url = `${API_BASE_URL}${API_PREFIX}/workflow/status/${runId}`
  const response = await fetch(url, {
    headers: { 'Content-Type': 'application/json' },
  })
  if (!response.ok) throw new Error(`API error: ${response.status}`)
  return response.json()
}

export async function generateWorkspace(runId: string): Promise<{ workspace_id: string }> {
  const url = `${API_BASE_URL}${API_PREFIX}/workspace/generate`
  const response = await fetch(url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ run_id: runId }),
  })
  if (!response.ok) throw new Error(`API error: ${response.status}`)
  return response.json()
}

export async function getWorkspace(workspaceId: string): Promise<any> {
  const url = `${API_BASE_URL}${API_PREFIX}/workspace/${workspaceId}`
  const response = await fetch(url, {
    headers: { 'Content-Type': 'application/json' },
  })
  if (!response.ok) throw new Error(`API error: ${response.status}`)
  return response.json()
}

export async function exportWorkspace(workspaceId: string, format: string): Promise<{ content: string }> {
  const url = `${API_BASE_URL}${API_PREFIX}/workspace/export`
  const response = await fetch(url, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ workspace_id: workspaceId, format }),
  })
  if (!response.ok) throw new Error(`API error: ${response.status}`)
  return response.json()
}

export interface RediscoveryResult {
  case: { id: string; topic: string; cutoff_year: number; breakthrough: string; breakthrough_year: number }
  passed: boolean
  rank: number | null
  matched_field: string | null
  top_fields: string[]
  evidence: Array<{ title: string; year: number; url: string }>
  future_terms: string[]
  chance_of_passing_randomly: number
  agent_basis: Record<string, 'llm' | 'rules'>
}

export async function runRediscovery(caseId: string, llm?: { provider: string; key: string }): Promise<RediscoveryResult> {
  const response = await fetch(`${API_BASE_URL}${API_PREFIX}/correlation/rediscovery`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ case_id: caseId, llm_provider: llm?.provider ?? 'none', llm_api_key: llm?.key ?? null }),
  })
  if (!response.ok) {
    const errorData = await response.json().catch(() => null)
    throw new Error(errorData?.detail || `The server answered with error ${response.status}.`)
  }
  return response.json()
}
