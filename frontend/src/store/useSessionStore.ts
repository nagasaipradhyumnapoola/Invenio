import { create } from 'zustand'

export interface SavedDiscoverySummary {
  id: string
  timestamp: string
  topic: string
  maxYear: number | null
  possibilitiesCount: number
  topEmergent: string
}

interface SettingsPersisted {
  llmProvider: 'none' | 'gemini' | 'openai'
  llmApiKey: string
  defaultMaxYear: number | null
}

const SETTINGS_KEY = 'invenio_settings_v1'
const HISTORY_KEY = 'invenio_radar_history_v1'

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
    // ignore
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
  maxYear: number | null
  llmProvider: 'none' | 'gemini' | 'openai'
  llmApiKey: string
  loading: boolean
  errorMessage: string | null
  savedSessions: SavedDiscoverySummary[]
  radarResult: any | null
  selectedPossibilityId: string | null
  chainSteps: any[]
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
  setInspectorNode: (node: any) => void
  setSelectedPossibility: (id: string | null) => void
  syncRunNodes: (nodes?: Array<{ type: string; label: string; status: string }>) => void
  updateSettings: (next: Partial<SettingsPersisted>) => void
  clearHistory: () => void
  hydrateFromRun: (runId: string) => Promise<void>
  loadSession: (newTopic?: string, options?: { maxYear?: number | null }) => Promise<void>
}

const initialSettings = loadSettings()

export const useSessionStore = create<SessionState>((set, get) => ({
  activeSessionId: null,
  query: '',
  maxYear: initialSettings.defaultMaxYear,
  llmProvider: initialSettings.llmProvider,
  llmApiKey: initialSettings.llmApiKey,
  loading: false,
  errorMessage: null,
  savedSessions: loadHistory(),
  radarResult: null,
  selectedPossibilityId: null,
  chainSteps: [],
  packages: null,
  activeInspectorNode: null,
  plannerStatus: {},

  setInspectorNode: (node) => set({ activeInspectorNode: node }),
  setSelectedPossibility: (id) => set({ selectedPossibilityId: id }),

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
      next[n.label.replace(' Agent', '').replace(' Server', '')] = n.status.toUpperCase()
    }
    set({ plannerStatus: next })
  },

  hydrateFromRun: async (runId: string) => {
    try {
      const { generateWorkspace, getWorkspace } = await import('../lib/api')
      const { workspace_id } = await generateWorkspace(runId)
      const data = await getWorkspace(workspace_id)
      const ws = data.workspace
      const cd = ws.cross_domain_data || {}
      set({
        activeSessionId: runId,
        query: ws.query,
        packages: {
          reportPackage: { markdown_content: (ws.sections || []).map((s: any) => `## ${s.title}\n\n${s.content}`).join('\n\n') },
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

  loadSession: async (newTopic, options) => {
    const topic = (newTopic ?? get().query).trim()
    if (!topic) return

    const maxYear = options?.maxYear !== undefined ? options.maxYear : get().maxYear
    const { llmProvider, llmApiKey } = get()

    set({
      query: topic,
      maxYear,
      loading: true,
      errorMessage: null,
      activeSessionId: null,
      radarResult: null,
      selectedPossibilityId: null,
      chainSteps: [],
      packages: null,
    })

    try {
      const { exploreTopicStream } = await import('../lib/api')
      const radar = await exploreTopicStream(
        topic,
        {
          maxResults: 0, // 0 = unlimited — return ALL strong verified possibilities!
          maxYear,
          llmProvider: llmProvider,
          llmApiKey: llmProvider !== 'none' && llmApiKey ? llmApiKey : undefined,
        },
        (step) => {
          set((state) => {
            const existingIdx = state.chainSteps.findIndex((s) => s.step_id === step.step_id)
            if (existingIdx >= 0) {
              const next = [...state.chainSteps]
              next[existingIdx] = step
              return { chainSteps: next }
            }
            return { chainSteps: [...state.chainSteps, step] }
          })
        }
      )

      const possibilities: any[] = radar.possibilities || []
      const firstId = possibilities[0]?.id || null

      // Combine seed + possibility papers so PaperView, Authors, Evidence, Hypotheses all stay rich
      const allPapers: any[] = [
        ...(radar.seed_papers || []).map((p: any) => ({ ...p, domain_side: 'A', domain_label: radar.seed_topic })),
      ]
      const seenIds = new Set(allPapers.map((p) => p.id))
      for (const poss of possibilities) {
        for (const p of poss.target_papers || []) {
          if (!seenIds.has(p.id)) {
            seenIds.add(p.id)
            allPapers.push({ ...p, domain_side: 'B', domain_label: poss.target_domain })
          }
        }
      }

      const mdSections = [
        `# New fields for ${radar.seed_topic}${maxYear ? ` (≤ ${maxYear})` : ''}`,
        `${possibilities.length} fields kept, ${(radar.rejected_candidates || []).length} rejected.`,
        ...possibilities.map(
          (p: any, i: number) =>
            `## ${i + 1}. ${p.emergent_topic_name}\n\n- **Existing joint work:** ${p.maturity_stage} (${p.existing_intersection_count == null ? 'existing work count unverified' : `${p.existing_intersection_count.toLocaleString()} existing works`})\n- **Skeptic Verdict:** ${p.skeptic_verdict?.verdict} (${Math.round((p.skeptic_verdict?.rigor_score || 0) * 100)}%)\n\n**Why it connects:** ${p.why_it_connects}\n\n**Direction:** ${p.what_it_could_become}\n\n**First experiment:** ${p.prediction?.first_experiment}\n\n**What would prove it wrong:** ${p.prediction?.falsifier}`
        ),
      ].join('\n\n')

      const hypotheses = possibilities.map((p: any) => ({
        id: p.id,
        title: p.headline,
        new_field: p.emergent_topic_name,
        domain_a: radar.seed_topic,
        domain_b: p.target_domain,
        maturity_stage: p.maturity_stage,
        hypothesis: p.what_it_could_become,
        research_question: p.research_question,
        experimental_protocol: p.prediction?.first_experiment || p.how_it_works,
        opportunity_score: p.opportunity_score,
        domain_distance: p.domain_distance,
        analogy_score: p.analogy_score,
        white_space_novelty: p.white_space_novelty,
        existing_intersection_count: p.existing_intersection_count,
        supporting_papers_a: p.seed_paper_title ? [p.seed_paper_title] : [],
        supporting_papers_b: p.target_paper_title ? [p.target_paper_title] : [],
      }))

      // Build claims list for EvidenceView
      const claims = possibilities.flatMap((p: any) => [
        p.seed_excerpt
          ? { id: `${p.id}_s`, type: 'contribution', text: p.seed_excerpt, domain: radar.seed_topic, source_title: p.seed_paper_title }
          : null,
        p.target_excerpt
          ? { id: `${p.id}_t`, type: 'method', text: p.target_excerpt, domain: p.target_domain, source_title: p.target_paper_title }
          : null,
      ]).filter(Boolean)

      const sessionId = `radar-${Date.now()}`
      const entry: SavedDiscoverySummary = {
        id: sessionId,
        timestamp: new Date().toISOString(),
        topic,
        maxYear: maxYear ?? null,
        possibilitiesCount: possibilities.length,
        topEmergent: possibilities[0]?.emergent_topic_name || '',
      }
      const nextHistory = [
        entry,
        ...get().savedSessions.filter((s) => !(s.topic.toLowerCase() === topic.toLowerCase() && s.maxYear === entry.maxYear)),
      ].slice(0, 12)
      saveHistory(nextHistory)

      set({
        activeSessionId: sessionId,
        radarResult: radar,
        selectedPossibilityId: firstId,
        savedSessions: nextHistory,
        loading: false,
        packages: {
          reportPackage: { markdown_content: mdSections },
          researchPackage: { papers: allPapers },
          correlationPackage: {
            knowledge_graph: {
              nodes: (radar.radar_nodes || []).map((n: any) => ({
                id: n.id,
                label: n.label,
                group: n.role === 'seed' ? 'domain' : 'topic',
                properties: {
                  side: n.role === 'seed' ? 'A' : 'bridge',
                  paper_count: n.role === 'seed' ? (radar.seed_papers || []).length : undefined,
                  description: n.subtitle,
                },
              })),
              edges: (radar.radar_edges || []).map((e: any) => ({
                id: e.id,
                source: e.source,
                target: e.target,
                relationship: 'related_to',
                weight: e.weight,
                evidence: [{ id: `ev_${e.id}`, description: e.label, confidence: e.weight, supporting_paper_ids: [] }],
              })),
              gaps: [],
              opportunities: hypotheses,
            },
          },
          evidencePackage: { claims, contradictions: [], limitation_method_pairs: [] },
          hypothesisPackage: { hypotheses },
          crossDomainPackage: {
            query: topic,
            domain_a: radar.seed_topic,
            domain_b: possibilities[0]?.target_domain || '',
            opportunities: hypotheses,
            radar,
          },
        },
      })
    } catch (error: any) {
      console.error('Topic exploration failed', error)
      set({
        loading: false,
        errorMessage: error?.message || 'Failed to explore topic. Check backend connectivity.',
      })
    }
  },
}))
