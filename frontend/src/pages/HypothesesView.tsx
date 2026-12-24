import { FieldTag, Empty, NeedsTopic, Page } from '@/components/ui/kit'
import { capitalise } from '@/components/discovery/types'
import { useSessionStore } from '@/store/useSessionStore'

export function HypothesesView() {
  const { packages } = useSessionStore()
  if (!packages) return <NeedsTopic title="Ideas" what="Every idea the agents keep is listed here, with its question and first experiment." />
  const ideas: any[] = packages.crossDomainPackage?.opportunities || packages.hypothesisPackage?.hypotheses || []

  return (
    <Page title="Ideas" intro="Every idea the agents kept, best first.">
      {ideas.length === 0 && <Empty title="No ideas were kept">The agents rejected every field for this topic.</Empty>}
      <ol>
        {ideas.map((h, i) => (
          <li key={h.id || i} className="grid gap-x-8 gap-y-3 border-t py-7 md:grid-cols-[5rem_minmax(0,1fr)]">
            <span className="font-display text-5xl font-medium tabular-nums" aria-label={`Score ${Math.round((h.opportunity_score ?? h.confidence ?? 0) * 100)} of 100`}>
              {Math.round((h.opportunity_score ?? h.confidence ?? 0) * 100)}
            </span>
            <div className="min-w-0 space-y-3">
              <div className="flex flex-wrap gap-2">
                <FieldTag side="topic">{h.domain_a}</FieldTag>
                <FieldTag side="other">{h.domain_b}</FieldTag>
              </div>
              <h2 className="text-2xl">{capitalise(h.new_field || h.title || '')}</h2>
              <p className="max-w-3xl">{h.hypothesis || h.premise || h.summary}</p>
              {h.research_question && <p className="max-w-3xl"><strong>Question:</strong> {h.research_question}</p>}
              {h.experimental_protocol && <p className="max-w-3xl"><strong>First experiment:</strong> {h.experimental_protocol}</p>}
              <p className="text-[15px] text-muted-foreground">
                {h.existing_intersection_count == null
                  ? 'Existing joint work: unknown'
                  : `Existing joint work: ${h.existing_intersection_count.toLocaleString()} papers`}
              </p>
            </div>
          </li>
        ))}
      </ol>
    </Page>
  )
}
