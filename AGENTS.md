## Mandatory account privacy

The owner requires a pseudonymous GitHub account. Before creating commits or pushing from any new checkout, run `python3 .github/privacy/setup.py`. It configures this repository's Git identity and installs pre-commit, commit-message and pre-push checks. Every new owner-authored commit must use name `Archetype444` and email `235738739+Archetype444@users.noreply.github.com` for both author and committer. Clear conflicting `GIT_AUTHOR_*`, `GIT_COMMITTER_*` and `EMAIL` environment overrides. For API-created commits, set or verify the same noreply identity before updating a public ref.

Before publishing with Git or an API, run `python3 .github/privacy/guard.py all` against the exact outgoing commit history and review outgoing file contents, messages, PR/issue text, logs, screenshots and release assets for personal data. Never publish the owner's real email, real name, private paths, credentials or private backups. Never copy a personal email from account settings or old commit history into public content. Do not bypass hooks, disable the privacy workflow, or restore old email-bearing history. If a check fails, fix the data and recheck before publishing. Preserve upstream contributors' attribution when importing history.

GitHub's email privacy and email-exposure push blocking must stay enabled. The CI check runs after data reaches GitHub; passing CI does not replace the local pre-publication checks. When creating another repository for this owner, carry over this privacy policy and the `.github/privacy/` checks, install them before the first commit, and verify noreply identities before any GitHub write. Never claim a universal anonymity guarantee: other tools, bypassed hooks, new environments and external copies are outside these safeguards.


