# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (c) 2026 Toon Jonah Ahne
"""Blokkeert IFC-bestanden in git.

Testmodellen worden gedownload (scripts/fetch_samples.py) en nooit gecommit.
Zo kan er ook niet per ongeluk een model van een echt project in de repository
belanden. Draait in de CI en kan ook als pre-commit hook.
"""
import subprocess
import sys

VERBODEN = (".ifc", ".ifczip", ".ifcxml", ".rvt", ".nwd", ".nwc", ".dwg", ".tah")

bestanden = subprocess.run(
    ["git", "ls-files"], capture_output=True, text=True, check=True
).stdout.splitlines()

fout = [f for f in bestanden if f.lower().endswith(VERBODEN)]
if fout:
    print("Deze bestanden horen niet in de repository:")
    for f in fout:
        print("  -", f)
    print("Testmodellen gaan via samples/bronnen.toml. Zie samples/README.md.")
    sys.exit(1)
print(f"ok: geen modelbestanden in git ({len(bestanden)} bestanden gecontroleerd)")
