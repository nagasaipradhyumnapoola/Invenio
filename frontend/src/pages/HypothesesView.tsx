import React from 'react'
import { useSessionStore } from '../store/useSessionStore'
import { Lightbulb, TestTube, ArrowRightLeft } from 'lucide-react'

export function HypothesesView() {
  const { packages } = useSessionStore()

  const opportunities =
    packages?.crossDomainPackage?.opportunities ||
    packages?.hypothesisPackage?.hypotheses ||
    []

  if (!packages) {
    return (
      <div className="p-12 text-center text-muted-foreground">
        Run a cross-domain research session from the Dashboard or Copilot tab to synthesize real hypotheses.
      </div>
    )
  }

  return (
    <div className="max-w-6xl mx-auto space-y-8 pb-24">
      <header>
        <h1 className="text-3xl font-bold flex items-center gap-3 text-amber-500">
          <Lightbulb className="w-8 h-8" />
          Cross-Domain Opportunities &amp; Hypotheses
        </h1>
        <p className="text-muted-foreground mt-2">
          Synthesized {opportunities.length} falsifiable research directions grounded in real papers from both domains.
        </p>
      </header>

      {opportunities.length === 0 ? (
        <div className="p-12 border rounded-lg bg-card text-center text-muted-foreground">
          No cross-domain hypotheses were generated for this session.
        </div>
      ) : (
        <div className="grid grid-cols-1 gap-6">
          {opportunities.map((h: any, idx: number) => (
            <div key={h.id || idx} className="p-6 border rounded-xl bg-card hover:border-amber-500/40 transition-colors space-y-4">
              <div className="flex items-start justify-between gap-4">
                <div className="space-y-1">
                  <div className="flex items-center gap-2 text-xs text-muted-foreground">
                    <ArrowRightLeft className="w-3.5 h-3.5 text-amber-400" />
                    <span className="text-cyan-400 font-medium">{h.domain_a}</span>
                    <span>↔</span>
                    <span className="text-violet-400 font-medium">{h.domain_b}</span>
                  </div>
                  <h3 className="font-bold text-lg text-foreground">{h.title}</h3>
                </div>
                <span className="px-2.5 py-1 rounded-full text-xs font-bold uppercase tracking-wider bg-amber-500/15 text-amber-400 border border-amber-500/30 whitespace-nowrap">
                  {h.maturity_stage || 'proposed'}
                </span>
              </div>

              <p className="text-sm text-foreground/90 leading-relaxed">
                <strong>Hypothesis:</strong> {h.hypothesis || h.premise || h.summary}
              </p>

              {h.research_question && (
                <p className="text-sm text-muted-foreground">
                  <strong>Research Question:</strong> {h.research_question}
                </p>
              )}

              {h.experimental_protocol && (
                <div className="p-3 rounded-lg bg-background/60 border border-white/5 text-xs text-muted-foreground leading-relaxed">
                  <strong className="text-foreground/80">Suggested Protocol:</strong> {h.experimental_protocol}
                </div>
              )}

              <div className="flex flex-wrap items-center justify-between gap-3 pt-4 border-t border-border text-xs text-muted-foreground">
                <div className="flex flex-wrap items-center gap-4">
                  <span className="flex items-center gap-1.5 font-semibold text-amber-400">
                    <TestTube className="w-4 h-4" />
                    Opportunity: {Math.round((h.opportunity_score ?? h.confidence ?? 0) * 100)}%
                  </span>
                  {h.domain_distance !== undefined && (
                    <span>Distance: {Math.round(h.domain_distance * 100)}%</span>
                  )}
                  {h.analogy_score !== undefined && (
                    <span>Analogy: {Math.round(h.analogy_score * 100)}%</span>
                  )}
                  {h.white_space_novelty !== undefined && (
                    <span>White-space: {Math.round(h.white_space_novelty * 100)}%</span>
                  )}
                  {h.existing_intersection_count !== undefined && (
                    <span>Existing A∩B: {h.existing_intersection_count.toLocaleString()}</span>
                  )}
                </div>
                <div className="text-[11px]">
                  Citations: {(h.supporting_papers_a?.length || 0) + (h.supporting_papers_b?.length || 0)} bridge papers
                </div>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
