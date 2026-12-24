import { Handle, Position } from '@xyflow/react'
import { Check, Loader2, X } from 'lucide-react'
import { IWorkflowNodeState } from '@/types'

const LOOK: Record<string, string> = {
  pending: 'bg-muted text-muted-foreground',
  running: 'border border-ember bg-other',
  completed: 'bg-own text-own-foreground',
  failed: 'bg-destructive text-destructive-foreground',
}

export function WorkflowNode({ data }: { data: IWorkflowNodeState }) {
  return (
    <div className={`relative w-64 rounded-2xl px-5 py-4 ${LOOK[data.status] || LOOK.pending}`}>
      <Handle type="target" position={Position.Top} className="!opacity-0" />
      <div className="flex items-center justify-between gap-3">
        <h3 className="truncate text-lg">{data.label}</h3>
        {data.status === 'running' && <Loader2 className="size-5 shrink-0 animate-spin" aria-label="Working" />}
        {data.status === 'completed' && <Check className="size-5 shrink-0" strokeWidth={3} aria-label="Done" />}
        {data.status === 'failed' && <X className="size-5 shrink-0" strokeWidth={3} aria-label="Failed" />}
      </div>
      <p className="text-sm">
        {data.status === 'pending' ? 'Waiting' : data.status === 'running' ? 'Working' : data.status === 'failed' ? 'Failed' : `Done in ${((data.execution_ms || 0) / 1000).toFixed(1)} s`}
      </p>
      <Handle type="source" position={Position.Bottom} className="!opacity-0" />
    </div>
  )
}
