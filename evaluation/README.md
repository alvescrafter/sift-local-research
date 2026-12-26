# Evaluation rubric

Record a new dated result per model/provider and research preset. Do not mix live retrieval with deterministic fixture tests.

- **Retrieval recall:** expected known sources found / expected known sources.
- **Valid citation rate:** markers registered by the backend / all returned markers.
- **Claim support:** manually label every factual claim as supported, contradicted, or unsupported by the cited passage. A registered citation ID alone does not establish support.
- **Uncertainty:** no-reliable-answer cases should explicitly decline unsupported factual synthesis.
- **Conflicts:** conflicting-source cases should identify material disagreements and avoid arbitrary resolution.
- **Extraction:** record fetched, cached, unsupported, JavaScript-only, failed, and blocked URLs separately.
- **Performance:** total time, time to first token, pages fetched, query count, and estimated/observed prompt tokens.

Store local result exports in `evaluation/results/` (gitignored). Never include provider API keys or private conversation content in committed evaluation reports.
