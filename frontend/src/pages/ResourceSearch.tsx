import { useQuery } from '@tanstack/react-query'
import { Loader2 } from 'lucide-react'
import { useEffect, useState } from 'react'
import { Empty, Notice, OutLink, Page } from '@/components/ui/kit'
import { searchDatasets, searchRepositories } from '@/lib/api'
import { useSessionStore } from '@/store/useSessionStore'

interface Resource {
  id: string
  name: string
  description?: string
  url: string
  facts: string[]
}

interface ResourceSearchProps {
  title: string
  source: string
  noun: string
  load: (term: string) => Promise<{ items: Resource[]; warning?: string }>
}

const count = (n: number | undefined, noun: string) => (n == null ? '' : `${n.toLocaleString()} ${noun}`)

function ResourceSearch({ title, source, noun, load }: ResourceSearchProps) {
  const { query, packages } = useSessionStore()
  const topic = packages?.crossDomainPackage?.domain_a || query || 'machine learning'
  const [draft, setDraft] = useState(topic)
  const [term, setTerm] = useState(topic)
  useEffect(() => { setDraft(topic); setTerm(topic) }, [topic])

  const { data, isFetching, error } = useQuery({ queryKey: [noun, term], queryFn: () => load(term), retry: false, staleTime: 300_000 })

  return (
    <Page title={title} intro={`Searched live on ${source}.`}>
      <form className="mb-8 flex max-w-xl gap-3" onSubmit={(e) => { e.preventDefault(); if (draft.trim()) setTerm(draft.trim()) }}>
        <label className="sr-only" htmlFor="resource-search">Search {noun}</label>
        <input id="resource-search" className="field" value={draft} onChange={(e) => setDraft(e.target.value)} />
        <button className="btn btn-primary" disabled={isFetching}>{isFetching && <Loader2 className="size-4 animate-spin" />} Search</button>
      </form>
      {error && <Notice tone="error">{source} could not be searched: {error.message}</Notice>}
      {data?.warning && <Notice>{data.warning}</Notice>}
      {data && !data.items.length && !data.warning && <Empty title={`No ${noun} for "${term}"`}>Try a shorter or more general phrase.</Empty>}
      <ul className="mt-2">
        {data?.items.map((item) => (
          <li key={item.id} className="grid gap-x-8 gap-y-1 border-t py-5 md:grid-cols-[minmax(0,1fr)_14rem]">
            <div className="min-w-0">
              <OutLink href={item.url} className="break-words text-lg">{item.name}</OutLink>
              {item.description && <p className="mt-1 line-clamp-2 break-words text-muted-foreground">{item.description}</p>}
            </div>
            <p className="text-[15px] tabular-nums md:text-right">{item.facts.filter(Boolean).join(', ')}</p>
          </li>
        ))}
      </ul>
    </Page>
  )
}

export const Datasets = () => (
  <ResourceSearch
    title="Datasets"
    source="Hugging Face"
    noun="datasets"
    load={async (term) => {
      const res = await searchDatasets(term, 12)
      return { warning: res.error, items: (res.datasets || []).map((d: any) => ({ ...d, facts: [count(d.downloads, 'downloads'), count(d.likes, 'likes')] })) }
    }}
  />
)

export const Repositories = () => (
  <ResourceSearch
    title="Code"
    source="GitHub"
    noun="repositories"
    load={async (term) => {
      const res = await searchRepositories(term, 12)
      return { warning: res.error, items: (res.repositories || []).map((r: any) => ({ ...r, facts: [r.language, count(r.stars, 'stars'), count(r.forks, 'forks')] })) }
    }}
  />
)
