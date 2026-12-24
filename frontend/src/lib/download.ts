export function downloadText(filename: string, content: string, mime = 'text/plain') {
  const url = URL.createObjectURL(new Blob([content], { type: mime }))
  const a = document.createElement('a')
  a.href = url
  a.download = filename
  document.body.appendChild(a)
  a.click()
  a.remove()
  URL.revokeObjectURL(url)
}

export function buildBibtex(papers: any[], topic: string): string {
  const lines = [`% Invenio references`, `% Topic: ${topic}`, '']
  papers.forEach((p, idx) => {
    const names = (p.authors || []).map((a: any) => (typeof a === 'string' ? a : a?.name)).filter(Boolean)
    const surname = names[0]?.split(/\s+/).pop()?.replace(/[^A-Za-z]/g, '').toLowerCase() || 'anon'
    const fields = [`  title = {${String(p.title || 'Untitled').replace(/[{}]/g, '')}}`]
    if (names.length) fields.push(`  author = {${names.join(' and ')}}`)
    if (p.year) fields.push(`  year = {${p.year}}`)
    if (p.journal) fields.push(`  journal = {${p.journal}}`)
    if (p.doi) fields.push(`  doi = {${p.doi}}`)
    if (p.url) fields.push(`  url = {${p.url}}`)
    if (p.domain_label) fields.push(`  note = {Field: ${p.domain_label}}`)
    lines.push(`@${p.journal ? 'article' : 'misc'}{${surname}${p.year || 'nd'}${idx + 1},\n${fields.join(',\n')}\n}\n`)
  })
  return lines.join('\n')
}
