from app.schemas import ResearchReport


def export_markdown(report: ResearchReport) -> str:
    sources = {source.id: source for source in report.sources}
    lines = [
        f"# Research: {report.question}",
        "",
        f"- **Status:** {report.status}",
        f"- **Mode:** {report.mode.value}",
        f"- **Completed:** {report.completed_at or report.created_at}",
        "",
        "## Answer",
        "",
        report.answer or "No answer was generated.",
        "",
    ]
    if report.warnings:
        lines.extend(["## Warnings", "", *[f"- {warning}" for warning in report.warnings], ""])
    lines.extend(["## Sources", ""])
    for source_id, source in sources.items():
        lines.append(f"- [{source_id}] [{source.title}]({source.url}) — {source.domain}")
    lines.extend(["", "## Evidence passages", ""])
    for passage in report.passages:
        source = sources.get(passage.source_id)
        lines.extend(
            [
                f"### {passage.id} — {source.title if source else passage.source_id}",
                "",
                passage.text,
                "",
            ]
        )
    return "\n".join(lines)
