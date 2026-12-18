import React from 'react'

interface RadarNode {
  id: string
  label: string
  subtitle?: string
  role: 'seed' | 'possibility'
  discipline_group?: string
  x: number
  y: number
  score: number
  maturity_stage?: string
  mechanism_label?: string
}

interface RadarEdge {
  id: string
  source: string
  target: string
  label: string
  weight: number
}

interface Props {
  nodes: RadarNode[]
  edges: RadarEdge[]
  selectedId: string | null
  onSelect: (nodeId: string) => void
}

const STAGE_COLOR: Record<string, string> = {
  'white-space': '#34d399',
  emerging: '#fbbf24',
  active: '#38bdf8',
  saturated: '#a78bfa',
}

export function PossibilityConstellation({ nodes, edges, selectedId, onSelect }: Props) {
  if (!nodes || nodes.length === 0) return null

  const nodeMap = new Map(nodes.map((n) => [n.id, n]))
  const vw = 960
  const vh = nodes.length > 9 ? 620 : 520
  const cx = vw / 2
  const cy = vh / 2

  // Compute guaranteed non-overlapping ring positions (uses 2 concentric rings when > 8 possibilities!)
  const posMap = new Map<string, { x: number; y: number }>()
  const seedNode = nodes.find((n) => n.role === 'seed')
  const possNodes = nodes.filter((n) => n.role !== 'seed')
  if (seedNode) posMap.set(seedNode.id, { x: cx, y: cy })

  if (possNodes.length <= 8) {
    possNodes.forEach((n, i) => {
      const ang = -Math.PI / 2 + (2 * Math.PI * i) / Math.max(1, possNodes.length)
      posMap.set(n.id, { x: cx + 335 * Math.cos(ang), y: cy + 195 * Math.sin(ang) })
    })
  } else {
    const inner = possNodes.slice(0, 6)
    const outer = possNodes.slice(6)
    inner.forEach((n, i) => {
      const ang = -Math.PI / 2 + (2 * Math.PI * i) / inner.length
      posMap.set(n.id, { x: cx + 230 * Math.cos(ang), y: cy + 140 * Math.sin(ang) })
    })
    outer.forEach((n, i) => {
      const ang = -Math.PI / 2 + Math.PI / outer.length + (2 * Math.PI * i) / Math.max(1, outer.length)
      posMap.set(n.id, { x: cx + 385 * Math.cos(ang), y: cy + 252 * Math.sin(ang) })
    })
  }

  const pos = (n: RadarNode) => posMap.get(n.id) || { x: cx, y: cy }

  return (
    <div className="w-full rounded-2xl border border-white/10 bg-[#0b101b]/90 p-4 overflow-hidden">
      <div className="flex flex-wrap items-center justify-between gap-2 mb-2 px-1">
        <div>
          <h3 className="text-xs font-bold uppercase tracking-wider text-cyan-400">
            Interdisciplinary Possibility Constellation
          </h3>
          <p className="text-[11px] text-slate-400">
            Click any distant field node to inspect how it connects and what new topic it could lead to.
          </p>
        </div>
        <div className="flex items-center gap-3 text-[10px] text-slate-400">
          <span className="flex items-center gap-1"><span className="w-2 h-2 rounded-full bg-emerald-400" /> White-space</span>
          <span className="flex items-center gap-1"><span className="w-2 h-2 rounded-full bg-amber-400" /> Emerging</span>
          <span className="flex items-center gap-1"><span className="w-2 h-2 rounded-full bg-sky-400" /> Active</span>
          <span className="flex items-center gap-1"><span className="w-2 h-2 rounded-full bg-violet-400" /> Saturated</span>
        </div>
      </div>

      <svg viewBox={`0 0 ${vw} ${vh}`} className="w-full h-auto max-h-[460px] select-none">
        {/* Subtle concentric rings */}
        <circle cx={cx} cy={cy} r={120} fill="none" stroke="rgba(255,255,255,0.04)" strokeDasharray="4 6" />
        <ellipse cx={cx} cy={cy} rx={335} ry={195} fill="none" stroke="rgba(255,255,255,0.06)" strokeDasharray="4 6" />

        {/* Edges */}
        {edges.map((e) => {
          const src = nodeMap.get(e.source)
          const tgt = nodeMap.get(e.target)
          if (!src || !tgt) return null
          const p1 = pos(src)
          const p2 = pos(tgt)
          const isSel = selectedId === tgt.id
          const color = STAGE_COLOR[tgt.maturity_stage || 'emerging'] || '#38bdf8'
          const mx = (p1.x + p2.x) / 2
          const my = (p1.y + p2.y) / 2
          return (
            <g key={e.id}>
              <line
                x1={p1.x}
                y1={p1.y}
                x2={p2.x}
                y2={p2.y}
                stroke={isSel ? color : 'rgba(148,163,184,0.32)'}
                strokeWidth={isSel ? 3 : 1.75}
              />
              <rect
                x={mx - 62}
                y={my - 10}
                width={124}
                height={20}
                rx={10}
                fill="#0b101b"
                stroke={isSel ? color : 'rgba(255,255,255,0.12)'}
              />
              <text
                x={mx}
                y={my + 3.5}
                textAnchor="middle"
                fontSize={9.5}
                fill={isSel ? '#ffffff' : '#cbd5e1'}
              >
                {(e.label || 'Bridge').slice(0, 21)}
              </text>
            </g>
          )
        })}

        {/* Nodes rendered as clean non-overlapping pill cards */}
        {nodes.map((n) => {
          const { x, y } = pos(n)
          if (n.role === 'seed') {
            return (
              <g key={n.id}>
                <rect
                  x={x - 95}
                  y={y - 34}
                  width={190}
                  height={68}
                  rx={18}
                  fill="#0e2438"
                  stroke="#38bdf8"
                  strokeWidth={2.5}
                />
                <text x={x} y={y - 10} textAnchor="middle" fontSize={9.5} fill="#7dd3fc" fontWeight={700} letterSpacing="0.08em">
                  YOUR TOPIC
                </text>
                <text x={x} y={y + 8} textAnchor="middle" fontSize={13} fill="#ffffff" fontWeight={800}>
                  {n.label.length > 22 ? n.label.slice(0, 21) + '…' : n.label}
                </text>
                <text x={x} y={y + 23} textAnchor="middle" fontSize={9.5} fill="#94a3b8">
                  {(n.subtitle || '').slice(0, 26)}
                </text>
              </g>
            )
          }

          const isSel = selectedId === n.id
          const color = STAGE_COLOR[n.maturity_stage || 'emerging'] || '#38bdf8'
          return (
            <g
              key={n.id}
              onClick={() => onSelect(n.id)}
              style={{ cursor: 'pointer' }}
            >
              <rect
                x={x - 102}
                y={y - 36}
                width={204}
                height={72}
                rx={16}
                fill={isSel ? '#162033' : '#111827'}
                stroke={isSel ? color : 'rgba(255,255,255,0.16)'}
                strokeWidth={isSel ? 2.5 : 1.5}
              />
              <circle cx={x - 86} cy={y - 19} r={4.5} fill={color} />
              <text x={x - 76} y={y - 15.5} fontSize={9} fill={color} fontWeight={700} letterSpacing="0.06em">
                {(n.discipline_group || 'field').replace(/_/g, ' ').toUpperCase().slice(0, 18)}
              </text>
              <text x={x + 90} y={y - 15.5} textAnchor="end" fontSize={10} fill="#e2e8f0" fontWeight={700}>
                {Math.round(n.score * 100)}%
              </text>
              <text x={x} y={y + 5} textAnchor="middle" fontSize={12.5} fill="#ffffff" fontWeight={700}>
                {n.label.length > 24 ? n.label.slice(0, 23) + '…' : n.label}
              </text>
              <text x={x} y={y + 22} textAnchor="middle" fontSize={9.5} fill="#94a3b8">
                {(n.subtitle || '').length > 30 ? (n.subtitle || '').slice(0, 29) + '…' : (n.subtitle || '')}
              </text>
            </g>
          )
        })}
      </svg>
    </div>
  )
}
