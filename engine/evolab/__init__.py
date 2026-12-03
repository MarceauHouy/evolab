"""EvoLab scientific engine.

The engine is independent of any user interface: models, protocols, simulation,
theory and statistics can be used from Python directly (see ``evolab.cli``).
"""

__version__ = "0.1.0"

from .core.registry import get_model, list_models  # noqa: E402,F401
from .core.protocol import Protocol  # noqa: E402,F401
from .core.simulation import Simulation  # noqa: E402,F401
from . import models as _models  # noqa: E402,F401  (registers built-in models)
