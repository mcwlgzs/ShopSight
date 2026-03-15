from __future__ import annotations

from abc import ABC, abstractmethod


class BaseTool(ABC):
    """All agent tools inherit from this base class."""

    name: str
    description: str

    @abstractmethod
    async def execute(self, **kwargs) -> str:
        """Run the tool and return a string result."""
        ...

    def __repr__(self) -> str:
        return f"<Tool {self.name}>"
