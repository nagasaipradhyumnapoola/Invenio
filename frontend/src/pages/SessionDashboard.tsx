import React, { useState } from 'react'
import { useSessionStore } from '../store/useSessionStore'
import { PossibilityConstellation } from '../components/discovery/PossibilityConstellation'
import { TrendSparkline } from '../components/discovery/TrendSparkline'
import {
  Sparkles,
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
  Compass,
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
    selectedPossibilityId,
    savedSessions,
    packages,
    setSelectedPossibility,
    loadSession,
  } = useSessionStore()

  const [topicInput, setTopicInput] = useState(query)
  const [yearCutoff, setYearCutoff] = useState<string>(maxYear ? String(maxYear) : '')

  const handleSearch = (e: React.FormEvent) => {
    e.preventDefault()
    if (!topicInput.trim()) return
    loadSession(topicInput.trim(), { maxYear: yearCutoff ? Number(yearCutoff) : null })
  }

  const possibilities: any[] = radarResult?.possibilities || []
  const selected = possibilities.find((p) => p.id === selectedPossibilityId) || possibilities[0] || null

  return (
    <div className="max-w-6xl mx-auto space-y-8 pb-20">
      {/* ── Single-Topic Discovery Input (Hero) ─────────────── */}
      <section className="space-y-4">
        <div className="space-y-1">
          <h2 className="text-2xl sm:text-3xl font-extrabold tracking-tight text-white">
            Where could your research connect next?
          </h2>
          <p className="text-sm text-slate-400">
            Enter <strong>one</strong> research topic. Invenio automatically discovers diverse distant fields,
            explains how they connect, and proposes new interdisciplinary topics they could create.
          </p>
        </div>

        <form onSubmit={handleSearch} className="flex flex-col sm:flex-row gap-3">
          <div className="relative flex-1">
            <Search className="w-4 h-4 text-slate-500 absolute left-4 top-1/2 -translate-y-1/2 pointer-events-none" />
            <input
              type="text"
              value={topicInput}
              onChange={(e) => setTopicInput(e.target.value)}
              placeholder="Enter your research topic (e.g. vector embeddings)"
              disabled={loading}
              className="w-full pl-11 pr-4 py-3 rounded-xl border border-white/15 bg-card text-white placeholder:text-slate-500 focus:outline-none focus:ring-2 focus:ring-primary/50 text-sm sm:text-base disabled:opacity-50"
            />
          </div>

          <div className="flex items-center gap-2 shrink-0">
            <label className="flex items-center gap-1.5 px-3 py-2.5 rounded-xl border border-white/10 bg-card text-xs text-slate-300">
              <History className="w-3.5 h-3.5 text-amber-400" />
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
              className="px-6 py-3 rounded-xl bg-primary hover:bg-primary/90 text-white font-semibold text-sm flex items-center gap-2 disabled:opacity-50 whitespace-nowrap"
            >
              {loading ? <Loader2 className="w-4 h-4 animate-spin" /> : <Sparkles className="w-4 h-4" />}
              Discover
            </button>
          </div>
        </form>

        {/* Quick Global Trending Presets */}
        <div className="flex flex-wrap items-center gap-2 text-xs">
          <span className="text-slate-500">Try a trending topic:</span>
          {TOP_GLOBAL_PRESETS.map((preset) => (
            <button
              key={preset}
              type="button"
              disabled={loading}
              onClick={() => {
                setTopicInput(preset)
                loadSession(preset, { maxYear: yearCutoff ? Number(yearCutoff) : null })
              }}
              className="px-3 py-1 rounded-full border border-white/10 bg-white/[0.03] hover:border-cyan-400/50 hover:text-white text-slate-300 transition-colors disabled:opacity-50"
            >
              {preset}
            </button>
          ))}
        </div>
      </section>

      {/* ── Error State ──────────────────────────────────────── */}
      {errorMessage && (
        <div className="p-4 rounded-xl border border-rose-500/40 bg-rose-500/10 text-rose-300 text-sm flex items-center gap-2">
          <AlertCircle className="w-4 h-4 shrink-0" />
          {errorMessage}
        </div>
      )}

      {/* ── Loading State ────────────────────────────────────── */}
      {loading && (
        <div className="py-16 rounded-2xl border border-white/10 bg-card/60 flex flex-col items-center justify-center text-center gap-3">
          <Loader2 className="w-8 h-8 text-cyan-400 animate-spin" />
          <p className="text-sm font-semibold text-white">Scanning distant scientific fields for "{query}"…</p>
          <p className="text-xs text-slate-400 max-w-md">
            Extracting structural mechanisms, running open-world Swanson ABC pivots, verifying OpenAlex intersection density, and auditing each bridge.
          </p>
        </div>
      )}

      {/* ── Empty Welcome State ──────────────────────────────── */}
      {!loading && !radarResult && (
        <div className="space-y-6">
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <div className="p-5 rounded-xl border border-white/10 bg-card space-y-2">
              <div className="text-xs font-bold uppercase tracking-wider text-cyan-400">1. One Topic In</div>
              <p className="text-sm text-slate-300">
                Scientists specialize deeply in one field. Just type what you research today — no need to guess the second domain.
              </p>
            </div>
            <div className="p-5 rounded-xl border border-white/10 bg-card space-y-2">
              <div className="text-xs font-bold uppercase tracking-wider text-amber-400">2. Diverse Fields Out</div>
              <p className="text-sm text-slate-300">
                Invenio maps your topic onto universal mechanisms and finds up to 5 distant disciplines solving analogous problems.
              </p>
            </div>
            <div className="p-5 rounded-xl border border-white/10 bg-card space-y-2">
              <div className="text-xs font-bold uppercase tracking-wider text-emerald-400">3. Honest Evidence</div>
              <p className="text-sm text-slate-300">
                Every possibility shows real papers, OpenAlex density trends, a Rosetta Stone, and a Skeptic critique of where the analogy breaks.
              </p>
            </div>
          </div>

          {savedSessions.length > 0 && (
            <div className="space-y-2">
              <h3 className="text-xs font-bold uppercase tracking-wider text-slate-500">Recent Explorations</h3>
              <div className="flex flex-wrap gap-2">
                {savedSessions.slice(0, 6).map((s) => (
                  <button
                    key={s.id}
                    type="button"
                    onClick={() => {
                      setTopicInput(s.topic)
                      loadSession(s.topic, { maxYear: s.maxYear })
                    }}
                    className="px-3 py-2 rounded-lg border border-white/10 bg-card hover:border-primary/50 text-xs text-slate-200"
                  >
                    <span className="font-semibold">{s.topic}</span>
                    {s.maxYear ? <span className="ml-1.5 text-amber-400">≤{s.maxYear}</span> : null}
                    <span className="ml-2 text-slate-400">{s.possibilitiesCount} fields</span>
                  </button>
                ))}
              </div>
            </div>
          )}
        </div>
      )}

      {/* ── Results ──────────────────────────────────────────── */}
      {!loading && radarResult && (
        <div className="space-y-8">
          {/* Seed Summary Bar */}
          <div className="p-5 rounded-2xl border border-white/10 bg-card flex flex-col md:flex-row md:items-center justify-between gap-4">
            <div className="space-y-1.5 min-w-0">
              <div className="flex flex-wrap items-center gap-2">
                <span className="text-xs font-bold uppercase tracking-wider text-cyan-400">Seed Profile</span>
                {radarResult.seed_signature?.top_fields?.[0] && (
                  <span className="px-2 py-0.5 rounded-full text-[10px] font-semibold bg-cyan-500/10 text-cyan-300 border border-cyan-500/20">
                    {radarResult.seed_signature.top_fields[0]}
                  </span>
                )}
                {radarResult.max_year && (
                  <span className="px-2 py-0.5 rounded-full text-[10px] font-semibold bg-amber-500/15 text-amber-300 border border-amber-500/30">
                    Time-Travel ≤ {radarResult.max_year}
                  </span>
                )}
              </div>
              <p className="text-sm text-slate-200">
                Found <strong>{possibilities.length} diverse possibilities</strong> across{' '}
                <strong>{radarResult.summary?.discipline_groups_covered || 0} discipline groups</strong>{' '}
                from <strong>{(radarResult.seed_papers || []).length}</strong> seed papers.
              </p>
              {radarResult.seed_signature?.top_mechanisms?.length > 0 && (
                <p className="text-xs text-slate-400">
                  Core mechanisms: {radarResult.seed_signature.top_mechanisms.slice(0, 4).join(' · ')}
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
                className="px-3 py-1.5 rounded-lg border border-white/10 bg-background hover:bg-muted text-xs font-semibold flex items-center gap-1.5"
              >
                <Download className="w-3.5 h-3.5" /> Report (.md)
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
                className="px-3 py-1.5 rounded-lg border border-white/10 bg-background hover:bg-muted text-xs font-semibold flex items-center gap-1.5"
              >
                <Download className="w-3.5 h-3.5" /> BibTeX
              </button>
            </div>
          </div>

          {/* Non-overlapping Radial Constellation */}
          {radarResult.radar_nodes?.length > 1 && (
            <PossibilityConstellation
              nodes={radarResult.radar_nodes}
              edges={radarResult.radar_edges}
              selectedId={selected?.id || null}
              onSelect={(id) => setSelectedPossibility(id)}
            />
          )}

          {/* Possibility Cards Grid */}
          {possibilities.length === 0 ? (
            <div className="p-10 rounded-xl border border-white/10 bg-card text-center text-sm text-slate-400">
              No distant bridges were returned for this query right now (external academic APIs may be rate-limited). Try again in a few seconds.
            </div>
          ) : (
            <section className="space-y-3">
              <h3 className="text-xs font-bold uppercase tracking-wider text-slate-400 flex items-center gap-2">
                <Compass className="w-4 h-4 text-cyan-400" />
                Interdisciplinary Possibilities ({possibilities.length})
              </h3>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                {possibilities.map((p) => {
                  const isSel = selected?.id === p.id
                  const stageCls = STAGE_BADGE[p.maturity_stage] || STAGE_BADGE.emerging
                  return (
                    <button
                      key={p.id}
                      type="button"
                      onClick={() => setSelectedPossibility(p.id)}
                      className={`text-left p-5 rounded-2xl border transition-all space-y-3 flex flex-col justify-between ${
                        isSel
                          ? 'border-cyan-400/70 bg-cyan-950/20 shadow-lg shadow-cyan-500/10'
                          : 'border-white/10 bg-card hover:border-white/25'
                      }`}
                    >
                      <div className="space-y-2.5">
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <div className="flex items-center gap-2 flex-wrap">
                            <span className="text-[10px] font-bold uppercase tracking-wider px-2 py-0.5 rounded bg-white/5 text-slate-300 border border-white/10">
                              {p.discipline_group.replace(/_/g, ' ')}
                            </span>
                            <span className={`text-[10px] font-bold uppercase tracking-wider px-2 py-0.5 rounded-full border ${stageCls}`}>
                              {p.maturity_stage}
                            </span>
                            {p.source_channel === 'swanson_abc' && (
                              <span className="text-[10px] font-bold uppercase tracking-wider px-2 py-0.5 rounded-full bg-fuchsia-500/15 text-fuchsia-300 border border-fuchsia-500/30">
                                Open-World ABC
                              </span>
                            )}
                          </div>
                          <span className="text-sm font-extrabold text-cyan-300">
                            {Math.round(p.opportunity_score * 100)}%
                          </span>
                        </div>

                        <div>
                          <div className="text-xs font-semibold text-violet-300 capitalize">{p.target_domain}</div>
                          <h4 className="text-base font-bold text-white leading-snug">{p.emergent_topic_name}</h4>
                        </div>

                        <p className="text-xs text-slate-300 leading-relaxed">{p.why_it_connects}</p>
                      </div>

                      <div className="pt-3 border-t border-white/10 flex items-center justify-between gap-2 text-[11px] text-slate-400">
                        <span>
                          Dist {Math.round(p.domain_distance * 100)}% · Analogy {Math.round(p.analogy_score * 100)}% ·{' '}
                          {(p.existing_intersection_count || 0).toLocaleString()} joint works
                        </span>
                        <span className="text-cyan-400 font-semibold inline-flex items-center gap-1 shrink-0">
                          {isSel ? 'Viewing' : 'Inspect'} <ArrowRight className="w-3 h-3" />
                        </span>
                      </div>
                    </button>
                  )
                })}
              </div>
            </section>
          )}

          {/* Selected Possibility Deep-Dive Dossier */}
          {selected && (
            <section className="p-6 sm:p-8 rounded-2xl border border-white/15 bg-card space-y-6">
              <div className="flex flex-wrap items-start justify-between gap-4 border-b border-white/10 pb-5">
                <div className="space-y-1">
                  <div className="text-xs font-bold uppercase tracking-wider text-amber-400">
                    Deep-Dive Dossier
                  </div>
                  <h3 className="text-2xl font-extrabold text-white">{selected.headline}</h3>
                  <p className="text-sm text-slate-300">{selected.research_question}</p>
                </div>

                {selected.skeptic_verdict && (
                  <div
                    className={`px-3.5 py-2 rounded-xl border text-xs font-bold flex items-center gap-2 ${
                      selected.skeptic_verdict.verdict === 'Strong Isomorphism'
                        ? 'border-emerald-500/40 bg-emerald-500/10 text-emerald-300'
                        : selected.skeptic_verdict.verdict === 'Weak Metaphor'
                        ? 'border-rose-500/40 bg-rose-500/10 text-rose-300'
                        : 'border-amber-500/40 bg-amber-500/10 text-amber-300'
                    }`}
                  >
                    {selected.skeptic_verdict.verdict === 'Strong Isomorphism' ? (
                      <ShieldCheck className="w-4 h-4" />
                    ) : (
                      <ShieldAlert className="w-4 h-4" />
                    )}
                    {selected.skeptic_verdict.verdict} ({Math.round(selected.skeptic_verdict.rigor_score * 100)}%)
                  </div>
                )}
              </div>

              {/* How It Works & What It Could Become */}
              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                <div className="p-4 rounded-xl bg-background/60 border border-white/5 space-y-1.5">
                  <div className="text-[11px] font-bold uppercase tracking-wider text-cyan-400">How This Connection Works</div>
                  <p className="text-sm text-slate-200 leading-relaxed">{selected.how_it_works}</p>
                </div>
                <div className="p-4 rounded-xl bg-background/60 border border-white/5 space-y-1.5">
                  <div className="text-[11px] font-bold uppercase tracking-wider text-emerald-400">What New Field It Could Create</div>
                  <p className="text-sm text-slate-200 leading-relaxed">
                    {selected.what_it_could_become.replace(/\*\*/g, '')}
                  </p>
                  {selected.potential_applications?.length > 0 && (
                    <div className="flex flex-wrap gap-1.5 pt-2">
                      {selected.potential_applications.map((app: string, idx: number) => (
                        <span key={idx} className="text-[10px] px-2 py-0.5 rounded bg-emerald-500/10 text-emerald-300 border border-emerald-500/20">
                          {app}
                        </span>
                      ))}
                    </div>
                  )}
                </div>
              </div>

              {/* Side-by-Side Real Paper Evidence */}
              {(selected.seed_paper_title || selected.target_paper_title) && (
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  <div className="p-4 rounded-xl bg-cyan-950/20 border border-cyan-500/20 space-y-2">
                    <div className="text-[10px] font-bold uppercase tracking-wider text-cyan-300">
                      Evidence in {radarResult.seed_topic}
                    </div>
                    <div className="text-sm font-semibold text-white">{selected.seed_paper_title}</div>
                    <p className="text-xs text-slate-300 leading-relaxed">{selected.seed_excerpt}</p>
                    {selected.seed_paper_url && (
                      <a href={selected.seed_paper_url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 text-xs text-cyan-400 hover:underline">
                        Open paper <ExternalLink className="w-3 h-3" />
                      </a>
                    )}
                  </div>
                  <div className="p-4 rounded-xl bg-violet-950/20 border border-violet-500/20 space-y-2">
                    <div className="text-[10px] font-bold uppercase tracking-wider text-violet-300">
                      Evidence in {selected.target_domain}
                    </div>
                    <div className="text-sm font-semibold text-white">{selected.target_paper_title}</div>
                    <p className="text-xs text-slate-300 leading-relaxed">{selected.target_excerpt}</p>
                    {selected.target_paper_url && (
                      <a href={selected.target_paper_url} target="_blank" rel="noreferrer" className="inline-flex items-center gap-1 text-xs text-violet-400 hover:underline">
                        Open paper <ExternalLink className="w-3 h-3" />
                      </a>
                    )}
                  </div>
                </div>
              )}

              {/* Intersection Trend */}
              {selected.intersection_trend?.length > 1 && (
                <TrendSparkline
                  points={selected.intersection_trend}
                  label={`OpenAlex Publication Trend: ${radarResult.seed_topic} × ${selected.target_domain}`}
                />
              )}

              {/* Rosetta Stone Table */}
              {selected.rosetta_stone?.length > 0 && (
                <div className="space-y-2 overflow-x-auto">
                  <h4 className="text-xs font-bold uppercase tracking-wider text-amber-400 flex items-center gap-2">
                    <Table2 className="w-4 h-4" /> Rosetta Stone (Including Where It Breaks)
                  </h4>
                  <table className="w-full text-xs text-left border-collapse min-w-[600px]">
                    <thead>
                      <tr className="border-b border-white/10 text-slate-400 uppercase tracking-wider text-[10px]">
                        <th className="py-2 pr-3">Mechanism</th>
                        <th className="py-2 pr-3 text-cyan-400">{radarResult.seed_topic}</th>
                        <th className="py-2 pr-3 text-violet-400">{selected.target_domain}</th>
                        <th className="py-2 text-rose-400">Where It Breaks</th>
                      </tr>
                    </thead>
                    <tbody>
                      {selected.rosetta_stone.map((row: any, i: number) => (
                        <tr key={i} className="border-b border-white/5 align-top">
                          <td className="py-3 pr-3 font-semibold text-white whitespace-nowrap">{row.mechanism}</td>
                          <td className="py-3 pr-3 text-cyan-200/90">{row.concept_a}</td>
                          <td className="py-3 pr-3 text-violet-200/90">{row.concept_b}</td>
                          <td className="py-3 text-slate-400 leading-relaxed">{row.where_it_breaks}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}

              {/* Shared Citations */}
              {selected.shared_citations?.length > 0 && (
                <div className="space-y-2">
                  <h4 className="text-xs font-bold uppercase tracking-wider text-emerald-400 flex items-center gap-2">
                    <BookMarked className="w-4 h-4" /> Shared Foundational Citations
                  </h4>
                  <div className="grid grid-cols-1 gap-2">
                    {selected.shared_citations.map((cit: any) => (
                      <div key={cit.work_id} className="p-3 rounded-lg bg-background/60 border border-white/5 flex items-center justify-between gap-3">
                        <div className="min-w-0">
                          <div className="text-sm font-medium text-white truncate">{cit.title}</div>
                          <div className="text-[11px] text-slate-400">
                            {cit.year || 'n.d.'} · {(cit.citation_count || 0).toLocaleString()} citations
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

              {/* Skeptic Critic Details */}
              {selected.skeptic_verdict && (
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-xs bg-background/40 border border-white/5 rounded-xl p-4">
                  <div>
                    <div className="font-bold uppercase tracking-wider text-emerald-400 mb-1.5">Critic Strengths</div>
                    <ul className="list-disc pl-4 space-y-1 text-slate-300">
                      {(selected.skeptic_verdict.strengths || []).map((s: string, i: number) => <li key={i}>{s}</li>)}
                    </ul>
                  </div>
                  <div>
                    <div className="font-bold uppercase tracking-wider text-rose-400 mb-1.5">Critiques &amp; Risks</div>
                    <ul className="list-disc pl-4 space-y-1 text-slate-300">
                      {(selected.skeptic_verdict.critiques || []).map((c: string, i: number) => <li key={i}>{c}</li>)}
                    </ul>
                  </div>
                </div>
              )}
            </section>
          )}
        </div>
      )}
    </div>
  )
}
