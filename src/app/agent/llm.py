"""
temperature=0 reduces randomness in SQL generation. It does not guarantee valid or safe SQL—that is why we still need the guard.
"""


import os

from langchain_ollama import ChatOllama


def create_llm() -> ChatOllama:

    base_url = os.getenv(
        "OLLAMA_BASE_URL",
        "http://localhost:11434",
    )

    model = os.getenv(
        "OLLAMA_MODEL",
        "qwen2.5:3b",
    )

    return ChatOllama(
        base_url=base_url,
        model=model,
        temperature=0,
        num_predict=1500,
    )
