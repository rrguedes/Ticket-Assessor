from langchain_ollama import ChatOllama
from langchain_openai import ChatOpenAI
from pydantic import SecretStr

from app.config import Settings, get_settings
from app.services.agent.tokenization import local_encoder

OLLAMA_CONTEXT = 32768


def chat_model_name(settings: Settings) -> str:
    return settings.local_model_name if settings.use_local_models else settings.openai_model


def chat_model(*, temperature: float = 0.1, ollama_options: dict | None = None):
    settings = get_settings()
    base_url = settings.local_models_base_url if settings.use_local_models else None
    _model_name = chat_model_name(settings)
    reasoning = False
    if settings.use_local_models:
        chat_model = ChatOllama(
            model=_model_name,
            base_url=base_url,
            temperature=temperature,
            reasoning=reasoning,
            num_ctx=OLLAMA_CONTEXT,
            custom_get_token_ids=local_encoder(settings),
            **{"format": "json", **(ollama_options or {})},
        )
    else:
        chat_model = ChatOpenAI(
            model=_model_name,
            api_key=SecretStr(settings.openai_api_key),
            base_url=base_url,
            temperature=temperature,
        )
    return chat_model
