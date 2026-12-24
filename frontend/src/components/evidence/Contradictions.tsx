/** Pairs of claims that disagree, side by side. */
export function Contradictions({ items }: { items: any[] }) {
  return (
    <ul className="space-y-8">
      {items.map((c, i) => (
        <li key={c.id || i} className="border-t pt-6">
          <h3 className="text-xl">{c.description}</h3>
          {c.evidence?.claim_1 && c.evidence?.claim_2 ? (
            <div className="mt-4 grid gap-4 md:grid-cols-2">
              {[c.evidence.claim_1, c.evidence.claim_2].map((claim: any, side) => (
                <blockquote key={side} className={`rounded-2xl p-5 ${side ? 'border bg-other-soft' : 'bg-own-soft'}`}>
                  <p>{claim.text}</p>
                  {claim.source_title && <footer className="mt-3 text-[15px] text-muted-foreground">{claim.source_title}</footer>}
                </blockquote>
              ))}
            </div>
          ) : (
            <p className="mt-2 text-muted-foreground">{String(c.evidence || '')}</p>
          )}
        </li>
      ))}
    </ul>
  )
}
