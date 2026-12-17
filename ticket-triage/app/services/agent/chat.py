import os

from langchain_ollama import ChatOllama
from langchain_openai import ChatOpenAI
from pydantic import SecretStr

from app.config import get_settings


def chat_model():
    settings = get_settings()
    base_url = settings.local_models_base_url if settings.use_local_models else None
    _model_name = (
        settings.local_model_name
        if settings.use_local_models
        else settings.openai_model
    )
    reasoning = False
    num_threads = 8
    num_ctx = 32768
    if os.environ.get("USE_LOCAL_MODELS") == "true":
        chat_model = ChatOllama(
            model=_model_name,
            base_url=base_url,
            temperature=0,
            format="json",
            reasoning=reasoning,
            num_threads=num_threads,
            num_ctx=num_ctx,
            keep_alive=-1,
        )
    else:
        chat_model = ChatOpenAI(
            model=_model_name,
            api_key=SecretStr(settings.openai_api_key),
            base_url=base_url,
            temperature=0,
            reasoning=reasoning,
        )
    return chat_model
