# Setup

Keep `current/skills`, `current/pipeline` and the three shared Markdown files
together. Python 3.10+ runs the core scripts; Node.js runs the graph/reader checks.
The prebuilt HTML viewer needs only a modern browser.

```text
python verify_package.py
python -B current/pipeline/diana.py --help
python -B current/pipeline/combined.py --help
```

The agent can use this folder directly. Optional Codex installation:

```text
python install_skills.py --dry-run
python install_skills.py
```

The installer copies seven skills, their companion pipeline, and CORE_RULES.md,
SYMBOLS.md and CHANGELOG.md. It verifies the distributed hashes before installation.
Use `--replace` to back up and replace an existing different Diana version.
Use `--dest PATH` for a different skills directory. Installation does not run a
paper or download external dependencies. Newly installed skills are available on
the next Codex turn.

## Dependencies for paper processing

- Stage 01 capture uses a compatible `pdf-inspector` installation supplied by the
  agent environment. Check its availability before capture; it is not bundled.
  The existing native PDF fallback uses PyMuPDF, and schema checks use `jsonschema`.
  Follow the Stage 01 skill's evidence and review procedure when choosing a source
  channel; do not substitute a summary for source capture.
- Ground embedding uses `numpy`, `sentence-transformers`, a compatible PyTorch
  installation and the selected model weights. Reuse compatible environments and
  check available disk space before downloading model caches. No weights are shipped.
- Scientific authoring and review need an agent/model account. The core compilers
  and reader do not make hidden model API calls.
- Visual acceptance uses Playwright and installed Edge on Windows. The reusable
  script accepts explicit Playwright/Edge paths on other configured environments.
  For local files, use that workflow rather than `file://` in an in-app browser.

Install optional tools in an isolated environment. Their own licences apply;
they are not relicensed under Diana's MIT licence.

## Reader checks and development

```text
node current/skills/diana-reading-transfer/scripts/reader/validate-reading.mjs reader/example.reading.json
python -B -m unittest discover -s tests
python -B -m unittest discover -s current/pipeline/tests
```

For a source build:

```text
cd app-source
npm ci
npm test
npm run build
```

The lockfile records exact dependencies. `npm run build` rebuilds the generic
`reader/index.html`; `node build.mjs --output PATH` selects another location.
Set `DIANA_BUILD_DEPS` only when deliberately reusing a compatible installed
dependency directory. No original developer workspace is required.

Keep your PDFs and generated runs outside this release directory. The checksum
manifest verifies the distributed bytes; changes require a new manifest before
redistributing a modified package.
