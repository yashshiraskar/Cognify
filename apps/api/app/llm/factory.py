"""Provider factory isolating concrete SDK imports from agents."""

from app.core.config import Settings
from app.llm.base import LLMProvider
from app.llm.gemini import GeminiProvider


def build_provider(settings: Settings) -> LLMProvider:
    provider_name = settings.llm_provider.strip().lower()
    if provider_name == "gemini":
        return GeminiProvider(
            api_key=settings.llm_api_key,
            api_version=settings.llm_api_version,
        )
    raise ValueError(f"Unsupported LLM_PROVIDER='{settings.llm_provider}'.")
