import { FieldTag, NeedsTopic, Page, sideOf, type Side } from '@/components/ui/kit'
import { useSessionStore } from '@/store/useSessionStore'

export function AuthorsView() {
  const { packages } = useSessionStore()
  if (!packages?.researchPackage) return <NeedsTopic title="People" what="Everyone who wrote the papers behind your ideas is listed here." />

  const people = new Map<string, { papers: number; fields: Map<string, Side> }>()
  for (const p of packages.researchPackage.papers || []) {
    for (const a of p.authors || []) {
      const name = typeof a === 'string' ? a : a?.name
      if (!name) continue
      const entry = people.get(name) || { papers: 0, fields: new Map() }
      entry.papers += 1
      if (p.domain_label) entry.fields.set(p.domain_label, sideOf(p.domain_side))
      people.set(name, entry)
    }
  }
  const rows = [...people].sort((x, y) => y[1].papers - x[1].papers || x[0].localeCompare(y[0]))

  return (
    <Page title="People" intro={`${rows.length} authors of the papers behind your ideas, most papers first.`}>
      <ul className="grid gap-x-10 sm:grid-cols-2 lg:grid-cols-3">
        {rows.map(([name, { papers, fields }]) => (
          <li key={name} className="min-w-0 border-t py-4">
            <p className="font-semibold">{name}{papers > 1 && <span className="font-normal text-muted-foreground">, {papers} papers</span>}</p>
            <div className="mt-1.5 flex flex-wrap gap-1.5">{[...fields].map(([f, side]) => <FieldTag key={f} side={side}>{f}</FieldTag>)}</div>
          </li>
        ))}
      </ul>
    </Page>
  )
}
