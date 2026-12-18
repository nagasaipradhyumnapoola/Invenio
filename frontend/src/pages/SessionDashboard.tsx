import React, { useState } from 'react'
import { useSessionStore } from '../store/useSessionStore'
import { AgentChain } from '../components/discovery/AgentChain'
import { PossibilityConstellation } from '../components/discovery/PossibilityConstellation'
import { TrendSparkline } from '../components/discovery/TrendSparkline'
import {
  Search,
  Loader2,
  AlertCircle,
  ArrowRight,
  ShieldCheck,
  ShieldAlert,
  BookMarked,
  ExternalLink,
  Download,
  History,
  Table2,
  Globe,
} from 'lucide-react'

const TOP_GLOBAL_PRESETS = [
  'vector embeddings',
  'large language models',
  'CRISPR gene editing',
  'solid-state batteries',
]

const STAGE_BADGE: Record<string, string> = {
  'white-space': 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30',
  emerging: 'bg-amber-500/15 text-amber-300 border-amber-500/30',
  active: 'bg-sky-500/15 text-sky-300 border-sky-500/30',
  saturated: 'bg-violet-500/15 text-violet-300 border-violet-500/30',
  unverified: 'bg-slate-500/15 text-slate-300 border-slate-500/30',
}

function RatingBar({ label, value }: { label: string; value?: number }) {
  const pct = Math.round((value ?? 0) * 100)
  return (
    <div className="space-y-1">
      <div className="flex items-center justify-between text-[10px]">
        <span className="text-slate-400">{label}</span>
        <span className="font-mono text-slate-200">{pct}%</span>
      </div>
      <div className="h-1 rounded-full bg-white/10 overflow-hidden">
        <div
          className="h-full rounded-full bg-slate-200/80 transition-all"
          style={{ width: `${pct}%` }}
        />
      </div>
    </div>
  )
}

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

function buildClientBibtex(papers: any[], topic: string): string {
  const lines = [`% Invenio Interdisciplinary Bibliography`, `% Seed Topic: ${topic}`, '']
  papers.forEach((p, idx) => {
    const authors = (p.authors || [])
      .map((a: any) => (typeof a === 'string' ? a : a?.name || ''))
      .filter(Boolean)
      .join(' and ') || 'Unknown Author'
    const firstLast = (authors.split(' and ')[0] || 'anon').split(/\s+/).pop()?.replace(/[^A-Za-z]/g, '').toLowerCase() || 'anon'
    const year = p.year || 'nd'
    const title = String(p.title || 'Untitled').replace(/[{}]/g, '')
    const fields = [`  title = {${title}}`, `  author = {${authors}}`]
    if (p.year) fields.push(`  year = {${p.year}}`)
    if (p.journal) fields.push(`  journal = {${p.journal}}`)
    if (p.doi) fields.push(`  doi = {${p.doi}}`)
    if (p.url) fields.push(`  url = {${p.url}}`)
    if (p.domain_label) fields.push(`  note = {Field: ${p.domain_label}}`)
    lines.push(`@${p.journal ? 'article' : 'misc'}{${firstLast}${year}${idx + 1},\n${fields.join(',\n')}\n}\n`)
  })
  return lines.join('\n')
}

export function SessionDashboard() {
  const {
    query,
    maxYear,
    loading,
    errorMessage,
    radarResult,
    chainSteps,
    selectedPossibilityId,
    savedSessions,
    packages,
    setSelectedPossibility,
    loadSession,
  } = useSessionStore()

  const [topicInput, setTopicInput] = useState(query)
  const [yearCutoff, setYearCutoff] = useState<string>(maxYear ? String(maxYear) : '')
  const [activeLens, setActiveLens] = useState<string>('all')

  const handleSearch = (e: React.FormEvent) => {
    e.preventDefault()
    if (!topicInput.trim()) return
    setActiveLens('all')
    loadSession(topicInput.trim(), { maxYear: yearCutoff ? Number(yearCutoff) : null })
  }

  const allPossibilities: any[] = radarResult?.possibilities || []
  const lensCounts: Record<string, number> = {}
  for (const p of allPossibilities) {
    const lid = p.lens || 'mechanism'
    lensCounts[lid] = (lensCounts[lid] || 0) + 1
  }
  const possibilities = activeLens === 'all'
    ? allPossibilities
    : allPossibilities.filter((p) => (p.lens || 'mechanism') === activeLens)
  const selected = possibilities.find((p) => p.id === selectedPossibilityId) || possibilities[0] || null
  const activeChain = loading ? chainSteps : (radarResult?.execution_chain || chainSteps)

  return (
    <div className="max-w-5xl mx-auto space-y-6 pb-20">
      {/* ── Minimal Single-Topic Search Header ─────────────── */}
      <section className="space-y-3">
        <div className="space-y-1">
          <h2 className="text-2xl font-bold tracking-tight text-white">
            Find interdisciplinary connections for your topic
          </h2>
          <p className="text-sm text-slate-400">
            Enter one research topic. Invenio searches academic literatures and Wikipedia, filters out weak overlaps, and surfaces distinct directions worth pursuing.
          </p>
        </div>

        <form onSubmit={handleSearch} className="flex flex-col sm:flex-row gap-2.5">
          <div className="relative flex-1">
            <Search className="w-4 h-4 text-slate-500 absolute left-3.5 top-1/2 -translate-y-1/2 pointer-events-none" />
            <input
              type="text"
              value={topicInput}
              onChange={(e) => setTopicInput(e.target.value)}
              placeholder="e.g. vector embeddings, CRISPR gene editing, solid-state batteries"
              disabled={loading}
              className="w-full pl-10 pr-4 py-2.5 rounded-xl border border-white/15 bg-[#0d121d] text-white placeholder:text-slate-500 focus:outline-none focus:border-white/35 text-sm disabled:opacity-50"
            />
          </div>

          <div className="flex items-center gap-2 shrink-0">
            <label className="flex items-center gap-1.5 px-3 py-2.5 rounded-xl border border-white/10 bg-[#0d121d] text-xs text-slate-300">
              <History className="w-3.5 h-3.5 text-slate-400" />
              <select
                value={yearCutoff}
                onChange={(e) => setYearCutoff(e.target.value)}
                className="bg-transparent text-slate-200 focus:outline-none"
                aria-label="Time-travel cutoff year"
              >
                <option value="" className="bg-slate-900">Present</option>
                <option value="2020" className="bg-slate-900">≤ 2020</option>
                <option value="2016" className="bg-slate-900">≤ 2016</option>
                <option value="2012" className="bg-slate-900">≤ 2012</option>
                <option value="2005" className="bg-slate-900">≤ 2005</option>
              </select>
            </label>

            <button
              type="submit"
              disabled={!topicInput.trim() || loading}
              className="px-5 py-2.5 rounded-xl bg-white text-slate-950 hover:bg-slate-200 font-semibold text-sm flex items-center gap-2 disabled:opacity-50 whitespace-nowrap transition-colors"
            >
              {loading && <Loader2 className="w-3.5 h-3.5 animate-spin" />}
              Explore
            </button>
          </div>
        </form>

        <div className="flex flex-wrap items-center gap-2 text-xs">
          <span className="text-slate-500">Examples:</span>
          {TOP_GLOBAL_PRESETS.map((preset) => (
            <button
              key={preset}
              type="button"
              disabled={loading}
              onClick={() => {
                setTopicInput(preset)
                loadSession(preset, { maxYear: yearCutoff ? Number(yearCutoff) : null })
              }}
              className="px-2.5 py-1 rounded-full border border-white/10 hover:border-white/30 text-slate-300 hover:text-white transition-colors disabled:opacity-50"
            >
              {preset}
            </button>
          ))}
        </div>
      </section>

      {/* ── Live AGY-Style Collapsible Execution Chain ──────── */}
      {activeChain.length > 0 && <AgentChain steps={activeChain} isRunning={loading} />}

      {/* ── Error State ──────────────────────────────────────── */}
      {errorMessage && (
        <div className="p-4 rounded-xl border border-rose-500/40 bg-rose-500/10 text-rose-300 text-sm flex items-center gap-2">
          <AlertCircle className="w-4 h-4 shrink-0" />
          {errorMessage}
        </div>
      )}

      {/* ── Empty Welcome State ──────────────────────────────── */}
      {!loading && !radarResult && savedSessions.length > 0 && (
        <div className="pt-4 space-y-2">
          <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-500">Recent</h3>
          <div className="flex flex-wrap gap-2">
            {savedSessions.slice(0, 6).map((s) => (
              <button
                key={s.id}
                type="button"
                onClick={() => {
                  setTopicInput(s.topic)
                  loadSession(s.topic, { maxYear: s.maxYear })
                }}
                className="px-3 py-1.5 rounded-lg border border-white/10 bg-[#0d121d] hover:border-white/25 text-xs text-slate-300"
              >
                <span className="font-medium text-white">{s.topic}</span>
                {s.maxYear ? <span className="ml-1.5 text-amber-400">≤{s.maxYear}</span> : null}
                <span className="ml-2 text-slate-500">{s.possibilitiesCount} fields</span>
              </button>
            ))}
          </div>
        </div>
      )}

      {/* ── Results ──────────────────────────────────────────── */}
      {!loading && radarResult && (
        <div className="space-y-6">
          {/* Compact Seed Context Strip */}
          <div className="flex flex-wrap items-start justify-between gap-4 border-b border-white/10 pb-4">
            <div className="space-y-1 max-w-2xl">
              <div className="flex flex-wrap items-center gap-2">
                <h3 className="text-lg font-bold text-white capitalize">{radarResult.seed_topic}</h3>
                {radarResult.seed_wiki?.url && (
                  <a
                    href={radarResult.seed_wiki.url}
                    target="_blank"
                    rel="noreferrer"
                    className="inline-flex items-center gap-1 text-[11px] text-slate-400 hover:text-white"
                  >
                    <Globe className="w-3 h-3" /> Wikipedia
                  </a>
                )}
                {radarResult.max_year && (
                  <span className="text-[10px] px-2 py-0.5 rounded-full bg-amber-500/15 text-amber-300 border border-amber-500/30">
                    ≤ {radarResult.max_year}
                  </span>
                )}
              </div>
              {radarResult.seed_wiki?.summary && (
                <p className="text-xs text-slate-400 leading-relaxed line-clamp-2">
                  {radarResult.seed_wiki.summary}
                </p>
              )}
            </div>

            <div className="flex items-center gap-2 shrink-0">
              <button
                type="button"
                onClick={() =>
                  downloadText(
                    `invenio_${radarResult.seed_topic}.md`.replace(/\s+/g, '_'),
                    packages?.reportPackage?.markdown_content || '',
                    'text/markdown'
                  )
                }
                className="px-3 py-1.5 rounded-lg border border-white/10 hover:border-white/25 text-xs font-medium text-slate-200 flex items-center gap-1.5"
              >
                <Download className="w-3.5 h-3.5" /> Report
              </button>
              <button
                type="button"
                onClick={() =>
                  downloadText(
                    `invenio_${radarResult.seed_topic}.bib`.replace(/\s+/g, '_'),
                    buildClientBibtex(packages?.researchPackage?.papers || [], radarResult.seed_topic),
                    'text/plain'
                  )
                }
                className="px-3 py-1.5 rounded-lg border border-white/10 hover:border-white/25 text-xs font-medium text-slate-200 flex items-center gap-1.5"
              >
                <Download className="w-3.5 h-3.5" /> BibTeX
              </button>
            </div>
          </div>

          {/* Thinking Lens Filter Pills */}
          {allPossibilities.length > 0 && (
            <div className="flex flex-wrap items-center gap-2 text-xs">
              <button
                type="button"
                onClick={() => setActiveLens('all')}
                className={`px-3 py-1 rounded-full border transition-colors ${activeLens === 'all' ? 'border-white bg-white text-slate-950 font-semibold' : 'border-white/10 text-slate-300 hover:border-white/30'}`}
              >
                All ({allPossibilities.length})
              </button>
              {Object.entries(lensCounts).map(([lid, cnt]) => {
                const label = allPossibilities.find((p) => (p.lens || 'mechanism') === lid)?.lens_label || lid
                return (
                  <button
                    key={lid}
                    type="button"
                    onClick={() => setActiveLens(lid)}
                    className={`px-3 py-1 rounded-full border transition-colors ${activeLens === lid ? 'border-white bg-white text-slate-950 font-semibold' : 'border-white/10 text-slate-300 hover:border-white/30'}`}
                  >
                    {label} ({cnt})
                  </button>
                )
              })}
            </div>
          )}

          {/* Possibilities Grid */}
          {possibilities.length === 0 ? (
            <div className="p-8 rounded-xl border border-white/10 bg-[#0d121d] text-center text-sm text-slate-400">
              No candidate bridges passed the specificity rules for this query. Try broadening the phrasing slightly or retrying in a moment.
            </div>
          ) : (
            <section className="grid grid-cols-1 md:grid-cols-2 gap-4">
              {possibilities.map((p) => {
                const isSel = selected?.id === p.id
                const stageCls = STAGE_BADGE[p.maturity_stage] || STAGE_BADGE.unverified
                const rb = p.rating_breakdown || {}
                return (
                  <button
                    key={p.id}
                    type="button"
                    onClick={() => setSelectedPossibility(p.id)}
                    className={`text-left p-5 rounded-xl border transition-all space-y-3 flex flex-col justify-between ${
                      isSel
                        ? 'border-white/40 bg-[#131b2b]'
                        : 'border-white/10 bg-[#0d121d] hover:border-white/25'
                    }`}
                  >
                    <div className="space-y-2">
                      <div className="flex items-center justify-between gap-2">
                        <div className="flex items-center gap-1.5 flex-wrap">
                          <span className="text-[10px] font-semibold uppercase tracking-wider text-slate-400">
                            {p.target_domain}
                          </span>
                          <span className={`text-[10px] font-medium px-2 py-0.5 rounded-full border ${stageCls}`}>
                            {p.maturity_stage}
                          </span>
                        </div>
                        <span className="text-sm font-bold font-mono text-white">
                          {Math.round(p.opportunity_score * 100)}
                        </span>
                      </div>

                      <h4 className="text-base font-semibold text-white leading-snug">
                        {p.emergent_topic_name}
                      </h4>
                      <p className="text-xs text-slate-400 leading-relaxed">{p.why_it_connects}</p>

                      {/* 5-Axis Rating Breakdown */}
                      <div className="grid grid-cols-3 gap-x-3 gap-y-2 pt-2">
                        <RatingBar label="Specificity" value={rb.mechanism_specificity ?? p.analogy_score} />
                        <RatingBar label="Evidence" value={rb.paper_evidence ?? 0.5} />
                        <RatingBar label="Distance" value={rb.field_distance ?? p.domain_distance} />
                      </div>
                    </div>

                    <div className="pt-2.5 border-t border-white/5 flex items-center justify-between gap-2 text-[11px]">
                      <span className="text-slate-400">
                        {p.skeptic_verdict?.verdict}
                      </span>
                      <span className="text-slate-200 font-medium inline-flex items-center gap-1">
                        {isSel ? 'Selected' : 'Inspect'} <ArrowRight className="w-3 h-3" />
                      </span>
                    </div>
                  </button>
                )
              })}
            </section>
          )}

          {/* Selected Bridge Deep-Dive */}
          {selected && (
            <section className="p-6 rounded-xl border border-white/15 bg-[#0d121d] space-y-6">
              <div className="flex flex-wrap items-start justify-between gap-4 border-b border-white/10 pb-4">
                <div className="space-y-1 max-w-2xl">
                  <div className="text-[11px] font-medium text-slate-400 capitalize">
                    {radarResult.seed_topic} × {selected.target_domain}
                  </div>
                  <h3 className="text-xl font-bold text-white">{selected.emergent_topic_name}</h3>
                  <p className="text-sm text-slate-300">{selected.research_question}</p>
                  {selected.search_query_used && (
                    <p className="text-[11px] font-mono text-slate-500">
                      Search query: "{selected.search_query_used}"
                    </p>
                  )}
                </div>

                {selected.skeptic_verdict && (
                  <div className="px-3 py-1.5 rounded-lg border border-white/15 bg-white/[0.04] text-xs font-medium text-slate-200 flex items-center gap-2 shrink-0">
                    {selected.skeptic_verdict.verdict === 'Strong Isomorphism' ? (
                      <ShieldCheck className="w-4 h-4 text-emerald-400" />
                    ) : (
                      <ShieldAlert className="w-4 h-4 text-amber-400" />
                    )}
                    {selected.skeptic_verdict.verdict} ({Math.round(selected.skeptic_verdict.rigor_score * 100)}%)
                  </div>
                )}
              </div>

              {/* 5-Axis Rubric Strip */}
              {selected.rating_breakdown && (
                <div className="grid grid-cols-2 sm:grid-cols-5 gap-3">
                  <RatingBar label="Mechanism Spec." value={selected.rating_breakdown.mechanism_specificity} />
                  <RatingBar label="Paper Evidence" value={selected.rating_breakdown.paper_evidence} />
                  <RatingBar label="Field Distance" value={selected.rating_breakdown.field_distance} />
                  <RatingBar label="White-Space" value={selected.rating_breakdown.white_space} />
                  <RatingBar label="Grounding" value={selected.rating_breakdown.external_grounding} />
                </div>
              )}

              {/* How It Works & Wikipedia Context */}
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-sm">
                <div className="p-4 rounded-lg bg-white/[0.02] border border-white/5 space-y-1.5">
                  <div className="text-[10px] font-semibold uppercase tracking-wider text-slate-400">How It Works</div>
                  <p className="text-xs text-slate-200 leading-relaxed">{selected.how_it_works}</p>
                </div>
                <div className="p-4 rounded-lg bg-white/[0.02] border border-white/5 space-y-1.5">
                  <div className="text-[10px] font-semibold uppercase tracking-wider text-slate-400">
                    Direction &amp; Context
                  </div>
                  <p className="text-xs text-slate-200 leading-relaxed">
                    {selected.what_it_could_become.replace(/\*\*/g, '')}
                  </p>
                  {selected.wiki_context?.summary && (
                    <a
                      href={selected.wiki_context.url}
                      target="_blank"
                      rel="noreferrer"
                      className="inline-flex items-center gap-1 text-[11px] text-slate-400 hover:text-white pt-1"
                    >
                      <Globe className="w-3 h-3" /> {selected.wiki_context.title} (Wikipedia)
                    </a>
                  )}
                </div>
              </div>

              {/* Side-by-Side Real Papers */}
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <div className="p-4 rounded-lg border border-white/10 bg-black/20 space-y-1.5">
                  <div className="text-[10px] font-semibold uppercase tracking-wider text-cyan-400">
                    Paper in {radarResult.seed_topic}
                  </div>
                  <div className="text-xs font-semibold text-white">{selected.seed_paper_title}</div>
                  <p className="text-xs text-slate-400 leading-relaxed">{selected.seed_excerpt}</p>
                  {selected.seed_paper_url && (
                    <a href={selected.seed_paper_url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 text-[11px] text-cyan-400 hover:underline">
                      Open <ExternalLink className="w-3 h-3" />
                    </a>
                  )}
                </div>
                <div className="p-4 rounded-lg border border-white/10 bg-black/20 space-y-1.5">
                  <div className="text-[10px] font-semibold uppercase tracking-wider text-violet-400">
                    Paper in {selected.target_domain}
                  </div>
                  <div className="text-xs font-semibold text-white">{selected.target_paper_title}</div>
                  <p className="text-xs text-slate-400 leading-relaxed">{selected.target_excerpt}</p>
                  {selected.target_paper_url && (
                    <a href={selected.target_paper_url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 text-[11px] text-violet-400 hover:underline">
                      Open <ExternalLink className="w-3 h-3" />
                    </a>
                  )}
                </div>
              </div>

              {selected.intersection_trend?.length > 1 && (
                <TrendSparkline
                  points={selected.intersection_trend}
                  label={`OpenAlex Publication Trend: ${radarResult.seed_topic} × ${selected.target_domain}`}
                />
              )}

              {/* Rosetta Stone */}
              {selected.rosetta_stone?.length > 0 && (
                <div className="space-y-2 overflow-x-auto">
                  <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-400 flex items-center gap-2">
                    <Table2 className="w-3.5 h-3.5" /> Concept Mapping &amp; Limits
                  </h4>
                  <table className="w-full text-xs text-left border-collapse min-w-[580px]">
                    <thead>
                      <tr className="border-b border-white/10 text-slate-500 uppercase text-[10px]">
                        <th className="py-2 pr-3">Mechanism</th>
                        <th className="py-2 pr-3">{radarResult.seed_topic}</th>
                        <th className="py-2 pr-3">{selected.target_domain}</th>
                        <th className="py-2">Where it breaks</th>
                      </tr>
                    </thead>
                    <tbody>
                      {selected.rosetta_stone.map((row: any, i: number) => (
                        <tr key={i} className="border-b border-white/5 align-top">
                          <td className="py-2.5 pr-3 font-medium text-white whitespace-nowrap">{row.mechanism}</td>
                          <td className="py-2.5 pr-3 text-slate-300">{row.concept_a}</td>
                          <td className="py-2.5 pr-3 text-slate-300">{row.concept_b}</td>
                          <td className="py-2.5 text-slate-400 leading-relaxed">{row.where_it_breaks}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}

              {/* Shared Citations */}
              {selected.shared_citations?.length > 0 && (
                <div className="space-y-2">
                  <h4 className="text-xs font-semibold uppercase tracking-wider text-slate-400 flex items-center gap-2">
                    <BookMarked className="w-3.5 h-3.5" /> Shared Foundational Citations
                  </h4>
                  <div className="space-y-1.5">
                    {selected.shared_citations.map((cit: any) => (
                      <div key={cit.work_id} className="px-3 py-2 rounded-lg bg-white/[0.02] border border-white/5 flex items-center justify-between gap-3">
                        <span className="text-xs text-slate-200 truncate">{cit.title} ({cit.year || 'n.d.'})</span>
                        {cit.url && (
                          <a href={cit.url} target="_blank" rel="noreferrer" className="text-[11px] text-slate-400 hover:text-white shrink-0">
                            Source ↗
                          </a>
                        )}
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </section>
          )}

          {/* Clean Constellation Map */}
          {radarResult.radar_nodes?.length > 1 && (
            <PossibilityConstellation
              nodes={radarResult.radar_nodes}
              edges={radarResult.radar_edges}
              selectedId={selected?.id || null}
              onSelect={(id) => setSelectedPossibility(id)}
            />
          )}
        </div>
      )}
    </div>
  )
}
