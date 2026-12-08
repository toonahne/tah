# Governance

This document describes how the TAH specification and reference implementation are
maintained and how decisions are made.

## Roles

### Steward and Specification Editor

The TAH project is founded and stewarded by **Toon Jonah Ahne** (the "Steward").
The Steward may transfer this role, in whole or in part, to a legal entity under
their control (for example a company they own). That entity then acts as Steward.

The Steward:

- holds final authority over the content of the specification and all releases;
- decides which proposals are accepted, deferred or rejected;
- assigns version numbers and publishes official releases;
- maintains the conformance test suite and decides what counts as conformant;
- owns the TAH name and marks (see [TRADEMARKS.md](TRADEMARKS.md));
- appoints and removes Maintainers.

### Maintainers

Maintainers are appointed by the Steward. They review pull requests, triage issues
and may merge changes to the reference implementation. Changes to the
**normative** parts of the specification always require the Steward's approval.

### Contributors

Anyone who opens an issue, proposal or pull request. By submitting a contribution
they accept the [CLA](CLA.md); nothing needs to be signed separately.

## Specification process

1. **Proposal** — open an issue labelled `proposal` describing the problem, the
   proposed change and its effect on existing `.tah` files.
2. **Discussion** — public discussion on the issue. The Steward may request a
   prototype or test files.
3. **Decision** — the Steward accepts, rejects or defers the proposal and gives a
   short reason.
4. **Draft** — accepted changes land in the `draft` branch of the specification.
5. **Release** — the Steward publishes a numbered release.

Only releases published by the Steward in this repository are official TAH
specifications.

## Versioning

The specification follows `MAJOR.MINOR`:

- **MINOR** (e.g. 0.1 → 0.2): backwards-compatible additions. Readers for the
  older version must still accept newer files, ignoring unknown fields.
- **MAJOR** (e.g. 1.x → 2.0): breaking changes.

Before 1.0, breaking changes may occur in any minor release; they are listed in
the changelog.

## Conformance

A product may describe itself as "TAH-conformant" only if it passes the official
conformance test suite for the stated specification version. Use of "TAH-certified"
or the TAH logo additionally requires permission under
[TRADEMARKS.md](TRADEMARKS.md).

## Changes to this document

This document can only be changed by the Steward.
