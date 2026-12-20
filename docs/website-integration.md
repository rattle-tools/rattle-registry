# Integration with rattletools.dev (proposal; no change made to the website repository)

The existing `rattle-docs` repository builds the site with its own `build.py`. Without touching it, a package catalog page can be added later in one of two ways. Both only need changes **in the website repository**, which are the owner's to make:

1. **Build-time fetch**: `build.py` downloads `catalog/catalog.json` from this repository (pinned to a commit) and renders a page. The JSON shape is stable within `format: 0`: `packages[]` with `name`, `latest`, `description`, `license`, `repository`, and `versions[]` with `version`, `checksum`, `proofs`, `proof_scope`, `toolchain`, `dependencies`, `yanked`, `archive`.
2. **Link**: link to `catalog/index.html` from this repository (GitHub Pages is not enabled here).

Rules for any page that shows this data: say "unofficial", say that `verified` means a recorded `rattle-package verify` run and name the `proof_scope`, escape every field (descriptions and URLs come from package authors; `tools/catalog.py` shows how: only `https://` repository links become links).
