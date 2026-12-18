import React, { useState, useEffect } from 'react'
import ReactMarkdown from 'react-markdown'
import { cn } from '@/lib/utils'
import { useSessionStore } from '../store/useSessionStore'
import { useWorkflow } from '../hooks/useWorkflow'
import { EditableBlock } from '../components/workspace/EditableBlock'
import { TrendSparkline } from '../components/discovery/TrendSparkline'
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
  ShieldCheck,
  ShieldAlert,
  BookMarked,
  Download,
  ExternalLink,
  History,
  Table2,
} from 'lucide-react'

function downloadText(filename: string, content: string, mime = 'text/plain') {
  const blob = new Blob([content], { type: mime })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = filename
  document.body.appendChild(a)
  a.click()
  document.body.removeChild(a)
  URL.revokeObjectURL(url)
}

function buildClientBibtex(papers: any[], query: string): string {
  const lines = [`% Invenio Cross-Domain Bibliography`, `% Query: ${query}`, '']
  papers.forEach((p, idx) => {
    const authors = (p.authors || [])
      .map((a: any) => (typeof a === 'string' ? a : a?.name || ''))
      .filter(Boolean)
      .join(' and ') || 'Unknown Author'
    const firstLast = (authors.split(' and ')[0] || 'anon').split(/\s+/).pop()?.replace(/[^A-Za-z]/g, '').toLowerCase() || 'anon'
    const year = p.year || p.publication_year || 'nd'
    const key = `${firstLast}${year}${idx + 1}`
    const title = String(p.title || 'Untitled').replace(/[{}]/g, '')
    const fields = [`  title = {${title}}`, `  author = {${authors}}`]
    if (p.year) fields.push(`  year = {${p.year}}`)
    if (p.journal) fields.push(`  journal = {${p.journal}}`)
    if (p.doi) fields.push(`  doi = {${p.doi}}`)
    if (p.url) fields.push(`  url = {${p.url}}`)
    if (p.domain_label) fields.push(`  note = {Invenio Domain: ${p.domain_label}}`)
    lines.push(`@${p.journal ? 'article' : 'misc'}{${key},\n${fields.join(',\n')}\n}\n`)
  })
  return lines.join('\n')
}

export function SessionDashboard() {
  const {
    query,
    domainB,
    autoDiscover,
    maxYear,
    activeSessionId,
    plannerStatus,
    packages,
    errorMessage,
    savedSessions,
    loadSession,
    syncRunNodes,
    hydrateFromRun,
  } = useSessionStore()

  const [inputA, setInputA] = useState(query)
  const [inputB, setInputB] = useState(domainB)
  const [autoMode, setAutoMode] = useState(autoDiscover)
  const [yearCutoff, setYearCutoff] = useState<string>(maxYear ? String(maxYear) : '')

  const { data: statusData } = useWorkflow(activeSessionId)
  const run = statusData?.run

  useEffect(() => {
    if (run?.nodes) {
      syncRunNodes(run.nodes)
    }
  }, [run?.nodes, syncRunNodes])

  useEffect(() => {
    if (run?.status === 'completed' && !packages) {
      hydrateFromRun(run.id)
    }
  }, [run?.status, run?.id, packages, hydrateFromRun])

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

  const handleRun = (e: React.FormEvent) => {
    e.preventDefault()
    if (!inputA.trim()) return
    loadSession(inputA.trim(), {
      domainB: autoMode ? '' : inputB.trim(),
      autoDiscover: autoMode,
      maxYear: yearCutoff ? Number(yearCutoff) : null,
    })
  }

  const isRunningStore = Object.values(plannerStatus).some((s) => s === 'RUNNING')
  const isRunningBackend = run?.status === 'running'
  const isRunning = isRunningBackend || isRunningStore
  const hasStarted = query !== ''
  const cd = packages?.crossDomainPackage
  const verdict = cd?.skeptic_verdict

  const verdictStyle =
    verdict?.verdict === 'Strong Isomorphism'
      ? 'border-emerald-500/40 bg-emerald-500/10 text-emerald-300'
      : verdict?.verdict === 'Weak Metaphor'
      ? 'border-rose-500/40 bg-rose-500/10 text-rose-300'
      : 'border-amber-500/40 bg-amber-500/10 text-amber-300'

  return (
    <div className={cn('mx-auto pb-24', hasStarted ? 'max-w-7xl flex gap-8' : 'max-w-4xl')}>
      <div className="flex-1 min-w-0 space-y-8">
        <header className="space-y-4 pt-4">
          <form onSubmit={handleRun} className="space-y-3">
            <div className="flex flex-col md:flex-row gap-3">
              <input
                type="text"
                placeholder="Domain A (e.g. neurology, or 'mycology + traffic routing')"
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
                Auto-discover distant field
              </label>

              <label className="flex items-center gap-1.5">
                <History className="w-3.5 h-3.5 text-amber-400" />
                <span>Time-Travel:</span>
                <select
                  value={yearCutoff}
                  onChange={(e) => setYearCutoff(e.target.value)}
                  className="px-2 py-1 rounded border bg-card text-foreground text-xs"
                >
                  <option value="">Present</option>
                  <option value="2020">≤ 2020</option>
                  <option value="2016">≤ 2016</option>
                  <option value="2012">≤ 2012</option>
                  <option value="2005">≤ 2005</option>
                  <option value="2000">≤ 2000</option>
                </select>
              </label>

              <span className="hidden sm:inline opacity-40">|</span>
              <span>Try:</span>
              {[
                { label: 'Neurology + ML (≤2012)', a: 'neurology', b: 'machine learning', auto: false, y: '2012' },
                { label: 'Mycology + Traffic', a: 'mycology fungal networks', b: 'urban traffic routing', auto: false, y: '' },
                { label: 'Auto: Immunology', a: 'immunology', b: '', auto: true, y: '' },
              ].map((preset) => (
                <button
                  key={preset.label}
                  type="button"
                  onClick={() => {
                    setInputA(preset.a)
                    setInputB(preset.b)
                    setAutoMode(preset.auto)
                    setYearCutoff(preset.y)
                    loadSession(preset.a, {
                      domainB: preset.b,
                      autoDiscover: preset.auto,
                      maxYear: preset.y ? Number(preset.y) : null,
                    })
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
            <div className="pt-2 flex flex-wrap items-start justify-between gap-4">
              <div>
                <h1 className="text-3xl font-extrabold tracking-tight text-foreground flex items-center gap-2 flex-wrap">
                  {cd?.domain_a ? (
                    <>
                      <span className="text-cyan-400">{cd.domain_a}</span>
                      <ArrowRightLeft className="w-6 h-6 text-amber-400" />
                      <span className="text-violet-400">{cd.domain_b}</span>
                      {cd.max_year ? (
                        <span className="text-xs font-bold px-2 py-0.5 rounded-full bg-amber-500/15 text-amber-300 border border-amber-500/30">
                          Time-Travel ≤ {cd.max_year}
                        </span>
                      ) : null}
                    </>
                  ) : (
                    query
                  )}
                </h1>
                <p className="text-sm text-muted-foreground mt-1">
                  {cd
                    ? `${cd.mode === 'auto' ? 'Auto-discovered distant pair' : 'Paired cross-domain analysis'} · ${cd.maturity_stage?.toUpperCase()} (${(cd.intersection_count || 0).toLocaleString()} OpenAlex A∩B works)`
                    : 'Running 6-agent cross-domain discovery pipeline...'}
                </p>
              </div>

              {packages && (
                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={() =>
                      downloadText(
                        `invenio_${cd?.domain_a || 'report'}_${cd?.domain_b || 'bridge'}.md`.replace(/\s+/g, '_'),
                        packages.reportPackage?.markdown_content || '',
                        'text/markdown'
                      )
                    }
                    className="px-3 py-1.5 rounded-lg border bg-card hover:bg-muted text-xs font-semibold flex items-center gap-1.5"
                  >
                    <Download className="w-3.5 h-3.5" /> Markdown
                  </button>
                  <button
                    type="button"
                    onClick={() =>
                      downloadText(
                        `invenio_${cd?.domain_a || 'refs'}.bib`.replace(/\s+/g, '_'),
                        buildClientBibtex(packages.researchPackage?.papers || [], query),
                        'text/plain'
                      )
                    }
                    className="px-3 py-1.5 rounded-lg border bg-card hover:bg-muted text-xs font-semibold flex items-center gap-1.5"
                  >
                    <Download className="w-3.5 h-3.5" /> BibTeX
                  </button>
                </div>
              )}
            </div>
          )}
        </header>

        {!hasStarted ? (
          <div className="py-16 space-y-10">
            <div className="flex flex-col items-center justify-center text-center">
              <div className="p-4 bg-primary/10 rounded-full text-primary mb-6">
                <Sparkles className="w-10 h-10" />
              </div>
              <h2 className="text-3xl font-bold mb-4">Discover Unexpected Research Bridges</h2>
              <p className="text-muted-foreground max-w-xl text-base leading-relaxed">
                Pair two distant fields (like <strong>neurology + machine learning</strong>) or enter one field
                to trigger <strong>open-world Swanson ABC discovery</strong>, bibliographic citation coupling,
                Rosetta Stone mappings, and a Skeptic Critic audit — all grounded in live papers.
              </p>
            </div>

            {savedSessions.length > 0 && (
              <div className="space-y-3">
                <h3 className="text-xs font-bold uppercase tracking-wider text-muted-foreground">
                  Recent Saved Discoveries
                </h3>
                <div className="flex flex-wrap gap-2">
                  {savedSessions.slice(0, 5).map((s) => (
                    <button
                      key={s.id}
                      type="button"
                      onClick={() =>
                        loadSession(s.domainA, { domainB: s.domainB, autoDiscover: false, maxYear: s.maxYear })
                      }
                      className="px-3 py-2 rounded-lg border bg-card hover:border-primary/50 text-xs text-left"
                    >
                      <span className="font-semibold">{s.domainA} ↔ {s.domainB}</span>
                      {s.maxYear ? <span className="ml-1 text-amber-400">(≤{s.maxYear})</span> : null}
                      <span className="ml-2 text-muted-foreground">{Math.round(s.opportunityScore * 100)}%</span>
                    </button>
                  ))}
                </div>
              </div>
            )}
          </div>
        ) : (
          <section className="space-y-6">
            {errorMessage && (
              <div className="p-4 rounded-xl border border-rose-500/40 bg-rose-500/10 text-rose-300 text-sm flex items-center gap-2">
                <AlertCircle className="w-4 h-4 shrink-0" />
                {errorMessage}
              </div>
            )}

            {/* Metrics Cards */}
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

            {/* Skeptic Critic Verdict */}
            {verdict && (
              <div className={cn('p-5 rounded-xl border space-y-3', verdictStyle)}>
                <div className="flex items-center justify-between gap-3 flex-wrap">
                  <div className="flex items-center gap-2 font-bold text-base">
                    {verdict.verdict === 'Strong Isomorphism' ? (
                      <ShieldCheck className="w-5 h-5" />
                    ) : (
                      <ShieldAlert className="w-5 h-5" />
                    )}
                    Skeptic Verdict: {verdict.verdict}
                    {verdict.llm_powered && (
                      <span className="text-[10px] uppercase tracking-wider px-2 py-0.5 rounded-full bg-white/10">
                        LLM-Reviewed
                      </span>
                    )}
                  </div>
                  <span className="text-xs font-bold">Rigor Score: {Math.round(verdict.rigor_score * 100)}%</span>
                </div>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-xs text-foreground/90">
                  <div>
                    <div className="font-semibold uppercase tracking-wider opacity-75 mb-1">Strengths</div>
                    <ul className="list-disc pl-4 space-y-1">
                      {(verdict.strengths || []).map((s: string, i: number) => <li key={i}>{s}</li>)}
                    </ul>
                  </div>
                  <div>
                    <div className="font-semibold uppercase tracking-wider opacity-75 mb-1">Critiques &amp; Risks</div>
                    <ul className="list-disc pl-4 space-y-1">
                      {(verdict.critiques || []).map((c: string, i: number) => <li key={i}>{c}</li>)}
                    </ul>
                  </div>
                </div>
              </div>
            )}

            {/* Publication Trend Sparkline */}
            {cd?.intersection_trend?.length > 1 && (
              <TrendSparkline
                points={cd.intersection_trend}
                label={`A∩B Publication Trend: ${cd.domain_a} × ${cd.domain_b}`}
              />
            )}

            {/* Rosetta Stone Matrix */}
            {cd?.rosetta_stone?.length > 0 && (
              <div className="p-5 rounded-xl border bg-card space-y-3 overflow-x-auto">
                <h3 className="font-bold text-sm uppercase tracking-wider text-amber-400 flex items-center gap-2">
                  <Table2 className="w-4 h-4" /> Rosetta Stone Mapping (Including Where It Breaks)
                </h3>
                <table className="w-full text-xs text-left border-collapse min-w-[640px]">
                  <thead>
                    <tr className="border-b border-white/10 text-muted-foreground uppercase tracking-wider text-[10px]">
                      <th className="py-2 pr-3">Mechanism</th>
                      <th className="py-2 pr-3 text-cyan-400">{cd.domain_a}</th>
                      <th className="py-2 pr-3 text-violet-400">{cd.domain_b}</th>
                      <th className="py-2 text-rose-400">Where Analogy Breaks</th>
                    </tr>
                  </thead>
                  <tbody>
                    {cd.rosetta_stone.map((row: any, i: number) => (
                      <tr key={i} className="border-b border-white/5 align-top">
                        <td className="py-3 pr-3 font-semibold text-foreground whitespace-nowrap">{row.mechanism}</td>
                        <td className="py-3 pr-3 text-cyan-200/90">{row.concept_a}</td>
                        <td className="py-3 pr-3 text-violet-200/90">{row.concept_b}</td>
                        <td className="py-3 text-muted-foreground leading-relaxed">{row.where_it_breaks}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}

            {/* Shared Foundational Citations */}
            {cd?.shared_citations?.length > 0 && (
              <div className="p-5 rounded-xl border bg-card space-y-3">
                <h3 className="font-bold text-sm uppercase tracking-wider text-emerald-400 flex items-center gap-2">
                  <BookMarked className="w-4 h-4" /> Shared Foundational Citations ({cd.shared_citations.length})
                </h3>
                <div className="space-y-2">
                  {cd.shared_citations.map((cit: any) => (
                    <div key={cit.work_id} className="p-3 rounded-lg bg-background/60 border border-white/5 flex items-center justify-between gap-3">
                      <div className="min-w-0">
                        <div className="text-sm font-semibold truncate">{cit.title}</div>
                        <div className="text-[11px] text-muted-foreground">
                          {cit.year || 'n.d.'} · {(cit.citation_count || 0).toLocaleString()} citations · Cited by {cit.cited_by_a.length} A &amp; {cit.cited_by_b.length} B papers
                        </div>
                      </div>
                      {cit.url && (
                        <a href={cit.url} target="_blank" rel="noreferrer" className="text-xs text-primary shrink-0 flex items-center gap-1 hover:underline">
                          Source <ExternalLink className="w-3 h-3" />
                        </a>
                      )}
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* Open-World Swanson ABC Bridges */}
            {cd?.swanson_bridges?.length > 0 && (
              <div className="p-5 rounded-xl border bg-card space-y-3">
                <h3 className="font-bold text-sm uppercase tracking-wider text-cyan-400 flex items-center gap-2">
                  <Lightbulb className="w-4 h-4" /> Open-World Swanson ABC Pivots (Beyond Atlas)
                </h3>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                  {cd.swanson_bridges.map((sw: any, i: number) => (
                    <div key={i} className="p-3 rounded-lg bg-background/60 border border-white/5 space-y-1 text-xs">
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-bold text-foreground">{sw.target_field}</span>
                        <span className="px-2 py-0.5 rounded bg-cyan-500/10 text-cyan-300 text-[10px]">
                          via "{sw.b_term}"
                        </span>
                      </div>
                      <p className="text-muted-foreground line-clamp-2">{sw.target_paper_title}</p>
                      <button
                        type="button"
                        onClick={() => {
                          setInputA(cd.domain_a)
                          setInputB(sw.target_field)
                          setAutoMode(false)
                          loadSession(cd.domain_a, { domainB: sw.target_field, autoDiscover: false })
                        }}
                        className="text-primary hover:underline text-[11px] font-semibold"
                      >
                        Explore {cd.domain_a} ↔ {sw.target_field} →
                      </button>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* Candidate Domains */}
            {cd?.candidate_domains?.length > 0 && (
              <div className="p-5 rounded-xl border bg-card space-y-3">
                <h3 className="font-bold text-sm uppercase tracking-wider text-violet-400 flex items-center gap-2">
                  <Compass className="w-4 h-4" /> Ranked Distant Candidate Fields for {cd.domain_a}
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
                {!errorMessage && (
                  <>
                    <Loader2 className="w-8 h-8 animate-spin" />
                    <p>Running 6-agent cross-domain synthesis...</p>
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

      {/* Right Sidebar: Pipeline Status */}
      {hasStarted && (
        <aside className="w-72 shrink-0 hidden xl:block pt-4 space-y-6">
          <div>
            <h3 className="text-xs font-bold uppercase tracking-widest text-muted-foreground mb-1">
              6-Agent Pipeline
            </h3>
            <p className="text-sm font-medium truncate text-foreground/80">{query}</p>
          </div>

          <div className="space-y-3">
            {Object.entries(plannerStatus).map(([agent, status]) => (
              <div key={agent} className="p-3.5 border rounded-lg bg-card shadow-sm flex items-center justify-between gap-2">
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
