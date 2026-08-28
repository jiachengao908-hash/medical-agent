"""Shared configuration for OpenAI-compatible model providers."""

import os

from langchain_openai import ChatOpenAI
from openai import OpenAI


DEFAULT_DASHSCOPE_BASE_URL = "https://dashscope.aliyuncs.com/compatible-mode/v1"


def get_api_key() -> str:
    api_key = (
        os.getenv("OPENAI_API_KEY")
        or os.getenv("OPENROUTER_API_KEY")
        or os.getenv("DASHSCOPE_API_KEY")
    )
    if not api_key:
        raise RuntimeError(
            "未配置模型 API Key，请设置 OPENAI_API_KEY、OPENROUTER_API_KEY "
            "或 DASHSCOPE_API_KEY。"
        )
    return api_key


def get_base_url() -> str:
    return (
        os.getenv("OPENAI_BASE_URL")
        or os.getenv("OPENROUTER_BASE_URL")
        or DEFAULT_DASHSCOPE_BASE_URL
    )


def get_chat_model() -> str:
    return os.getenv("CHAT_MODEL", "deepseek/deepseek-v4-flash")


def get_fast_model() -> str:
    return os.getenv("FAST_MODEL", get_chat_model())


def get_embedding_model() -> str:
    return os.getenv("EMBEDDING_MODEL", "baai/bge-m3")


def get_embedding_dimensions() -> int:
    return int(os.getenv("EMBEDDING_DIMENSIONS", "1024"))


def get_provider_name() -> str:
    base_url = get_base_url().lower()
    if "openrouter.ai" in base_url:
        return "openrouter"
    if "dashscope" in base_url or "aliyuncs.com" in base_url:
        return "dashscope"
    return "openai-compatible"


def build_openai_client() -> OpenAI:
    return OpenAI(api_key=get_api_key(), base_url=get_base_url())


def build_chat_openai(*, temperature: float = 0) -> ChatOpenAI:
    return ChatOpenAI(
        model=get_fast_model(),
        temperature=temperature,
        api_key=get_api_key(),
        base_url=get_base_url(),
    )
