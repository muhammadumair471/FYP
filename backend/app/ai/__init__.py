"""Expose the adjacent, versioned ai-engine tree under app.ai only."""

from pathlib import Path

__path__.append(str(Path(__file__).resolve().parents[3] / "ai-engine"))
