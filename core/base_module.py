"""Common interface and registry for VisionAssist AI assistive modules.

This abstraction allows Phase 1 (Obstacle Detection) and future phases
(e.g., Phase 2 Hand Gesture Recognition to Text and Speech) to plug into
the same CameraManager, VoiceAssistant, SessionRunner, and Streamlit UI
without rewriting core infrastructure.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from collections import OrderedDict
from typing import Any, Optional

import numpy as np

from core.models import ModuleDescriptor, ModuleFrameResult


class AssistiveModule(ABC):
    """Abstract base class implemented by every VisionAssist AI mode."""

    @property
    @abstractmethod
    def descriptor(self) -> ModuleDescriptor:
        """Static metadata describing the module."""

    @property
    def module_id(self) -> str:
        return self.descriptor.module_id

    @abstractmethod
    def activate(self) -> None:
        """Prepare model weights/resources when this module becomes active."""

    @abstractmethod
    def deactivate(self) -> None:
        """Release transient resources or reset state when deactivated."""

    @abstractmethod
    def process_frame(self, frame: np.ndarray) -> ModuleFrameResult:
        """Process a single BGR OpenCV frame and return annotated output + telemetry."""

    @abstractmethod
    def pause(self) -> None:
        """Pause AI inference while allowing camera preview to continue."""

    @abstractmethod
    def resume(self) -> None:
        """Resume AI inference."""

    @property
    @abstractmethod
    def is_paused(self) -> bool:
        """Return whether inference is currently paused."""

    @abstractmethod
    def get_history(self) -> list[Any]:
        """Return recent module events/outputs for display in the dashboard."""

    @abstractmethod
    def clear_history(self) -> None:
        """Clear recent history buffer."""

    def get_status_summary(self) -> dict[str, Any]:
        """Optional hook exposing extra module-specific runtime details."""
        return {"paused": self.is_paused}


class ModuleRegistry:
    """Registry holding available modules and roadmap (coming soon) descriptors."""

    def __init__(self) -> None:
        self._modules: OrderedDict[str, AssistiveModule] = OrderedDict()
        self._descriptors: OrderedDict[str, ModuleDescriptor] = OrderedDict()

    def register_module(self, module: AssistiveModule) -> None:
        """Register an operational assistive module."""
        desc = module.descriptor
        self._modules[desc.module_id] = module
        self._descriptors[desc.module_id] = desc

    def register_placeholder(self, descriptor: ModuleDescriptor) -> None:
        """Register a planned future module descriptor for UI roadmap visibility."""
        if descriptor.available:
            raise ValueError(
                f"Placeholder module '{descriptor.module_id}' must have available=False."
            )
        self._descriptors[descriptor.module_id] = descriptor

    def get_module(self, module_id: str) -> Optional[AssistiveModule]:
        return self._modules.get(module_id)

    def get_descriptor(self, module_id: str) -> Optional[ModuleDescriptor]:
        return self._descriptors.get(module_id)

    def list_descriptors(self) -> list[ModuleDescriptor]:
        return list(self._descriptors.values())

    def list_available_modules(self) -> list[AssistiveModule]:
        return list(self._modules.values())

