# Licensing

TAH (Topology, Adjacency & Hierarchy) uses a split licensing model. The goal is
simple: **anyone can read, implement and exchange `.tah` files freely**, while the
reference software and the TAH name stay under the steward's control.

| Part | Location | License | What it means |
|---|---|---|---|
| Specification and documentation (text, tables, diagrams, examples) | `spec/`, `docs/` | [CC BY 4.0](LICENSE-SPEC) | Free to use, copy and implement, including commercially, with attribution. |
| Reference implementation (converter, validator, CLI, scripts, tests) | `src/`, `tests/`, `scripts/` | [AGPL-3.0-only](LICENSE) **or** a commercial license | Free for open-source use. If you modify it and offer it to others — including as a hosted service / SaaS — you must publish your source under the AGPL. |
| The name "TAH", the `.tah` extension branding and logos | — | Not licensed | See [TRADEMARKS.md](TRADEMARKS.md). |

## Implementing the format yourself

The specification is open. You may write your own reader, writer or converter for
`.tah` files in any language, under any license, open or closed. You do **not** need
the AGPL code to support the format.

What you may not do without permission is call your product "TAH-certified" or
"official TAH", or suggest it is endorsed by the TAH project. See
[TRADEMARKS.md](TRADEMARKS.md).

## Commercial license

If you want to use the reference implementation in a proprietary product or a
hosted service **without** the AGPL's source-sharing obligations, a commercial
license is available from the copyright holder.

Contact: licensing@tah.nl

## Contributions

All contributions are accepted under the [Contributor License Agreement](CLA.md).
This keeps the project able to offer both the AGPL and a commercial license.
**By submitting a pull request, commit or patch, you accept the CLA** — there is
nothing separate to sign. See [CONTRIBUTING.md](CONTRIBUTING.md).

## Earlier releases

Code published before this licensing model was adopted (December 2026) was released
under the Apache License 2.0. That code remains available under Apache 2.0; all
later changes are under AGPL-3.0-only or a commercial license.

## Copyright

Copyright © 2026 Toon Jonah Ahne. All rights reserved except as granted by the
licenses above.

Source files carry an SPDX header:

```
# SPDX-License-Identifier: AGPL-3.0-only
# Copyright (c) 2026 Toon Jonah Ahne
```
