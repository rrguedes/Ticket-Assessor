from langchain_ollama import ChatOllama
from langchain_openai import ChatOpenAI
from pydantic import SecretStr

from app.config import get_settings


def chat_model(*, temperature: float = 0.1, ollama_options: dict | None = None):
    settings = get_settings()
    base_url = settings.local_models_base_url if settings.use_local_models else None
    _model_name = (
        settings.local_model_name
        if settings.use_local_models
        else settings.openai_model
    )
    reasoning = False
    num_ctx = 32768
    if settings.use_local_models:
        chat_model = ChatOllama(
            model=_model_name,
            base_url=base_url,
            temperature=temperature,
            format="json",
            reasoning=reasoning,
            num_ctx=num_ctx,
            **(ollama_options or {}),
        )
    else:
        chat_model = ChatOpenAI(
            model=_model_name,
            api_key=SecretStr(settings.openai_api_key),
            base_url=base_url,
            temperature=temperature,
        )
    return chat_model
