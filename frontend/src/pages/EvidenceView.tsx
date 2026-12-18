import React from 'react'
import { useSessionStore } from '../store/useSessionStore'
import { AlertTriangle, ThumbsUp, Scale, ArrowRightLeft } from 'lucide-react'

export function EvidenceView() {
  const { packages, setInspectorNode } = useSessionStore()

  if (!packages?.evidencePackage) {
    return (
      <div className="flex h-full items-center justify-center p-12 text-center text-slate-500 font-medium">
        <div className="glass p-6 rounded-2xl border border-white/5 shadow-xl">
          Run a cross-domain session to extract real evidence chains.
        </div>
      </div>
    )
  }

  const {
    claims = [],
    contradictions = [],
    limitation_method_pairs = [],
  } = packages.evidencePackage

  return (
    <div className="max-w-7xl mx-auto space-y-12 pb-24 p-4 relative">
      <header className="border-b border-white/5 pb-6">
        <h1 className="text-4xl font-extrabold text-white tracking-tight mb-2">Evidence Intelligence</h1>
        <p className="text-base text-slate-400">
          Extracted <span className="text-cyan-400 font-bold">{claims.length} real claims</span>,{' '}
          <span className="text-amber-400 font-bold">{limitation_method_pairs.length} limitation→method transfers</span>, and{' '}
          <span className="text-rose-400 font-bold">{contradictions.length} contradictions</span>.
        </p>
      </header>

      {/* Limitation -> Method Cross-Domain Transfers */}
      {limitation_method_pairs.length > 0 && (
        <section className="space-y-4">
          <h2 className="text-2xl font-bold flex items-center gap-3 text-amber-400">
            <ArrowRightLeft className="w-5 h-5" />
            Cross-Domain Limitation → Method Matches
          </h2>
          <div className="grid grid-cols-1 gap-4">
            {limitation_method_pairs.map((pair: any, idx: number) => (
              <div key={pair.id || idx} className="p-6 rounded-2xl border border-amber-500/20 bg-amber-500/5 space-y-3">
                <div className="flex items-center justify-between gap-3">
                  <span className="text-xs font-bold uppercase tracking-wider text-amber-300">
                    Shared Mechanism: {pair.shared_mechanism}
                  </span>
                  <span className="text-xs font-bold text-amber-400">{Math.round((pair.score || 0) * 100)}% fit</span>
                </div>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                  <div className="p-4 rounded-xl bg-black/20 border border-white/5">
                    <div className="text-[10px] font-bold uppercase tracking-wider text-rose-400 mb-1">
                      Limitation in {pair.source_domain}
                    </div>
                    <p className="text-sm text-slate-200">{pair.limitation_text}</p>
                    <p className="text-[11px] text-slate-500 mt-2 truncate">{pair.limitation_paper_title}</p>
                  </div>
                  <div className="p-4 rounded-xl bg-black/20 border border-white/5">
                    <div className="text-[10px] font-bold uppercase tracking-wider text-emerald-400 mb-1">
                      Method in {pair.target_domain}
                    </div>
                    <p className="text-sm text-slate-200">{pair.method_text}</p>
                    <p className="text-[11px] text-slate-500 mt-2 truncate">{pair.method_paper_title}</p>
                  </div>
                </div>
              </div>
            ))}
          </div>
        </section>
      )}

      {/* Contradictions */}
      {contradictions.length > 0 && (
        <section className="space-y-4">
          <h2 className="text-2xl font-bold flex items-center gap-3 text-rose-400">
            <AlertTriangle className="w-5 h-5" />
            Contradictions Detected
          </h2>
          <div className="grid grid-cols-1 gap-4">
            {contradictions.map((c: any, idx: number) => {
              const hasPair = typeof c.evidence === 'object' && c.evidence?.claim_1 && c.evidence?.claim_2
              return (
                <div
                  key={c.id || idx}
                  className="p-6 rounded-2xl border border-rose-500/20 bg-rose-500/5 cursor-pointer space-y-4"
                  onClick={() => setInspectorNode({ ...c, type: 'Contradiction' })}
                >
                  <h4 className="text-lg font-bold text-rose-100">{c.description}</h4>
                  {hasPair ? (
                    <div className="flex flex-col md:flex-row gap-4">
                      <div className="flex-1 p-4 rounded-xl bg-black/20 border border-rose-500/10">
                        <span className="text-[10px] font-bold text-rose-400 uppercase block mb-1">Claim 1</span>
                        <p className="text-sm text-slate-300">{c.evidence.claim_1.text}</p>
                      </div>
                      <div className="flex items-center justify-center">
                        <Scale className="w-5 h-5 text-rose-400" />
                      </div>
                      <div className="flex-1 p-4 rounded-xl bg-black/20 border border-rose-500/10">
                        <span className="text-[10px] font-bold text-rose-400 uppercase block mb-1">Claim 2</span>
                        <p className="text-sm text-slate-300">{c.evidence.claim_2.text}</p>
                      </div>
                    </div>
                  ) : (
                    <p className="text-sm text-slate-300">{String(c.evidence || '')}</p>
                  )}
                </div>
              )
            })}
          </div>
        </section>
      )}

      {/* Claims Grid */}
      <section className="space-y-4">
        <h2 className="text-2xl font-bold flex items-center gap-3 text-white">
          <ThumbsUp className="w-5 h-5 text-cyan-400" />
          Extracted Claims
        </h2>
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {claims.map((claim: any, idx: number) => (
            <div
              key={claim.id || idx}
              className="p-5 rounded-2xl glass-card card-hover cursor-pointer flex flex-col gap-2"
              onClick={() => setInspectorNode({ ...claim, type: 'Claim' })}
            >
              <div className="flex items-center justify-between gap-2">
                <span className="rounded px-2 py-0.5 text-[10px] font-bold uppercase bg-white/5 border border-white/10 text-slate-300">
                  {claim.type}
                </span>
                {claim.domain && <span className="text-[10px] text-cyan-400 truncate">{claim.domain}</span>}
              </div>
              <p className="text-sm text-slate-300 leading-relaxed line-clamp-5 flex-1">{claim.text}</p>
              {claim.source_title && (
                <p className="text-[11px] text-slate-500 truncate pt-2 border-t border-white/5">{claim.source_title}</p>
              )}
            </div>
          ))}
        </div>
      </section>
    </div>
  )
}
