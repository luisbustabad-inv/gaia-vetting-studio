"""``gaia_vetting_studio``: Offline 25-trap light-curve simulator & forensic explorer."""

from __future__ import annotations

__version__ = "1.2.0"

from .simulator import (
    ALL_STUDIO_TRAPS,
    SimulationResult,
    TrapPreset,
    compare_naive_vs_vetted,
    get_preset,
    list_presets,
    simulate_glare_scenario,
    simulate_light_curve,
)

__all__ = [
    "__version__",
    "ALL_STUDIO_TRAPS",
    "TrapPreset",
    "SimulationResult",
    "list_presets",
    "get_preset",
    "simulate_light_curve",
    "simulate_glare_scenario",
    "compare_naive_vs_vetted",
]
