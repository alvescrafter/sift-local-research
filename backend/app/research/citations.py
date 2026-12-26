import re
from dataclasses import dataclass, field

from app.schemas import Passage, Source

CITATION_RE = re.compile(r"\[S(\d+)\]")


@dataclass
class CitationRegistry:
    sources: list[Source] = field(default_factory=list)
    passages: list[Passage] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    @property
    def valid_ids(self) -> set[str]:
        return {source.id for source in self.sources if source.status != "failed"}

    def evidence_prompt(self) -> str:
        by_source: dict[str, list[Passage]] = {}
        for passage in self.passages:
            by_source.setdefault(passage.source_id, []).append(passage)
        sections = []
        for source in self.sources:
            if source.id not in by_source:
                continue
            text = "\n\n".join(
                f"Passage {passage.id}:\n{passage.text}" for passage in by_source[source.id]
            )
            sections.append(f"[{source.id}] {source.title} ({source.domain})\n{text}")
        return "\n\n".join(sections)

    def validate_answer(self, answer: str) -> str:
        unknown = sorted({f"S{match}" for match in CITATION_RE.findall(answer)} - self.valid_ids)
        if unknown:
            self.warnings.append(
                "The model returned unverified citation markers: "
                + ", ".join(f"[{item}]" for item in unknown)
            )
        return answer
