import { Contradictions } from '@/components/evidence/Contradictions'
import { Empty, FieldTag, NeedsTopic, Page } from '@/components/ui/kit'
import { useSessionStore } from '@/store/useSessionStore'

export function EvidenceView() {
  const { packages } = useSessionStore()
  if (!packages?.evidencePackage) return <NeedsTopic title="Evidence" what="The exact sentences from papers that support each idea are quoted here." />
  const { claims = [], contradictions = [], limitation_method_pairs: transfers = [] } = packages.evidencePackage
  const topic = packages.crossDomainPackage?.domain_a

  return (
    <Page title="Evidence" intro="Sentences taken from the papers, unedited. Papers without an abstract show only their title.">
      <div className="space-y-14">
        {transfers.length > 0 && (
          <section>
            <h2 className="mb-4 text-2xl">A limitation here, a method there</h2>
            <ul className="space-y-5">
              {transfers.map((pair: any, i: number) => (
                <li key={pair.id || i} className="grid overflow-hidden rounded-2xl border md:grid-cols-2">
                  <div className="bg-own-soft p-5">
                    <p className="font-semibold">Stuck in {pair.source_domain}</p>
                    <p className="mt-2">{pair.limitation_text}</p>
                    <p className="mt-3 text-[15px] text-muted-foreground">{pair.limitation_paper_title}</p>
                  </div>
                  <div className="bg-other-soft p-5">
                    <p className="font-semibold">Done in {pair.target_domain}</p>
                    <p className="mt-2">{pair.method_text}</p>
                    <p className="mt-3 text-[15px] text-muted-foreground">{pair.method_paper_title}</p>
                  </div>
                </li>
              ))}
            </ul>
          </section>
        )}
        {contradictions.length > 0 && (
          <section>
            <h2 className="mb-4 text-2xl">Claims that disagree</h2>
            <Contradictions items={contradictions} />
          </section>
        )}
        <section>
          <h2 className="mb-4 text-2xl">Quoted claims</h2>
          {claims.length === 0 && <Empty title="No sentences could be quoted">The papers found for this topic have no usable abstracts.</Empty>}
          <ul className="gap-10 md:columns-2">
            {claims.map((claim: any, i: number) => (
              <li key={claim.id || i} className="mb-8 break-inside-avoid border-t pt-5">
                {claim.domain && <FieldTag side={claim.domain === topic ? 'topic' : 'other'}>{claim.domain}</FieldTag>}
                <p className="mt-3 text-lg leading-relaxed"><mark className="box-decoration-clone px-0.5">{claim.text}</mark></p>
                {claim.source_title && claim.source_title !== claim.text && <p className="mt-2 text-[15px] text-muted-foreground">{claim.source_title}</p>}
              </li>
            ))}
          </ul>
        </section>
      </div>
    </Page>
  )
}
