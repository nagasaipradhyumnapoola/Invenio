import React from 'react'
import { Virtuoso } from 'react-virtuoso'
import { useSessionStore } from '../store/useSessionStore'
import { FileText, ExternalLink, Calendar, Users } from 'lucide-react'

function formatAuthors(authors: any): string {
  if (!Array.isArray(authors) || authors.length === 0) return 'Unknown authors'
  const names = authors.slice(0, 3).map((a: any) => (typeof a === 'string' ? a : a?.name || 'Unknown'))
  return names.join(', ') + (authors.length > 3 ? ' et al.' : '')
}

export function PaperView() {
  const { packages, setInspectorNode } = useSessionStore()

  if (!packages?.researchPackage) {
    return (
      <div className="p-12 text-center text-muted-foreground">
        Run a cross-domain research session from the Dashboard or Copilot tab to view papers.
      </div>
    )
  }

  const papers = packages.researchPackage.papers || []

  return (
    <div className="max-w-5xl mx-auto space-y-6 h-[calc(100vh-8rem)] flex flex-col">
      <header className="shrink-0 animate-in fade-in slide-in-from-bottom-4 duration-500">
        <h1 className="text-3xl font-bold text-gradient-premium">Research Papers</h1>
        <p className="text-muted-foreground">
          Retrieved {papers.length} real publications across both domains and their intersection.
        </p>
      </header>

      <div className="flex-1 rounded-2xl shadow-sm glass-card overflow-hidden animate-in fade-in slide-in-from-bottom-8 duration-700 delay-150 fill-mode-both">
        <Virtuoso
          style={{ height: '100%' }}
          data={papers}
          itemContent={(_, paper: any) => {
            const side = paper.domain_side || 'A'
            const badgeClass =
              side === 'B'
                ? 'bg-violet-500/15 text-violet-300 border-violet-500/30'
                : side === 'bridge'
                ? 'bg-emerald-500/15 text-emerald-300 border-emerald-500/30'
                : 'bg-cyan-500/15 text-cyan-300 border-cyan-500/30'
            const year = paper.year ?? paper.publication_year ?? 'Unknown'
            return (
              <div
                className="p-6 border-b border-white/5 hover:bg-white/5 cursor-pointer transition-colors group"
                onClick={() => setInspectorNode({ ...paper, type: 'Paper' })}
              >
                <div className="flex items-start justify-between gap-4">
                  <div className="space-y-2 min-w-0">
                    <div className="flex items-center gap-2 flex-wrap">
                      <span className={`text-[10px] font-bold uppercase tracking-wider px-2 py-0.5 rounded-full border ${badgeClass}`}>
                        {paper.domain_label || (side === 'B' ? 'Domain B' : side === 'bridge' ? 'Intersection' : 'Domain A')}
                      </span>
                      <span className="text-[10px] uppercase tracking-wider text-muted-foreground">
                        {paper.source || paper.source_provider}
                      </span>
                    </div>
                    <h3 className="font-semibold text-lg text-primary">{paper.title}</h3>
                    <div className="flex flex-wrap items-center gap-4 text-xs text-muted-foreground">
                      <span className="flex items-center gap-1">
                        <Users className="w-3 h-3" /> {formatAuthors(paper.authors)}
                      </span>
                      <span className="flex items-center gap-1">
                        <Calendar className="w-3 h-3" /> {year}
                      </span>
                      <span className="flex items-center gap-1">
                        Citations: {paper.citation_count ?? 0}
                      </span>
                    </div>
                    <p className="text-sm text-foreground line-clamp-2 mt-2">
                      {paper.abstract || 'No abstract available from provider.'}
                    </p>
                  </div>
                  <div className="shrink-0 flex space-x-2">
                    {paper.pdf_url && (
                      <a
                        href={paper.pdf_url}
                        target="_blank"
                        rel="noreferrer"
                        className="p-2 bg-secondary text-secondary-foreground rounded-md hover:bg-secondary/80"
                        onClick={(e) => e.stopPropagation()}
                      >
                        <FileText className="w-4 h-4" />
                      </a>
                    )}
                    {paper.url && (
                      <a
                        href={paper.url}
                        target="_blank"
                        rel="noreferrer"
                        className="p-2 border rounded-md hover:bg-muted"
                        onClick={(e) => e.stopPropagation()}
                      >
                        <ExternalLink className="w-4 h-4" />
                      </a>
                    )}
                  </div>
                </div>
              </div>
            )
          }}
        />
      </div>
    </div>
  )
}
