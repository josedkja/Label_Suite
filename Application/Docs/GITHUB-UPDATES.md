# Updates and managed storage

Open Settings → Updates to check the configured public repository josedkja/Label_Suite. The section distinguishes up to date, newer release and check failure. Reselect Updates to retry. There is one Update action and no startup network check.

Only newer published stable releases with the full Windows ZIP, expected asset URL, valid size and GitHub SHA-256 digest are accepted. TLS/redirect hosts, archive paths/types/limits and all manifest file hashes are checked. Re-verification occurs before process launch. Source-only archives cannot update the installed app. No client GitHub credential is needed.

Update and restart downloads/verifies, closes the installed suite, applies per-user transactional setup with visible progress, and reopens it. Setup waits for the verified new instance before reporting success. Saved settings and inventory remain; if setup detects a draft it asks before discarding any unsaved label work. Restart failures remain visible. Close older installer/update windows if setup reports lock contention. No elevation is requested.

Closing Settings before the update process starts cancels the pending launch. Reopen Updates to retry. If an uninstall is interrupted after files begin moving, rerun the extracted installer and choose **Finish removal** before reinstalling. Support exports retain bounded, redacted events from this and earlier versions.

## Temporary recovery and success cleanup

The installer marks a pending transaction before replacement. A verified snapshot and atomic deployment rollback protect against failure. A pending or failed installation prevents old recovery deletion. A successful installation receives a new installation ID; the new app must start and verify its installed file manifest before acknowledging that ID. Only then are managed recovery copies, completed update caches and verified .previous version folders eligible for deletion.

Deletion checks leases, native runtime use and the setup lock. Newer/uncompleted downloads and live processes are not removed. Locked files are retried after startup and periodically while the app runs. Unknown/unverifiable old folders are preserved for manual review instead of guessing that their contents are disposable. No downloaded ZIP outside the app's managed directories is targeted.

Legacy .log files in the application's old Logs folder are deleted. Current Diagnostics event JSONL files remain bounded and redacted; new Docu Cam records keep serial, time and copy count locally. Existing records are left untouched.

Temporary recovery copies live in `%LOCALAPPDATA%\DKJALabelSuite\Recovery` when retained. Automatic rollback/recovery remains available when installation fails. There is no permanent Restore previous version button after successful verification; use a trusted offline installer if a later downgrade is deliberately needed.

## Trust and Publisher

Checksums provide integrity, not independent signing. Protect the maintainer account, scope/expire tokens and perform Windows acceptance. Live repository permissions and branch protection are not changed by the installed updater. Publisher can update managed source and publish releases; see [Publisher source updates](PUBLISHER-SOURCE-UPDATES.md). Source commits and release publication are separate transactions.

## Working folders and sharing locks

The updater explicitly starts helpers in their verified package folder. Both graphical setup entry points also detach from any inherited installed working directory before starting workers, so older clients can launch this release safely. Running the installer from inside the installed target or with that target's runtime is rejected. Directory activation retries only Windows sharing/lock errors 32 and 33 for at most 15 seconds; access-denied errors are not bypassed. If activation fails, metadata remains untouched or rolls back with the previous folder. Logs use fixed stage messages and error codes rather than raw paths.

## Saved QR layouts

User-selected layouts are stored under the user profile outside installed application files. Updates copy earlier layouts into this separate area without replacing newer user copies. Do not publish layouts.

Designer files are complete user documents containing text and embedded monochrome images. They follow the same update/removal retention path as QR templates, with separate count/size limits, and remain excluded from source and release manifests.

## Integrated Printer Kit
Starting with 3.0.48 the reviewed source inventory includes Printer Kit.
The installed suite and Printer Kit share one version, package and update.
Keep the helper closed for replacement. No driver exports or local queues
are part of the release. Existing standalone copies are independent.


---

[Application guide](../README.md)
