# Public-package verification

Checked on 11 December 2026.

- Pipeline: 162 tests passed.
- Reader: 158 tests passed.
- Installer/verifier: 9 tests passed, including replacement, rollback and tamper checks.
- Cake example: portable validation passed; 13 cards, 15 connections, 2 definitions.
- Ranked navigation: all 22 calculated scopes passed; all 13 cards have addresses.
- Edge: overview, background, methods, results, discussion and one focus view loaded without runtime errors or blocked routes. Expanded methods/results, source text, definition links and the equation panel were checked visually and by interaction.
- The displayed equation fits the sidebar. Its arithmetic and source expression are preserved.
- The generic reader rebuilt successfully from the supplied source and compatible locked dependencies.

The package uses an explicit reusable-file selection. The release scan checks for
paper payloads, private workspace paths, historical identifiers and copied source
passages from the former bundled example. The manifest records every distributed
file's size and SHA-256 hash. Run `python verify_package.py` after extraction.

The cake paper and measurements are invented. This demonstration tests the format
and reader; it is not an accuracy benchmark for extracting a real paper. External
PDF tools, embedding models and agent services remain separately supplied dependencies.
