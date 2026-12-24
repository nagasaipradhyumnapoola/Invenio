import { Contradictions } from '@/components/evidence/Contradictions'
import { Empty, NeedsTopic, Page } from '@/components/ui/kit'
import { useSessionStore } from '@/store/useSessionStore'

export function ContradictionsView() {
  const { packages, radarResult } = useSessionStore()
  if (!packages?.evidencePackage) return <NeedsTopic title="Disagreements" what="Papers that contradict each other are shown side by side here." />
  const items: any[] = packages.evidencePackage.contradictions || []

  return (
    <Page title="Disagreements" intro="Papers that contradict each other are often where a new idea is needed.">
      {items.length ? (
        <Contradictions items={items} />
      ) : radarResult ? (
        <Empty title="Not checked for this topic">Only the research copilot compares claims for contradictions. Run your topic there to check.</Empty>
      ) : (
        <Empty title="No contradictions found">None of the claims in these papers clearly disagree.</Empty>
      )}
    </Page>
  )
}
