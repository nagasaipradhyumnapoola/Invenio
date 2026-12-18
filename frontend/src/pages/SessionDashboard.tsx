import React, { useState, useEffect } from 'react'
import ReactMarkdown from 'react-markdown'
import { cn } from '@/lib/utils'
import { useSessionStore } from '../store/useSessionStore'
import { useWorkflow } from '../hooks/useWorkflow'
import { EditableBlock } from '../components/workspace/EditableBlock'
import {
  Loader2,
  CheckCircle2,
  Clock,
  AlertCircle,
  Play,
  Sparkles,
  Compass,
  Lightbulb,
  ArrowRightLeft,
} from 'lucide-react'

export function SessionDashboard() {
  const {
    query,
    domainB,
    autoDiscover,
    activeSessionId,
    plannerStatus,
    packages,
    loadSession,
    syncRunNodes,
    hydrateFromRun,
  } = useSessionStore()
  const [inputA, setInputA] = useState(query)
  const [inputB, setInputB] = useState(domainB)
  const [autoMode, setAutoMode] = useState(autoDiscover)

  const { data: statusData } = useWorkflow(activeSessionId)
  const run = statusData?.run

  // Keep global AgentSidebar in sync with live backend node states
  useEffect(() => {
    if (run?.nodes) {
      syncRunNodes(run.nodes)
    }
  }, [run?.nodes, syncRunNodes])

  const getStatusIcon = (status: string) => {
    const s = status.toUpperCase()
    switch (s) {
      case 'COMPLETED':
        return <CheckCircle2 className="w-4 h-4 text-green-500" />
      case 'RUNNING':
        return <Loader2 className="w-4 h-4 text-blue-500 animate-spin" />
      case 'FAILED':
        return <AlertCircle className="w-4 h-4 text-red-500" />
      default:
        return <Clock className="w-4 h-4 text-muted-foreground" />
    }
  }

  // Generate workspace and hydrate all views when workflow finishes
  useEffect(() => {
    if (run?.status === 'completed' && !packages) {
      hydrateFromRun(run.id)
    }
  }, [run?.status, run?.id, packages, hydrateFromRun])

  const handleRun = (e: React.FormEvent) => {
    e.preventDefault()
    if (!inputA.trim()) return
    loadSession(inputA.trim(), {
      domainB: autoMode ? '' : inputB.trim(),
      autoDiscover: autoMode,
    })
  }

  const isRunningStore = Object.values(plannerStatus).some((s) => s === 'RUNNING')
  const isRunningBackend = run?.status === 'running'
  const isRunning = isRunningBackend || isRunningStore
  const hasStarted = query !== ''
  const cd = packages?.crossDomainPackage

  return (
    <div className={cn('mx-auto pb-24', hasStarted ? 'max-w-7xl flex gap-8' : 'max-w-4xl')}>
      {/* Main Content Area */}
      <div className="flex-1 min-w-0 space-y-8">
        <header className="space-y-4 pt-4">
          <form onSubmit={handleRun} className="space-y-3">
            <div className="flex flex-col md:flex-row gap-3">
              <input
                type="text"
                placeholder="Domain A (e.g. neurology, or 'neurology + machine learning')"
                value={inputA}
                onChange={(e) => setInputA(e.target.value)}
                disabled={isRunning}
                className="flex-1 px-4 py-3 rounded-lg border bg-card/50 focus:bg-card focus:outline-none focus:ring-2 focus:ring-primary/50 text-base transition-all disabled:opacity-50"
              />
              {!autoMode && (
                <input
                  type="text"
                  placeholder="Distant Domain B (e.g. machine learning)"
                  value={inputB}
                  onChange={(e) => setInputB(e.target.value)}
                  disabled={isRunning}
                  className="flex-1 px-4 py-3 rounded-lg border bg-card/50 focus:bg-card focus:outline-none focus:ring-2 focus:ring-violet-500/50 text-base transition-all disabled:opacity-50"
                />
              )}
              <button
                type="submit"
                disabled={!inputA.trim() || isRunning}
                className="px-6 py-3 bg-primary text-primary-foreground rounded-lg font-semibold flex items-center justify-center gap-2 hover:bg-primary/90 transition-colors shadow-sm disabled:opacity-50 whitespace-nowrap"
              >
                {isRunning ? <Sparkles className="w-5 h-5 animate-spin" /> : <Play className="w-5 h-5" />}
                Discover Bridges
              </button>
            </div>

            <div className="flex flex-wrap items-center gap-4 text-xs text-muted-foreground">
              <label className="flex items-center gap-2 cursor-pointer select-none">
                <input
                  type="checkbox"
                  checked={autoMode}
                  onChange={(e) => setAutoMode(e.target.checked)}
                  className="rounded border-border"
                />
                <Compass className="w-3.5 h-3.5 text-cyan-400" />
                Auto-discover a distant correlated domain
              </label>
              <span className="hidden sm:inline opacity-40">|</span>
              <span>Try:</span>
              {[
                { label: 'Neurology + ML', a: 'neurology', b: 'machine learning', auto: false },
                { label: 'Mycology + Traffic Routing', a: 'mycology fungal networks', b: 'urban traffic routing', auto: false },
                { label: 'Auto: Immunology', a: 'immunology', b: '', auto: true },
              ].map((preset) => (
                <button
                  key={preset.label}
                  type="button"
                  onClick={() => {
                    setInputA(preset.a)
                    setInputB(preset.b)
                    setAutoMode(preset.auto)
                    loadSession(preset.a, { domainB: preset.b, autoDiscover: preset.auto })
                  }}
                  disabled={isRunning}
                  className="px-2.5 py-1 rounded-full border border-white/10 hover:border-primary/50 hover:text-foreground transition-colors disabled:opacity-50"
                >
                  {preset.label}
                </button>
              ))}
            </div>
          </form>

          {hasStarted && (
            <div className="pt-2">
              <h1 className="text-3xl font-extrabold tracking-tight text-foreground flex items-center gap-2 flex-wrap">
                {cd?.domain_a ? (
                  <>
                    <span className="text-cyan-400">{cd.domain_a}</span>
                    <ArrowRightLeft className="w-6 h-6 text-amber-400" />
                    <span className="text-violet-400">{cd.domain_b}</span>
                  </>
                ) : (
                  query
                )}
              </h1>
              <p className="text-sm text-muted-foreground mt-1">
                {cd
                  ? `${cd.mode === 'auto' ? 'Auto-discovered distant pair' : 'Paired cross-domain analysis'} · ${cd.maturity_stage?.toUpperCase()} intersection (${(cd.intersection_count || 0).toLocaleString()} indexed OpenAlex works)`
                  : 'Running multi-agent cross-domain discovery pipeline...'}
              </p>
            </div>
          )}
        </header>

        {!hasStarted ? (
          <div className="py-20 flex flex-col items-center justify-center text-center">
            <div className="p-4 bg-primary/10 rounded-full text-primary mb-6">
              <Sparkles className="w-10 h-10" />
            </div>
            <h2 className="text-3xl font-bold mb-4">Discover Unexpected Research Bridges</h2>
            <p className="text-muted-foreground max-w-xl text-base leading-relaxed">
              Enter two distant fields (like <strong>neurology + machine learning</strong>) or a single domain
              to let the multi-agent engine auto-discover structurally analogous fields, measure white-space novelty,
              and synthesize testable hypotheses backed by real papers.
            </p>
          </div>
        ) : (
          <section className="space-y-8">
            {/* Cross-Domain Metrics Cards */}
            {cd && (
              <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
                <div className="p-4 rounded-xl border bg-card">
                  <div className="text-[11px] uppercase tracking-wider text-muted-foreground">Domain Distance</div>
                  <div className="text-2xl font-extrabold text-cyan-400 mt-1">
                    {Math.round((cd.domain_distance || 0) * 100)}%
                  </div>
                  <div className="text-[11px] text-muted-foreground mt-1">Higher = more disparate</div>
                </div>
                <div className="p-4 rounded-xl border bg-card">
                  <div className="text-[11px] uppercase tracking-wider text-muted-foreground">Mechanism Analogy</div>
                  <div className="text-2xl font-extrabold text-amber-400 mt-1">
                    {Math.round((cd.analogy_score || 0) * 100)}%
                  </div>
                  <div className="text-[11px] text-muted-foreground mt-1">
                    {(cd.mechanism_matches || []).length} shared primitives
                  </div>
                </div>
                <div className="p-4 rounded-xl border bg-card">
                  <div className="text-[11px] uppercase tracking-wider text-muted-foreground">White-Space Novelty</div>
                  <div className="text-2xl font-extrabold text-emerald-400 mt-1">
                    {Math.round((cd.white_space_novelty || 0) * 100)}%
                  </div>
                  <div className="text-[11px] text-muted-foreground mt-1">
                    {(cd.intersection_count || 0).toLocaleString()} A∩B works
                  </div>
                </div>
                <div className="p-4 rounded-xl border bg-card">
                  <div className="text-[11px] uppercase tracking-wider text-muted-foreground">Opportunity Score</div>
                  <div className="text-2xl font-extrabold text-violet-400 mt-1">
                    {Math.round((cd.opportunity_score || 0) * 100)}%
                  </div>
                  <div className="text-[11px] text-muted-foreground mt-1 capitalize">{cd.maturity_stage}</div>
                </div>
              </div>
            )}

            {/* Top Shared Mechanisms */}
            {cd?.mechanism_matches?.length > 0 && (
              <div className="p-5 rounded-xl border bg-card space-y-3">
                <h3 className="font-bold text-sm uppercase tracking-wider text-amber-400 flex items-center gap-2">
                  <Lightbulb className="w-4 h-4" /> Shared Structural Mechanisms
                </h3>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                  {cd.mechanism_matches.slice(0, 4).map((m: any) => (
                    <div key={m.mechanism_id} className="p-3 rounded-lg bg-background/60 border border-white/5 space-y-1">
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-semibold text-sm">{m.label}</span>
                        <span className="text-xs font-bold text-amber-400">{Math.round(m.bridge_strength * 100)}%</span>
                      </div>
                      <p className="text-xs text-muted-foreground">
                        {cd.domain_a}: <span className="text-cyan-300">{(m.matched_terms_a || []).slice(0, 3).join(', ')}</span>
                        {' ↔ '}
                        {cd.domain_b}: <span className="text-violet-300">{(m.matched_terms_b || []).slice(0, 3).join(', ')}</span>
                      </p>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* Auto-discovered Candidate Domains */}
            {cd?.candidate_domains?.length > 0 && (
              <div className="p-5 rounded-xl border bg-card space-y-3">
                <h3 className="font-bold text-sm uppercase tracking-wider text-cyan-400 flex items-center gap-2">
                  <Compass className="w-4 h-4" /> Top Distant Candidate Fields for {cd.domain_a}
                </h3>
                <div className="flex flex-wrap gap-2">
                  {cd.candidate_domains.map((c: any) => (
                    <button
                      key={c.domain}
                      type="button"
                      onClick={() => {
                        setInputA(cd.domain_a)
                        setInputB(c.domain)
                        setAutoMode(false)
                        loadSession(cd.domain_a, { domainB: c.domain, autoDiscover: false })
                      }}
                      className="px-3 py-2 rounded-lg border border-white/10 hover:border-violet-400/60 bg-background/50 text-left text-xs transition-colors"
                    >
                      <div className="font-semibold capitalize text-foreground">{c.domain}</div>
                      <div className="text-muted-foreground">
                        Score {Math.round(c.discovery_score * 100)}% · {(c.existing_intersection_count ?? 0).toLocaleString()} joint papers
                      </div>
                    </button>
                  ))}
                </div>
              </div>
            )}

            {/* Full Report */}
            {!packages?.reportPackage ? (
              <div className="py-12 flex flex-col items-center justify-center text-muted-foreground space-y-4">
                {run?.status === 'failed' ? (
                  <>
                    <AlertCircle className="w-8 h-8 text-red-500" />
                    <p className="text-red-400">Pipeline failed — check the agent log on the right.</p>
                  </>
                ) : (
                  <>
                    <Loader2 className="w-8 h-8 animate-spin" />
                    <p>Synthesizing cross-domain research packages...</p>
                  </>
                )}
              </div>
            ) : (
              <div className="prose prose-sm dark:prose-invert max-w-none">
                {packages.reportPackage.markdown_content.split('\n\n').map((blockStr: string, idx: number) => (
                  <EditableBlock key={idx}>
                    <ReactMarkdown>{blockStr}</ReactMarkdown>
                  </EditableBlock>
                ))}
              </div>
            )}
          </section>
        )}
      </div>

      {/* Right Sidebar: Live Multi-Agent Pipeline */}
      {hasStarted && (
        <aside className="w-80 shrink-0 hidden lg:block pt-4 space-y-6">
          <div>
            <h3 className="text-xs font-bold uppercase tracking-widest text-muted-foreground mb-1">
              Multi-Agent Pipeline
            </h3>
            <p className="text-sm font-medium truncate text-foreground/80">{query}</p>
          </div>

          <div className="space-y-3">
            {run && run.nodes
              ? run.nodes.map((node) => {
                  const latestLog = run.logs.filter((l) => l.node_id === node.id).pop()?.message
                  return (
                    <div key={node.id} className="p-4 border rounded-lg bg-card shadow-sm space-y-2 transition-all">
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-sm font-semibold text-primary">
                          {node.label.replace(' Server', '').replace(' Agent', '')}
                        </span>
                        {getStatusIcon(node.status)}
                      </div>
                      {latestLog && (
                        <div className="text-[11px] leading-tight text-muted-foreground/80 line-clamp-3">
                          {latestLog}
                        </div>
                      )}
                    </div>
                  )
                })
              : Object.entries(plannerStatus).map(([agent, status]) => (
                  <div
                    key={agent}
                    className="p-4 border rounded-lg bg-card shadow-sm flex items-center justify-between opacity-50"
                  >
                    <span className="text-sm font-medium">{agent.replace('Agent', '')}</span>
                    {getStatusIcon(status)}
                  </div>
                ))}
          </div>
        </aside>
      )}
    </div>
  )
}
