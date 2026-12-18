import { Handle, Position } from '@xyflow/react'
import { motion } from 'framer-motion'
import { FileText, Sparkles, Compass } from 'lucide-react'

interface NodeProps {
  data: {
    label: string
    group: string
    properties?: any
  }
}

export function PaperNode({ data }: NodeProps) {
  const citationCount = data.properties?.citations || 0
  const side = data.properties?.side || 'A'
  const isDomainB = side === 'B'

  return (
    <motion.div
      whileHover={{ scale: 1.04 }}
      className={`px-4 py-2 rounded-lg border-2 shadow-sm bg-card text-card-foreground flex items-center gap-3 w-[230px]
        ${isDomainB ? 'border-violet-500/50' : 'border-cyan-500/50'}`}
    >
      <Handle type="target" position={Position.Top} className="!w-2 !h-2 !bg-primary" />
      <div className={`p-2 rounded-md ${isDomainB ? 'bg-violet-500/15 text-violet-400' : 'bg-cyan-500/15 text-cyan-400'}`}>
        <FileText className="w-4 h-4" />
      </div>
      <div className="flex-1 min-w-0">
        <div className="text-[10px] uppercase tracking-wider font-semibold text-muted-foreground truncate">
          {data.properties?.domain || (isDomainB ? 'Domain B' : 'Domain A')}
        </div>
        <div className="text-xs font-bold truncate" title={data.label}>{data.label}</div>
        <div className="text-[10px] text-muted-foreground">{citationCount} citations</div>
      </div>
      <Handle type="source" position={Position.Bottom} className="!w-2 !h-2 !bg-primary" />
    </motion.div>
  )
}

export function DomainNode({ data }: NodeProps) {
  const isDomainB = data.properties?.side === 'B'
  return (
    <motion.div
      whileHover={{ scale: 1.06 }}
      className={`px-5 py-3 rounded-2xl border-2 shadow-lg flex items-center gap-3 min-w-[200px]
        ${isDomainB
          ? 'bg-violet-950/90 border-violet-400/70 text-violet-100'
          : 'bg-cyan-950/90 border-cyan-400/70 text-cyan-100'}`}
    >
      <Handle type="target" position={Position.Top} className="!w-2 !h-2 !bg-white" />
      <Compass className="w-5 h-5 shrink-0" />
      <div>
        <div className="text-[10px] uppercase tracking-widest opacity-80">
          {isDomainB ? 'Domain B' : 'Domain A'}
        </div>
        <div className="text-sm font-extrabold">{data.label}</div>
        <div className="text-[10px] opacity-75">{data.properties?.paper_count ?? 0} papers</div>
      </div>
      <Handle type="source" position={Position.Bottom} className="!w-2 !h-2 !bg-white" />
    </motion.div>
  )
}

export function MechanismNode({ data }: NodeProps) {
  return (
    <motion.div
      whileHover={{ scale: 1.05 }}
      className="px-4 py-2.5 rounded-xl border-2 border-amber-400/70 bg-amber-950/85 text-amber-100 shadow-lg flex items-center gap-2.5 min-w-[200px]"
    >
      <Handle type="target" position={Position.Top} className="!w-2 !h-2 !bg-amber-400" />
      <Sparkles className="w-4 h-4 text-amber-300 shrink-0" />
      <div className="min-w-0">
        <div className="text-[9px] uppercase tracking-widest text-amber-300/90">Shared Mechanism</div>
        <div className="text-xs font-bold truncate" title={data.label}>{data.label}</div>
      </div>
      <Handle type="source" position={Position.Bottom} className="!w-2 !h-2 !bg-amber-400" />
    </motion.div>
  )
}

export const customNodeTypes = {
  paper: PaperNode,
  domain: DomainNode,
  topic: MechanismNode,
}
