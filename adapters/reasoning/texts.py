"""All four versions of one finding: two readers (TD-017) in two languages (TD-022)."""
from adapters.reasoning import messages, messages_en


def texts(name: str, *args) -> dict[str, str]:
    """The text fields of a RuleResult, from messages.<name> and messages.<name>_merchant."""
    return {
        "explanation": getattr(messages, name)(*args),
        "merchant_explanation": getattr(messages, f"{name}_merchant")(*args),
        "explanation_en": getattr(messages_en, name)(*args),
        "merchant_explanation_en": getattr(messages_en, f"{name}_merchant")(*args),
    }
