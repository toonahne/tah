# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (c) 2026 Toon Jonah Ahne
"""Instellingen laden: standaard.toml uit het pakket, eventueel aangevuld met een eigen TOML."""
from __future__ import annotations

import copy
from importlib import resources
from pathlib import Path
from typing import Any

try:
    import tomllib
except ModuleNotFoundError:  # Python 3.10
    import tomli as tomllib


def _samenvoegen(basis: dict, extra: dict) -> dict:
    uit = copy.deepcopy(basis)
    for sleutel, waarde in extra.items():
        if isinstance(waarde, dict) and isinstance(uit.get(sleutel), dict):
            uit[sleutel] = _samenvoegen(uit[sleutel], waarde)
        else:
            uit[sleutel] = waarde
    return uit


def laad_config(pad: str | Path | None = None) -> dict[str, Any]:
    tekst = resources.files("tah").joinpath("standaard.toml").read_text(encoding="utf-8")
    config = tomllib.loads(tekst)
    if pad is not None:
        config = _samenvoegen(config, tomllib.loads(Path(pad).read_text(encoding="utf-8")))
    return config
