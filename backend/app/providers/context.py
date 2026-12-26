from app.schemas import Message, Settings


def prompt_messages(
    history: list[Message], settings: Settings, system: str | None = None
) -> list[dict[str, str]]:
    """Build a bounded oldest-to-newest context, always retaining the latest question."""
    instructions = system or "You are a precise, helpful assistant. Be honest about uncertainty."
    # Reserve output, instructions, and formatting room from the application context budget.
    input_budget = max(800, settings.context_limit - settings.max_tokens - 800)
    selected: list[Message] = []
    used = 0
    for message in reversed(history):
        tokens = max(1, len(message.content) // 4)
        if selected and used + tokens > input_budget:
            break
        selected.append(message)
        used += tokens
    return [{"role": "system", "content": instructions}] + [
        {"role": item.role, "content": item.content} for item in reversed(selected)
    ]


def provider_options(settings: Settings) -> dict:
    return {
        "temperature": settings.temperature,
        "max_tokens": settings.max_tokens,
        "disable_reasoning": settings.disable_reasoning,
    }
