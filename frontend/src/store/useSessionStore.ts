import { create } from 'zustand'

export interface SavedDiscoverySummary {
  id: string
  timestamp: string
  query: string
  domainA: string
  domainB: string
  maxYear: number | null
  opportunityScore: number
  maturityStage: string
  verdict: string
}

interface SettingsPersisted {
  llmProvider: 'none' | 'gemini' | 'openai'
  llmApiKey: string
  defaultMaxYear: number | null
}

const SETTINGS_KEY = 'invenio_settings_v1'
const HISTORY_KEY = 'invenio_saved_sessions_v1'

function loadSettings(): SettingsPersisted {
  try {
    const raw = localStorage.getItem(SETTINGS_KEY)
    if (raw) {
      const p = JSON.parse(raw)
      return {
        llmProvider: p.llmProvider || 'none',
        llmApiKey: p.llmApiKey || '',
        defaultMaxYear: p.defaultMaxYear ? Number(p.defaultMaxYear) : null,
      }
    }
  } catch {
    // ignore storage errors
  }
  return { llmProvider: 'none', llmApiKey: '', defaultMaxYear: null }
}

function loadHistory(): SavedDiscoverySummary[] {
  try {
    const raw = localStorage.getItem(HISTORY_KEY)
    if (raw) return JSON.parse(raw)
  } catch {
    // ignore
  }
  return []
}

function saveHistory(items: SavedDiscoverySummary[]) {
  try {
    localStorage.setItem(HISTORY_KEY, JSON.stringify(items.slice(0, 12)))
  } catch {
    // ignore
  }
}

interface SessionState {
  activeSessionId: string | null
  query: string
  domainB: string
  autoDiscover: boolean
  maxYear: number | null
  llmProvider: 'none' | 'gemini' | 'openai'
  llmApiKey: string
  savedSessions: SavedDiscoverySummary[]
  packages: {
    researchPackage: any
    correlationPackage: any
    evidencePackage: any
    hypothesisPackage: any
    reportPackage: any
    crossDomainPackage?: any
  } | null
  activeInspectorNode: any | null
  plannerStatus: Record<string, string>
  errorMessage: string | null
  setInspectorNode: (node: any) => void
  setPlannerStatus: (status: Record<string, string>) => void
  syncRunNodes: (nodes?: Array<{ type: string; label: string; status: string }>) => void
  updateSettings: (next: Partial<SettingsPersisted>) => void
  clearHistory: () => void
  hydrateFromRun: (runId: string) => Promise<void>
  loadSession: (
    newQuery?: string,
    options?: { domainB?: string; autoDiscover?: boolean; maxYear?: number | null }
  ) => Promise<void>
}

const DEFAULT_PLANNER_STATUS: Record<string, string> = {
  DomainScout: 'QUEUED',
  Research: 'QUEUED',
  AnalogyEngine: 'QUEUED',
  Evidence: 'QUEUED',
  Hypothesis: 'QUEUED',
  SkepticCritic: 'QUEUED',
}

const initialSettings = loadSettings()

export const useSessionStore = create<SessionState>((set, get) => ({
  activeSessionId: null,
  query: '',
  domainB: '',
  autoDiscover: true,
  maxYear: initialSettings.defaultMaxYear,
  llmProvider: initialSettings.llmProvider,
  llmApiKey: initialSettings.llmApiKey,
  savedSessions: loadHistory(),
  packages: null,
  activeInspectorNode: null,
  plannerStatus: { ...DEFAULT_PLANNER_STATUS },
  errorMessage: null,

  setInspectorNode: (node) => set({ activeInspectorNode: node }),

  setPlannerStatus: (status) => set({ plannerStatus: status }),

  updateSettings: (next) => {
    const merged: SettingsPersisted = {
      llmProvider: next.llmProvider ?? get().llmProvider,
      llmApiKey: next.llmApiKey ?? get().llmApiKey,
      defaultMaxYear: next.defaultMaxYear !== undefined ? next.defaultMaxYear : get().maxYear,
    }
    try {
      localStorage.setItem(SETTINGS_KEY, JSON.stringify(merged))
    } catch {
      // ignore
    }
    set({
      llmProvider: merged.llmProvider,
      llmApiKey: merged.llmApiKey,
      maxYear: merged.defaultMaxYear,
    })
  },

  clearHistory: () => {
    try {
      localStorage.removeItem(HISTORY_KEY)
    } catch {
      // ignore
    }
    set({ savedSessions: [] })
  },

  syncRunNodes: (nodes) => {
    if (!nodes || !nodes.length) return
    const next: Record<string, string> = {}
    for (const n of nodes) {
      const label = n.label.replace(' Agent', '').replace(' Server', '')
      next[label] = n.status.toUpperCase()
    }
    set({ plannerStatus: next })
  },

  hydrateFromRun: async (runId: string) => {
    try {
      const { generateWorkspace, getWorkspace } = await import('../lib/api')
      const { workspace_id } = await generateWorkspace(runId)
      const data = await getWorkspace(workspace_id)
      const ws = data.workspace
      const sections = ws.sections || []
      const markdown = sections
        .map((s: any) => {
          const insightBlock = (s.insights || [])
            .map(
              (ins: any) =>
                `### ${ins.title} (${Math.round((ins.confidence || 0) * 100)}%)\n\n${ins.description}\n\n> ${ins.reasoning}`
            )
            .join('\n\n')
          return `## ${s.title}\n\n${s.content}${insightBlock ? `\n\n${insightBlock}` : ''}`
        })
        .join('\n\n')

      const cd = ws.cross_domain_data || {}
      set({
        activeSessionId: runId,
        query: ws.query,
        packages: {
          reportPackage: {
            markdown_content: `# ${cd.domain_a ? `${cd.domain_a} × ${cd.domain_b}` : ws.query}\n\n${markdown}`,
          },
          researchPackage: { papers: ws.raw_papers || [] },
          correlationPackage: { knowledge_graph: ws.graph_data || { nodes: [], edges: [] } },
          evidencePackage: ws.evidence_data || {},
          hypothesisPackage: { hypotheses: cd.opportunities || [] },
          crossDomainPackage: cd,
        },
      })
    } catch (e) {
      console.error('Failed to hydrate workspace from run', e)
    }
  },

  loadSession: async (newQuery, options) => {
    const q = (newQuery ?? get().query).trim()
    if (!q) return

    const domainB = options?.domainB !== undefined ? options.domainB : get().domainB
    const autoDiscover = options?.autoDiscover !== undefined ? options.autoDiscover : get().autoDiscover
    const maxYear = options?.maxYear !== undefined ? options.maxYear : get().maxYear
    const { llmProvider, llmApiKey } = get()

    set({
      query: q,
      domainB,
      autoDiscover,
      maxYear,
      activeSessionId: null,
      packages: null,
      errorMessage: null,
      plannerStatus: {
        DomainScout: 'RUNNING',
        Research: 'RUNNING',
        AnalogyEngine: 'QUEUED',
        Evidence: 'QUEUED',
        Hypothesis: 'QUEUED',
        SkepticCritic: 'QUEUED',
      },
    })

    try {
      const { discoverCrossDomain } = await import('../lib/api')
      const cd = await discoverCrossDomain(q, domainB || undefined, autoDiscover, {
        maxYear,
        llmProvider: llmProvider !== 'none' ? llmProvider : undefined,
        llmApiKey: llmProvider !== 'none' && llmApiKey ? llmApiKey : undefined,
      })

      const annotate = (items: any[] = [], side: string, label: string) =>
        items.map((p) => ({ ...p, domain_side: side, domain_label: label }))
      const allPapers = [
        ...annotate(cd.papers_a, 'A', cd.domain_a),
        ...annotate(cd.papers_b, 'B', cd.domain_b),
        ...annotate(cd.intersection_papers, 'bridge', `${cd.domain_a} × ${cd.domain_b}`),
      ]

      const mechLines = (cd.mechanism_matches || [])
        .slice(0, 5)
        .map(
          (m: any) =>
            `- **${m.label}** (${Math.round(m.bridge_strength * 100)}%): ${cd.domain_a} [${(m.matched_terms_a || []).slice(0, 3).join(', ')}] ↔ ${cd.domain_b} [${(m.matched_terms_b || []).slice(0, 3).join(', ')}]`
        )
        .join('\n')

      const oppLines = (cd.opportunities || [])
        .map(
          (o: any) =>
            `### ${o.title} (${Math.round((o.opportunity_score || 0) * 100)}%)\n\n${o.hypothesis}\n\n> **Question:** ${o.research_question}`
        )
        .join('\n\n')

      const markdown = [
        `# ${cd.domain_a} × ${cd.domain_b}${maxYear ? ` (≤ ${maxYear})` : ''}`,
        `## Executive Summary\n\nAnalyzed **${allPapers.length} real papers** across **${cd.domain_a}** (${(cd.papers_a || []).length}) and **${cd.domain_b}** (${(cd.papers_b || []).length}) with **${(cd.intersection_count || 0).toLocaleString()}** existing joint works indexed in OpenAlex (**${cd.maturity_stage}**).`,
        mechLines ? `## Shared Structural Mechanisms\n\n${mechLines}` : '',
        oppLines ? `## Novel Research Opportunities & Hypotheses\n\n${oppLines}` : '',
      ]
        .filter(Boolean)
        .join('\n\n')

      const sessionId = `cd-${Date.now()}`
      const summaryEntry: SavedDiscoverySummary = {
        id: sessionId,
        timestamp: new Date().toISOString(),
        query: q,
        domainA: cd.domain_a,
        domainB: cd.domain_b,
        maxYear: maxYear ?? null,
        opportunityScore: cd.opportunity_score || 0,
        maturityStage: cd.maturity_stage || 'emerging',
        verdict: cd.skeptic_verdict?.verdict || 'Promising — Needs Test',
      }
      const nextHistory = [
        summaryEntry,
        ...get().savedSessions.filter(
          (s) => !(s.domainA === summaryEntry.domainA && s.domainB === summaryEntry.domainB && s.maxYear === summaryEntry.maxYear)
        ),
      ].slice(0, 12)
      saveHistory(nextHistory)

      set({
        activeSessionId: sessionId,
        savedSessions: nextHistory,
        packages: {
          reportPackage: { markdown_content: markdown },
          researchPackage: { papers: allPapers },
          correlationPackage: {
            knowledge_graph: {
              nodes: cd.graph_nodes || [],
              edges: cd.graph_edges || [],
              gaps: cd.gaps || [],
              opportunities: cd.opportunities || [],
            },
          },
          evidencePackage: {
            claims: cd.claims || [],
            contradictions: cd.contradictions || [],
            limitation_method_pairs: cd.limitation_method_pairs || [],
          },
          hypothesisPackage: { hypotheses: cd.opportunities || [] },
          crossDomainPackage: cd,
        },
        plannerStatus: {
          DomainScout: 'COMPLETED',
          Research: 'COMPLETED',
          AnalogyEngine: 'COMPLETED',
          Evidence: 'COMPLETED',
          Hypothesis: 'COMPLETED',
          SkepticCritic: 'COMPLETED',
        },
      })
    } catch (error: any) {
      console.error('Cross-domain discovery failed', error)
      set({
        errorMessage: error?.message || 'Discovery failed. Check backend connectivity.',
        plannerStatus: Object.fromEntries(
          Object.keys(DEFAULT_PLANNER_STATUS).map((k) => [k, 'FAILED'])
        ),
      })
    }
  },
}))
