# Publisher source updates — 3.0.41

Use the full Windows ZIP with Publisher 3.0.41 or newer for the reviewed source inventory and runtime-hash checks. Update Publisher before selecting a release with a changed source/runtime inventory. Publisher validates it, updates managed source on the configured repository's initialized default branch, then creates and uploads a stable release targeting the resulting source commit. The default branch must permit the authenticated maintainer's normal commits. Fine-grained Contents read/write remains required. GitHub workflow files are never changed by this feature.

## Review and publish
1. Update the optional Publisher using the full installer. If already installed, Repair/Update retains and updates it. For a new Publisher installation, explicitly check Maintainer Publisher.
2. Open Settings > Publisher on a maintainer installation or use the standalone Label Suite Publisher shortcut, select the full release ZIP, enter the locally configured publishing password, and select Upload source & publish.
3. The confirmation covers both source commits and release publication. Verify the version and repository before continuing. Never paste your token or password into chat or a public issue.
4. Confirm the final published result, the repository README/version and source commit, the release tag, and the installer asset. GitHub's generated Source code ZIP is source-only; end users still need the Full-Windows-x64 ZIP.

## Source policy
Files come from the verified package. Application source/tests/docs/icons and the root installer wrapper are included; Runtime, full-package MANIFEST, INSTALL-ID and COMPONENTS state are excluded. Root README/CHANGELOG/SECURITY are generated with the selected version. A geometry/source tree is committed using the Git trees API, parented to the observed default-branch commit. A fresh head check and a non-forced branch update protect concurrent edits. Binary icons use base64 Git blobs; text uses tree contents. SHA-256 is used in the managed-source manifest; Git SHA-1 identifies Git objects only.

Only paths recorded by the prior valid Publisher source manifest may be removed as obsolete, and only within the allowed source scope. Unknown repository files, workflows, and runtime directories are never deleted. First-time source synchronization may therefore leave older unknown repository files for manual review. The feature does not claim to clean arbitrary legacy files.

## Failure behavior
A repository requiring pull requests may reject direct source commits; Publisher respects that rule and stops. No alternate branch merge, force-push or permission bypass is attempted. A concurrent commit similarly stops branch updating. Existing release/tag versions are never overwritten.

Source updates and release creation/upload/publication are separate GitHub operations, not one atomic transaction. If a later step fails, the source commit and/or draft may remain. Inspect the log and remote state before retrying. No automatic destructive rollback of branch history is attempted. Existing Publisher behavior refuses overwriting an existing draft; resolve the draft deliberately before another publish attempt.

## Validation
Mocked API tests cover managed source extraction, runtime/workflow exclusions, versioned README, manifest hashes, preserved unrelated paths, default-branch commits without force, concurrent-edit rejection, hostile source-marker rejection, checksum-before-publication behavior and existing-version protection. Real authenticated GitHub writes, branch protection, credential unlock, commit/tag correspondence and asset download must be tested in the intended repository. No live publication was performed while creating this release.

API design references: [Git trees](https://docs.github.com/en/rest/git/trees), [Git references](https://docs.github.com/en/rest/git/refs), [Releases](https://docs.github.com/en/rest/releases/releases).

Saved Layouts/QR and Layouts/Designer user files are excluded from repository source and are rejected as release-manifest entries. Build from clean source; the builder rejects unknown files, saved layouts and user data. Runtime bytes must match the trusted Publisher installation's reviewed official inventory. The exact source upload inventory is displayed after validation; review it before confirming publication. Desktop and CI publishing run the same package validation.
