import { CorrelationGraph } from '@/components/graph/CorrelationGraph'
import { NeedsTopic, Page } from '@/components/ui/kit'
import { useSessionStore } from '@/store/useSessionStore'

export function KnowledgeGraph() {
  const { packages, setInspectorNode } = useSessionStore()
  if (!packages?.correlationPackage) return <NeedsTopic title="Map" what="Your topic and the fields around it are drawn here as a map you can move." />
  const { nodes, edges } = packages.correlationPackage.knowledge_graph

  return (
    <Page title="Map" intro={`${nodes.length} fields and papers, ${edges.length} links. Drag to move around; click anything for details.`}>
      <div className="h-[calc(100svh-19rem)] min-h-80 overflow-hidden rounded-3xl border">
        <CorrelationGraph nodes={nodes} edges={edges} onNodeSelect={(node) => node && setInspectorNode({ ...node, ...node.properties })} />
      </div>
    </Page>
  )
}
