# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (c) 2026 Toon Jonah Ahne
"""Opdrachtregel: `tah convert`, `tah validate`, `tah info`."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path


def _convert(args: argparse.Namespace) -> int:
    from .convert import converteer

    disciplines: dict[str, str] = {}
    for item in args.discipline or []:
        if "=" not in item:
            print(f"--discipline verwacht BESTAND=DISCIPLINE, kreeg {item!r}", file=sys.stderr)
            return 2
        bestand, discipline = item.split("=", 1)
        disciplines[Path(bestand).name] = discipline
    manifest = converteer(args.ifc, args.output, config_pad=args.config, disciplines=disciplines)
    print(f"Geschreven: {args.output}  ({len(manifest['models'])} deelmodellen)")
    return 0


def _validate(args: argparse.Namespace) -> int:
    from .validate import valideer

    uitkomst = valideer(args.tah)
    if uitkomst.geldig:
        print(f"geldig: {args.tah}")
        return 0
    print(f"ongeldig: {args.tah}  ({len(uitkomst.fouten)} fouten)")
    for fout in uitkomst.fouten:
        print(f"  {fout}")
    return 1


def _info(args: argparse.Namespace) -> int:
    from .info import samenvatting

    print(samenvatting(args.tah))
    return 0


def maak_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="tah", description="TAH: relaties tussen IFC-deelmodellen")
    sub = parser.add_subparsers(dest="opdracht", required=True)

    p = sub.add_parser("convert", help="IFC-deelmodellen omzetten naar een .tah")
    p.add_argument("ifc", nargs="+", help="IFC-bestanden (één per deelmodel)")
    p.add_argument("-o", "--output", required=True, help="uitvoerbestand (.tah)")
    p.add_argument("--config", help="eigen TOML met instellingen (vult standaard.toml aan)")
    p.add_argument(
        "--discipline", action="append", metavar="BESTAND=DISCIPLINE",
        help="discipline van een deelmodel, bijv. Building-Structural.ifc=constructief",
    )
    p.set_defaults(func=_convert)

    p = sub.add_parser("validate", help="een .tah controleren")
    p.add_argument("tah")
    p.set_defaults(func=_validate)

    p = sub.add_parser("info", help="samenvatting van een .tah")
    p.add_argument("tah")
    p.set_defaults(func=_info)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = maak_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    sys.exit(main())
