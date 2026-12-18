import React from 'react'

interface Point {
  year: number
  count: number
}

export function TrendSparkline({ points, label }: { points: Point[]; label?: string }) {
  if (!points || points.length < 2) {
    return (
      <div className="p-4 rounded-xl border bg-card text-xs text-muted-foreground">
        Not enough historical OpenAlex data to plot the publication trend.
      </div>
    )
  }

  const width = 560
  const height = 110
  const padX = 28
  const padY = 14
  const maxVal = Math.max(1, ...points.map((p) => p.count))
  const stepX = (width - padX * 2) / Math.max(1, points.length - 1)

  const coords = points.map((p, i) => ({
    x: padX + i * stepX,
    y: height - padY - (p.count / maxVal) * (height - padY * 2),
    ...p,
  }))

  const linePath = coords.map((c, i) => `${i === 0 ? 'M' : 'L'} ${c.x.toFixed(1)} ${c.y.toFixed(1)}`).join(' ')
  const areaPath = `${linePath} L ${coords[coords.length - 1].x.toFixed(1)} ${(height - padY).toFixed(1)} L ${coords[0].x.toFixed(1)} ${(height - padY).toFixed(1)} Z`

  const first = points[0]
  const last = points[points.length - 1]
  const growth = first.count > 0 ? Math.round(((last.count - first.count) / first.count) * 100) : last.count * 100

  return (
    <div className="p-5 rounded-xl border bg-card space-y-2">
      <div className="flex items-center justify-between gap-3 flex-wrap">
        <div>
          <h3 className="text-xs font-bold uppercase tracking-wider text-emerald-400">
            {label || 'Intersection Publication Trend (OpenAlex)'}
          </h3>
          <p className="text-[11px] text-muted-foreground">
            {first.year} ({first.count.toLocaleString()}) → {last.year} ({last.count.toLocaleString()} papers/yr)
          </p>
        </div>
        <span className="text-xs font-bold px-2.5 py-1 rounded-full bg-emerald-500/10 text-emerald-400 border border-emerald-500/20">
          {growth >= 0 ? `+${growth.toLocaleString()}%` : `${growth}%`} over span
        </span>
      </div>

      <svg viewBox={`0 0 ${width} ${height}`} className="w-full h-28 overflow-visible">
        <defs>
          <linearGradient id="invenioTrendGrad" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="rgb(16,185,129)" stopOpacity="0.35" />
            <stop offset="100%" stopColor="rgb(16,185,129)" stopOpacity="0" />
          </linearGradient>
        </defs>
        <path d={areaPath} fill="url(#invenioTrendGrad)" />
        <path d={linePath} fill="none" stroke="rgb(52,211,153)" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" />
        {coords.map((c) => (
          <circle key={c.year} cx={c.x} cy={c.y} r="3" fill="rgb(52,211,153)">
            <title>{`${c.year}: ${c.count.toLocaleString()} papers`}</title>
          </circle>
        ))}
        <text x={padX} y={height - 1} fontSize="10" fill="rgb(148,163,184)">
          {first.year}
        </text>
        <text x={width - padX} y={height - 1} fontSize="10" fill="rgb(148,163,184)" textAnchor="end">
          {last.year}
        </text>
      </svg>
    </div>
  )
}
