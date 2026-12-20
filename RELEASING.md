# Releasing GameCubicle

Every milestone ends with a release: a pull request, a green `ci-ok` check on the
PR, a merge to `main`, a green `main` run at the merge commit, then a tag and a
GitHub Release. Nothing starts the next milestone on a red or unmerged `main`.

## Version policy

- The product version lives in `VERSION` and is read by `CMakeLists.txt`.
- Versions are `MAJOR.MINOR.PATCH`. The first public preview is `0.1.0`.
- GSD milestone labels (`v1.5`, …) are planning checkpoints, not release
  versions. Release notes name the milestone; the tag carries the product
  version.

## The flow

1. **Branch and PR.** Push the work branch and open a pull request to `main`.
   The `pull_request` trigger runs the native, sanitizer and adapter lanes plus
   the `ci-ok` rollup.
2. **Required check.** `ci-ok` is the only required status check. It fails if any
   lane is skipped, cancelled or failed. `main` runs are never cancelled.
3. **Merge.** Merge only with `ci-ok` green on the exact head commit.
4. **Green main.** Confirm the `push` run at the merge commit is green. That
   commit is the release candidate.
5. **Tag.** Create an annotated tag `vX.Y.Z` on the green `main` commit.
6. **Release.** The `release` workflow builds the DOL-free core-only ZIP from the
   exact tag in the pinned Debian container, writes `SHA256SUMS`, creates a
   **draft** release, downloads the uploaded assets and verifies them, publishes,
   then downloads the public assets and verifies them again.
7. **Record.** Note the release in `CHANGELOG.md` and the planning milestone.

## Assets

Publish: `gamecubicle-core-preview-linux-x86_64.zip`, `SHA256SUMS`, the release
notes and the source tag.

Never publish: game DOLs or ELFs, the upstream 2048 source, the Steam Deck
preview ZIP that bundles a DOL, `.local/` content, or the producer archive. See
[the rights decision](docs/release-rights-v0.1.0.md).

## Release workflow inputs

`release.yml` runs on a `v*` tag push or by `workflow_dispatch` with:

- `tag` — the existing tag to release (required for dispatch);
- `dry_run` — build, create the draft and verify, but do not publish.

The workflow refuses a tag whose `VERSION` differs from the tag, a commit that is
not on `main`, an existing published release, or an asset set that does not match
the manifest.

## Recovery

A failed release is retried by dispatch, never by editing the workflow:

```sh
gh workflow run release.yml -f tag=v0.1.0
```

A draft that must be discarded is deleted with `gh release delete <tag> --draft`.
Never move a published tag or replace a published asset; cut a new version.

## Branch protection

`main` requires the single check `ci-ok` and a pull request. The owner (or an
admin token) applies it once:

```sh
gh api -X PUT repos/szTheory/gamecubicle/branches/main/protection \
  -f required_status_checks.strict=true \
  -f 'required_status_checks.contexts[]=ci-ok' \
  -F enforce_admins=false \
  -F required_pull_request_reviews.required_approving_review_count=0 \
  -F restrictions=null
```
