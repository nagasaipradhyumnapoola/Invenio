interface Point {
  year: number
  count: number
}

/** Papers per year that mention both fields. */
export function TrendSparkline({ points }: { points: Point[] }) {
  if (points.length < 2) return null
  const max = Math.max(1, ...points.map((p) => p.count))
  const first = points[0]
  const last = points[points.length - 1]
  return (
    <figure>
      <figcaption className="text-[15px] text-muted-foreground">
        Papers a year that mention both fields: {first.count.toLocaleString()} in {first.year}, {last.count.toLocaleString()} in {last.year}
      </figcaption>
      <div className="mt-3 flex h-24 items-end gap-1" aria-hidden="true">
        {points.map((p) => (
          <div key={p.year} className="min-w-0 flex-1 rounded-t bg-gradient-to-t from-other to-own" style={{ height: `${Math.max(2, (p.count / max) * 100)}%` }} title={`${p.year}: ${p.count.toLocaleString()}`} />
        ))}
      </div>
    </figure>
  )
}
