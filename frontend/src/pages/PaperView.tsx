import { FieldTag, NeedsTopic, OutLink, Page, sideOf } from '@/components/ui/kit'
import { useSessionStore } from '@/store/useSessionStore'
import { useState } from 'react'

const PAGE_SIZE = 30

function authorLine(authors: any): string {
  if (!Array.isArray(authors) || !authors.length) return 'Authors not listed'
  const names = authors.slice(0, 3).map((a: any) => (typeof a === 'string' ? a : a?.name || 'Unknown'))
  return names.join(', ') + (authors.length > 3 ? ' and others' : '')
}

export function PaperView() {
  const { packages } = useSessionStore()
  const [filter, setFilter] = useState('')
  const [shown, setShown] = useState(PAGE_SIZE)
  if (!packages?.researchPackage) return <NeedsTopic title="Papers" what="The papers found in your topic and in every other field are collected here." />

  const papers: any[] = packages.researchPackage.papers || []
  const needle = filter.toLowerCase().trim()
  const matches = papers.filter((p) => !needle || `${p.title} ${p.domain_label} ${p.abstract}`.toLowerCase().includes(needle))

  return (
    <Page title="Papers" intro={`${papers.length} papers. Pale tags mark your topic, dark tags mark other fields.`}>
      <label htmlFor="paper-filter" className="sr-only">Filter papers</label>
      <input id="paper-filter" className="field mb-6 max-w-md" placeholder="Filter by word or field" value={filter} onChange={(e) => { setFilter(e.target.value); setShown(PAGE_SIZE) }} />
      {!matches.length && <p className="text-muted-foreground">No papers contain "{filter}".</p>}
      <ul>
        {matches.slice(0, shown).map((p) => (
          <li key={p.id} className="grid gap-x-8 gap-y-2 border-t py-6 md:grid-cols-[5rem_minmax(0,1fr)]">
            <span className="font-display text-2xl font-medium tabular-nums">{p.year ?? p.publication_year ?? 'n.d.'}</span>
            <div className="min-w-0">
              {p.domain_label && <FieldTag side={sideOf(p.domain_side)}>{p.domain_label}</FieldTag>}
              <h2 className="mt-2 text-xl leading-snug"><OutLink href={p.url} className="!text-foreground">{p.title}</OutLink></h2>
              <p className="mt-1 text-[15px] text-muted-foreground">{authorLine(p.authors)}{p.journal && `. ${p.journal}`}</p>
              {p.abstract && (
                <details className="mt-2">
                  <summary className="cursor-pointer text-[15px] font-semibold">Abstract</summary>
                  <p className="mt-1 max-w-3xl">{p.abstract}</p>
                </details>
              )}
              {p.pdf_url && <p className="mt-2 text-[15px]"><OutLink href={p.pdf_url}>PDF</OutLink></p>}
            </div>
          </li>
        ))}
      </ul>
      {shown < matches.length && <button type="button" className="btn btn-plain mt-4" onClick={() => setShown(shown + PAGE_SIZE)}>Show {Math.min(PAGE_SIZE, matches.length - shown)} more</button>}
    </Page>
  )
}
