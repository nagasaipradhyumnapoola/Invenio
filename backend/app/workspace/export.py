import html
import re
from app.workspace.models import ExportFormat, WorkspaceSession


def _cite_key(paper: dict, idx: int) -> str:
    authors = paper.get("authors") or []
    first = "anon"
    if authors:
        name = authors[0].get("name", "") if isinstance(authors[0], dict) else str(authors[0])
        tokens = re.findall(r"[A-Za-z]+", name)
        if tokens:
            first = tokens[-1].lower()
    year = paper.get("year") or paper.get("publication_year") or "nd"
    title_tok = re.findall(r"[A-Za-z]+", paper.get("title", "paper"))
    word = title_tok[0].lower() if title_tok else "work"
    return f"{first}{year}{word}{idx}"


class ExportService:
    @staticmethod
    def export(workspace: WorkspaceSession, format: ExportFormat) -> str:
        if format == "markdown":
            return ExportService._to_markdown(workspace)
        elif format == "html":
            return ExportService._to_html(workspace)
        elif format == "bibtex":
            return ExportService._to_bibtex(workspace)
        else:
            raise ValueError(f"Unsupported format {format}")

    @staticmethod
    def _to_markdown(workspace: WorkspaceSession) -> str:
        lines = [f"# Invenio Cross-Domain Research Report: {workspace.query}", ""]

        for section in workspace.sections:
            lines.append(f"## {section.title}")
            lines.append(section.content)
            lines.append("")

            if section.insights:
                for idx, insight in enumerate(section.insights, 1):
                    lines.append(f"### {idx}. {insight.title} (Score: {insight.confidence:.0%})")
                    lines.append(f"**Description**: {insight.description}")
                    lines.append(f"**Reasoning**: {insight.reasoning}")
                    if insight.related_paper_ids:
                        lines.append(f"**Related Papers**: {', '.join(insight.related_paper_ids)}")
                    lines.append("")

        if workspace.raw_papers:
            lines.append("## References")
            for idx, p in enumerate(workspace.raw_papers, 1):
                authors = ", ".join(
                    a.get("name", "") if isinstance(a, dict) else str(a)
                    for a in (p.get("authors") or [])[:4]
                )
                year = p.get("year") or "n.d."
                url = p.get("url") or ""
                lines.append(f"{idx}. {authors} ({year}). *{p.get('title', 'Untitled')}*. [{p.get('domain_label', '')}] {url}")

        return "\n".join(lines)

    @staticmethod
    def _to_html(workspace: WorkspaceSession) -> str:
        out = [
            "<!DOCTYPE html>",
            "<html>",
            "<head>",
            f"<meta charset='utf-8'><title>{html.escape(workspace.query)} - Invenio Report</title>",
            "<style>body{font-family:system-ui,sans-serif;line-height:1.6;max-width:860px;margin:0 auto;padding:2rem;color:#1e293b}h1,h2{color:#0f172a}.card{background:#f8fafc;border:1px solid #e2e8f0;padding:1rem;margin-bottom:1rem;border-radius:10px}</style>",
            "</head>",
            "<body>",
            f"<h1>Invenio Cross-Domain Report: {html.escape(workspace.query)}</h1>",
        ]

        for section in workspace.sections:
            out.append(f"<h2>{html.escape(section.title)}</h2>")
            out.append(f"<p>{html.escape(section.content).replace(chr(10), '<br>')}</p>")
            for insight in section.insights:
                out.append("<div class='card'>")
                out.append(f"<h3>{html.escape(insight.title)} <small>({insight.confidence:.0%})</small></h3>")
                out.append(f"<p><strong>Description:</strong> {html.escape(insight.description)}</p>")
                out.append(f"<p><strong>Reasoning:</strong> {html.escape(insight.reasoning)}</p>")
                out.append("</div>")

        out.append("</body></html>")
        return "\n".join(out)

    @staticmethod
    def _to_bibtex(workspace: WorkspaceSession) -> str:
        if not workspace.raw_papers:
            return f"% No papers available to export for: {workspace.query}\n"

        entries = [
            f"% Auto-generated BibTeX by Invenio Cross-Domain Discovery",
            f"% Query: {workspace.query}",
            f"% Total References: {len(workspace.raw_papers)}",
            "",
        ]
        for idx, p in enumerate(workspace.raw_papers, 1):
            key = _cite_key(p, idx)
            entry_type = "article" if p.get("journal") else "misc"
            title = (p.get("title") or "Untitled").replace("{", "").replace("}", "")
            author_list = p.get("authors") or []
            authors = " and ".join(
                (a.get("name", "") if isinstance(a, dict) else str(a)).replace("{", "").replace("}", "")
                for a in author_list
                if (a.get("name") if isinstance(a, dict) else str(a))
            ) or "Unknown Author"
            year = p.get("year") or p.get("publication_year")
            journal = p.get("journal")
            doi = p.get("doi")
            url = p.get("url")
            domain = p.get("domain_label")

            fields = [f"  title = {{{title}}}", f"  author = {{{authors}}}"]
            if year:
                fields.append(f"  year = {{{year}}}")
            if journal:
                fields.append(f"  journal = {{{journal}}}")
            if doi:
                fields.append(f"  doi = {{{doi}}}")
            if url:
                fields.append(f"  url = {{{url}}}")
            if domain:
                fields.append(f"  note = {{Invenio Domain: {domain}}}")

            entries.append(f"@{entry_type}{{{key},\n" + ",\n".join(fields) + "\n}\n")

        return "\n".join(entries)
