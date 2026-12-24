import { Handle, Position } from '@xyflow/react'

interface NodeProps {
  data: { label: string; group: string; properties?: any }
}

function Handles() {
  return (
    <>
      <Handle type="target" position={Position.Top} className="!opacity-0" />
      <Handle type="source" position={Position.Bottom} className="!opacity-0" />
    </>
  )
}

export function PaperNode({ data }: NodeProps) {
  return (
    <div className={`w-56 rounded-xl px-4 py-3 text-foreground ${data.properties?.side === 'B' ? 'border bg-other-soft' : 'bg-own-soft'}`}>
      <Handles />
      <div className="line-clamp-2 text-[15px] font-semibold leading-snug">{data.label}</div>
      {data.properties?.domain && <div className="mt-1 truncate text-sm text-muted-foreground">{data.properties.domain}</div>}
    </div>
  )
}

export function DomainNode({ data }: NodeProps) {
  const other = data.properties?.side === 'B'
  return (
    <div className={`grid size-40 place-content-center rounded-full p-4 text-center ${other ? 'bg-other text-other-foreground' : 'bg-own text-own-foreground'}`}>
      <Handles />
      <div className="font-display text-xl font-medium leading-tight">{data.label}</div>
      {data.properties?.paper_count != null && <div className="mt-1 text-sm">{data.properties.paper_count} papers</div>}
    </div>
  )
}

export function TopicNode({ data }: NodeProps) {
  return (
    <div className="max-w-56 rounded-full border border-ember/50 bg-other px-5 py-3 text-center text-other-foreground">
      <Handles />
      <div className="font-display text-lg font-medium leading-tight">{data.label}</div>
    </div>
  )
}

export const customNodeTypes = { paper: PaperNode, domain: DomainNode, topic: TopicNode }
