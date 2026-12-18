import { create } from 'zustand'

interface SessionState {
  activeSessionId: string | null
  query: string
  domainB: string
  autoDiscover: boolean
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
  setPlannerStatus: (status: Record<string, string>) => void
  syncRunNodes: (nodes?: Array<{ type: string; label: string; status: string }>) => void
  hydrateFromRun: (runId: string) => Promise<void>
  loadSession: (newQuery?: string, options?: { domainB?: string; autoDiscover?: boolean }) => Promise<void>
}

const DEFAULT_PLANNER_STATUS: Record<string, string> = {
  DomainScout: 'QUEUED',
  Research: 'QUEUED',
  AnalogyEngine: 'QUEUED',
  Evidence: 'QUEUED',
  Hypothesis: 'QUEUED',
  Report: 'QUEUED',
}

export const useSessionStore = create<SessionState>((set, get) => ({
  activeSessionId: null,
  query: '',
  domainB: '',
  autoDiscover: true,
  packages: null,
  activeInspectorNode: null,
  plannerStatus: { ...DEFAULT_PLANNER_STATUS },

  setInspectorNode: (node) => set({ activeInspectorNode: node }),

  setPlannerStatus: (status) => set({ plannerStatus: status }),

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

    set({
      query: q,
      domainB,
      autoDiscover,
      activeSessionId: null,
      packages: null,
      plannerStatus: {
        DomainScout: 'RUNNING',
        Research: 'RUNNING',
        AnalogyEngine: 'QUEUED',
        Evidence: 'QUEUED',
        Hypothesis: 'QUEUED',
        Report: 'QUEUED',
      },
    })

    try {
      const { discoverCrossDomain } = await import('../lib/api')
      const cd = await discoverCrossDomain(q, domainB || undefined, autoDiscover)

      // Annotate papers with domain side metadata for PaperView & Research views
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
        `# ${cd.domain_a} × ${cd.domain_b}`,
        `## Executive Summary\n\nAnalyzed **${allPapers.length} real papers** across **${cd.domain_a}** (${(cd.papers_a || []).length}) and **${cd.domain_b}** (${(cd.papers_b || []).length}) with **${(cd.intersection_count || 0).toLocaleString()}** existing joint works indexed in OpenAlex (**${cd.maturity_stage}**).`,
        mechLines ? `## Shared Structural Mechanisms\n\n${mechLines}` : '',
        oppLines ? `## Novel Research Opportunities & Hypotheses\n\n${oppLines}` : '',
      ]
        .filter(Boolean)
        .join('\n\n')

      set({
        activeSessionId: `cd-${Date.now()}`,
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
          Report: 'COMPLETED',
        },
      })
    } catch (error) {
      console.error('Cross-domain discovery failed', error)
      set({
        plannerStatus: Object.fromEntries(
          Object.keys(DEFAULT_PLANNER_STATUS).map((k) => [k, 'FAILED'])
        ),
      })
    }
  },
}))
