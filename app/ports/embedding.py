from __future__ import annotations

from typing import Protocol


class EmbeddingPort(Protocol):
    """Embedding 端口：屏蔽本地/云端 embedding 差异。"""

    def embed_texts(self, texts: list[str]) -> list[list[float]]: ...

    def dim(self) -> int: ...

