# Publish a Windows release

[Set up Publisher](../Maintainer/Docs/README.md) on the maintainer PC. Use the Publisher that matches the release inventory. The default branch must accept normal commits from your account.

## Review and publish
1. Install or repair Label Suite using the full installer. Publisher updates with the suite; open it from Settings and configure your maintainer credential separately.
2. Open Settings > Publisher as the maintainer, select the full release ZIP, enter the publishing password you chose in Set up publishing (not the GitHub token), and select Upload source & publish.
3. The confirmation covers both source commits and release publication. Verify the version and repository before continuing. Never paste your token or password into chat or a public issue.
4. Confirm the final published result, the repository README/version and source commit, the release tag, and the installer asset. GitHub's generated Source code ZIP is source-only; end users still need the Full-Windows-x64 ZIP.

## Source policy
Files come from the verified package. Application source/tests/docs/icons and the root installer wrapper are included; Runtime, full-package MANIFEST, INSTALL-ID and COMPONENTS state are excluded. Root README/CHANGELOG/SECURITY are generated with the selected version. A Git tree is committed using the Git trees API, parented to the observed default-branch commit. A fresh head check and a non-forced branch update protect concurrent edits. Binary icons use base64 Git blobs; text uses tree contents. SHA-256 is used in the managed-source manifest; Git SHA-1 identifies Git objects only.

Only paths recorded by the prior valid Publisher source manifest may be removed as obsolete, and only within the allowed source scope. Unknown repository files, workflows, and runtime directories are never deleted. First-time source synchronization may therefore leave older unknown repository files for manual review. The feature does not claim to clean arbitrary legacy files.

Before writing source, Publisher compares files it would replace or remove with the previous managed hashes. It stops on direct GitHub edits, unexpected deletions, or collisions with previously unmanaged paths. Review the named files and reconcile the changes in source before retrying. If a change should be kept, include it in the new package; otherwise restore the reviewed repository version before publishing.

## Failure behavior
A repository requiring pull requests may reject direct source commits; Publisher respects that rule and stops. No alternate branch merge, force-push or permission bypass is attempted. A concurrent commit similarly stops branch updating. Existing release/tag versions are never overwritten.

Publisher checks GitHub Latest before writing and again before promoting the verified draft. Source updates and release creation/upload/publication are separate GitHub operations, not one atomic transaction. Avoid running concurrent publishers. If a later step fails, the source commit and/or draft may remain. Inspect the log and remote state before retrying. No automatic destructive rollback of branch history is attempted. Existing Publisher behavior refuses overwriting an existing draft; resolve the draft deliberately before another publish attempt.

## Validation
Mocked API tests cover managed source extraction, runtime/workflow exclusions, versioned README, manifest hashes, preserved unrelated paths, default-branch commits without force, concurrent-edit rejection, hostile source-marker rejection, checksum-before-publication behavior and existing-version protection. Real authenticated GitHub writes, branch protection, credential unlock, commit/tag correspondence and asset download must be tested in the intended repository. 

API design references: [Git trees](https://docs.github.com/en/rest/git/trees), [Git references](https://docs.github.com/en/rest/git/refs), [Releases](https://docs.github.com/en/rest/releases/releases).

## Before confirming

Saved Layouts/QR and Layouts/Designer user files are excluded from repository source and are rejected as release-manifest entries. Build from clean source; the builder rejects unknown files, saved layouts and user data. Runtime bytes must match the trusted Publisher installation's reviewed official inventory. The exact source upload inventory is displayed after validation; review it before confirming publication. Desktop and CI publishing run the same package validation.


---

[Application guide](../README.md)
