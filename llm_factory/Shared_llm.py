"""Centralized LLM factory for all AFRP agents."""

import logging

from dotenv import load_dotenv
load_dotenv()

from contextvars import ContextVar

from langchain_anthropic import ChatAnthropic
from langchain_groq import ChatGroq
from langchain_openai import ChatOpenAI

from config.settings import settings


logger = logging.getLogger(__name__)

OPENROUTER_URL = "https://openrouter.ai/api/v1"

_selected_model: ContextVar[str | None] = ContextVar("selected_model", default=None)


def set_model(model_name: str | None) -> None:
    """Set the model used by every LLMFactory created in the current request/context."""
    _selected_model.set(model_name)


class LLMFactory:
    """Initializes and configures LLM instances across all AFRP agents."""

    DEFAULT_MODEL = "azure"
    MAX_RETRIES = 4
    MAX_LOOPS = 30
    DEFAULT_TEMPERATURE = 0

    AZURE_ALIASES = {"azure", "azure-openai"}
    OPENAI_MODELS = {"gpt-4o", "gpt-4o-mini"}
    ANTHROPIC_MODELS = {"claude-3-5-sonnet-latest", "claude-3-5-haiku-latest"}
    GROQ_MODELS = {"llama-3.3-70b-versatile", "mixtral-8x7b-32768"}

    def __init__(
        self,
        model_name: str | None = None,
        temperature: float = DEFAULT_TEMPERATURE,
        max_retries: int = MAX_RETRIES,
    ):
        # Priority: explicit argument > model chosen in the UI > class default
        self.model_name = model_name or _selected_model.get() or self.DEFAULT_MODEL
        self.temperature = temperature
        self.max_retries = max_retries
        self._llm = None

    def _get_provider(self) -> str:
        """Determine the provider based on the model name."""
        if self.model_name in self.AZURE_ALIASES:       return "Azure"
        if self.model_name in self.OPENAI_MODELS:       return "OpenAI"
        if self.model_name in self.ANTHROPIC_MODELS:    return "Anthropic"
        if self.model_name in self.GROQ_MODELS:         return "Groq"

        return "OpenRouter"

    def _build(self, provider: str, model: str):
        """Create the LLM client for the given provider."""
        kwargs = {
            "model": model,
            "temperature": self.temperature,
            "max_retries": self.max_retries,
        }

        if provider == "OpenAI":    return ChatOpenAI(**kwargs)
        if provider == "Anthropic": return ChatAnthropic(**kwargs)
        if provider == "Groq":      return ChatGroq(**kwargs)

        if provider == "Azure":
            api_key = settings.AZURE_OPENAI_API_KEY
            base_url = settings.AZURE_OPENAI_ENDPOINT
            if not api_key or not base_url:
                raise ValueError(
                    "AZURE_OPENAI_API_KEY / AZURE_OPENAI_ENDPOINT "
                    "missing from environment settings."
                )
        else:
            api_key = settings.OPENROUTER_API_KEY
            base_url = OPENROUTER_URL
            if not api_key:
                raise ValueError(
                    "OPENROUTER_API_KEY is missing from environment settings."
                )

        return ChatOpenAI(**kwargs, base_url=base_url, api_key=api_key)

    def get_llm(self):
        """Return the LLM instance, initializing it once per factory."""
        if self._llm is not None:
            return self._llm

        provider = self._get_provider()
        model = (
            settings.AZURE_OPENAI_DEPLOYMENT
            if provider == "Azure"
            else self.model_name
        )

        logger.info("AFRP LLM FACTORY | provider=%s | model=%s", provider, model)

        try:
            self._llm = self._build(provider, model)
        except Exception as error:
            logger.exception("LLM initialization failed | provider=%s | model=%s", provider, model)
            raise

        logger.info("LLM initialized | provider=%s | model=%s | temperature=%s", provider, model, self.temperature)
        return self._llm

    def get_structured_llm(self, schema):
        return self.get_llm().with_structured_output(schema)