"""VoiceSageAI HTTP API (Phase 5): a read-only, typed, versioned service over the warehouse tables."""

from .app import create_app

__all__ = ["create_app"]
