from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Optional
from pathlib import Path


@dataclass
class EngineResult:
    success: bool
    output_path: str
    error: Optional[str] = None
    metadata: dict | None = None


class TTSEngine(ABC):
    """Abstract interface for Text-to-Speech engines."""

    @abstractmethod
    async def generate(self, text: str, output_path: str) -> EngineResult:
        ...

    @abstractmethod
    def is_available(self) -> bool:
        ...

    @property
    @abstractmethod
    def name(self) -> str:
        ...

    @property
    @abstractmethod
    def quality(self) -> str:
        ...


class AnimationEngine(ABC):
    """Abstract interface for 3D/2D animation engines."""

    @abstractmethod
    async def generate(
        self,
        script_data: dict,
        output_dir: str,
        resolution: tuple[int, int] = (1080, 1920),
        fps: int = 30,
    ) -> EngineResult:
        ...

    @abstractmethod
    def is_available(self) -> bool:
        ...

    @property
    @abstractmethod
    def name(self) -> str:
        ...


class MusicGenerator(ABC):
    """Abstract interface for music generation engines."""

    @abstractmethod
    async def generate(
        self,
        description: str,
        duration_seconds: float,
        output_path: str,
    ) -> EngineResult:
        ...

    @abstractmethod
    def is_available(self) -> bool:
        ...

    @property
    @abstractmethod
    def name(self) -> str:
        ...
