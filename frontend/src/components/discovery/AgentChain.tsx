import React, { useState } from 'react'
import { Check, ChevronDown, ChevronRight, Loader2, AlertTriangle } from 'lucide-react'

export interface ChainStep {
  step_id: string
  title: string
  status: 'running' | 'done' | 'warning'
  summary?: string
  details?: string[]
  duration_ms?: number
}

interface AgentChainProps {
  steps: ChainStep[]
  isRunning: boolean
}

function formatMs(ms?: number): string {
  if (!ms) return ''
  return ms >= 1000 ? `${(ms / 1000).toFixed(1)}s` : `${ms}ms`
}

export function AgentChain({ steps, isRunning }: AgentChainProps) {
  const [expandedAll, setExpandedAll] = useState(false)
  const [openSteps, setOpenSteps] = useState<Record<string, boolean>>({})

  if (!steps || steps.length === 0) return null

  const totalMs = steps.reduce((acc, s) => acc + (s.duration_ms || 0), 0)
  const showFull = isRunning || expandedAll

  const toggleStep = (id: string) => {
    setOpenSteps((prev) => ({ ...prev, [id]: !prev[id] }))
  }

  return (
    <div className="rounded-xl border border-white/10 bg-[#0d121d] overflow-hidden">
      {/* Compact Header / Collapsed Summary Row */}
      <button
        type="button"
        onClick={() => setExpandedAll((prev) => !prev)}
        className="w-full px-4 py-2.5 flex items-center justify-between gap-3 text-left hover:bg-white/[0.03] transition-colors"
      >
        <div className="flex items-center gap-2.5 min-w-0">
          {isRunning ? (
            <Loader2 className="w-3.5 h-3.5 text-sky-400 animate-spin shrink-0" />
          ) : (
            <span className="w-4 h-4 rounded-full bg-emerald-500/15 text-emerald-400 flex items-center justify-center shrink-0">
              <Check className="w-2.5 h-2.5" strokeWidth={3} />
            </span>
          )}
          <span className="text-xs font-medium text-slate-200 truncate">
            {isRunning
              ? steps.find((s) => s.status === 'running')?.title || 'Working…'
              : `Completed ${steps.length} steps in ${formatMs(totalMs)}`}
          </span>
          {!isRunning && (
            <span className="text-[11px] text-slate-500 truncate hidden sm:inline">
              · {steps[steps.length - 1]?.summary || ''}
            </span>
          )}
        </div>
        <span className="text-[11px] text-slate-400 flex items-center gap-1 shrink-0">
          {showFull ? 'Hide steps' : 'Show steps'}
          {showFull ? <ChevronDown className="w-3.5 h-3.5" /> : <ChevronRight className="w-3.5 h-3.5" />}
        </span>
      </button>

      {/* Vertical Step-by-Step Chain */}
      {showFull && (
        <div className="px-4 pb-3 pt-1 border-t border-white/5">
          <ol className="relative space-y-0.5">
            {steps.map((step, idx) => {
              const isLast = idx === steps.length - 1
              const hasDetails = (step.details?.length || 0) > 0
              const isOpen = Boolean(openSteps[step.step_id])
              return (
                <li key={step.step_id} className="relative pl-6 py-1.5">
                  {/* Vertical connecting line */}
                  {!isLast && (
                    <span
                      className="absolute left-[7px] top-6 bottom-[-6px] w-px bg-white/10"
                      aria-hidden="true"
                    />
                  )}

                  {/* Step status node */}
                  <span className="absolute left-0 top-[9px] w-[15px] h-[15px] flex items-center justify-center">
                    {step.status === 'running' ? (
                      <Loader2 className="w-3.5 h-3.5 text-sky-400 animate-spin" />
                    ) : step.status === 'warning' ? (
                      <AlertTriangle className="w-3.5 h-3.5 text-amber-400" />
                    ) : (
                      <span className="w-2.5 h-2.5 rounded-full bg-emerald-400/90 ring-2 ring-emerald-500/20" />
                    )}
                  </span>

                  <button
                    type="button"
                    disabled={!hasDetails}
                    onClick={() => hasDetails && toggleStep(step.step_id)}
                    className={`w-full text-left flex items-center justify-between gap-3 ${hasDetails ? 'cursor-pointer group' : 'cursor-default'}`}
                  >
                    <div className="min-w-0 flex items-center gap-2 flex-wrap">
                      <span className={`text-xs font-medium ${step.status === 'running' ? 'text-white' : 'text-slate-300 group-hover:text-white'}`}>
                        {step.title}
                      </span>
                      {step.summary && (
                        <span className="text-[11px] text-slate-500 truncate">{step.summary}</span>
                      )}
                    </div>
                    <div className="flex items-center gap-2 shrink-0">
                      {step.duration_ms ? (
                        <span className="text-[10px] font-mono text-slate-500">{formatMs(step.duration_ms)}</span>
                      ) : null}
                      {hasDetails && (
                        isOpen
                          ? <ChevronDown className="w-3 h-3 text-slate-500" />
                          : <ChevronRight className="w-3 h-3 text-slate-500" />
                      )}
                    </div>
                  </button>

                  {isOpen && hasDetails && (
                    <ul className="mt-1.5 pl-3 border-l border-white/10 space-y-1 text-[11px] text-slate-400 font-mono">
                      {step.details!.map((line, i) => (
                        <li key={i} className="leading-relaxed break-words">{line}</li>
                      ))}
                    </ul>
                  )}
                </li>
              )
            })}
          </ol>
        </div>
      )}
    </div>
  )
}
