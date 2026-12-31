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
   The `pull_request` trigger runs the native, sanitizer and adapter lanes, the
   mutants job (the planted-mutant campaigns, on a normal and an instrumented
   build) and the `ci-ok` rollup.
2. **Required check.** `ci-ok` is the only required status check. It fails if any
   lane is skipped, cancelled or failed. `main` runs are never cancelled.
3. **Merge.** Merge only with `ci-ok` green on the exact head commit, and merge
   the pull request with a merge commit: the oracle history checks depend on
   commit ancestry, which a squash or a rebase rewrites.
4. **Green main.** Confirm the `push` run at the merge commit is green. That
   commit is the release candidate.
5. **Tag.** Create an annotated tag `vX.Y.Z` on the green `main` commit and push
   that tag by its own name (`git push origin vX.Y.Z`). Pushing it publishes.
6. **Release.** The `release` workflow builds the DOL-free core-only ZIP from the
   exact tag in the pinned Debian container, adds `anarch.dol` and
   `ANARCH-NOTICE.txt`, writes `SHA256SUMS` and plays that DOL on the packaged
   core. It then creates a **draft** release with the four assets, downloads them
   and compares every byte with the tested build output, publishes, and compares
   the public download the same way.
7. **Record.** Note the release in `CHANGELOG.md` and the planning milestone.

No draft is created before the release decision: do not dispatch the workflow
with a `tag` until then, because even a dry run creates a draft release. Delete
a dry run's draft before publishing: the workflow refuses a tag that already has
a release or a draft.

Old milestone tags such as `v0.6` and `v0.7` are a different series from product
versions: `v0.6.0` is a different ref from `v0.6`. They also match the
workflow's `v*` trigger, where the VERSION check refuses them. Push a release
tag by its own name, never with `--tags` or `--follow-tags`.

## Assets

Publish the release notes, the source tag and these four assets:

| Asset | Content |
|---|---|
| `gamecubicle-core-preview-linux-x86_64.zip` | the core-only package, with no guest image inside |
| `anarch.dol` | the Anarch game, built from the pinned upstream source and the project's platform code |
| `ANARCH-NOTICE.txt` | its provenance, license texts and digest |
| `SHA256SUMS` | the digests of the other three |

The only DOL published is `anarch.dol` with `ANARCH-NOTICE.txt`; never publish
any other DOL or ELF (including `anarch-slow.dol`, a test image), the upstream
2048 source, the preview ZIP that bundles a DOL, `.local/` content or the
producer archive. See [the first rights decision](docs/release-rights-v0.1.0.md)
and [the 0.6.0 inventory](docs/release-rights-v0.6.0.md).

## Release workflow inputs

`release.yml` runs on a `v*` tag push or by `workflow_dispatch` with:

- `tag` — the existing tag to release (required for dispatch unless
  `rehearse`);
- `rehearse` — run the build job on the dispatched commit and stop there;
- `dry_run` — build, create the draft and verify, but do not publish. It is true
  unless the dispatch says otherwise.

The workflow refuses a dispatch with neither `tag` nor `rehearse`, a tag whose
`VERSION` differs from the tag, a commit that is not on `main`, a commit with no
successful `push` run of `check.yml` on `main` (a pull-request or hand-started
run does not count), an existing release or draft of the tag, a tag on the
remote that is not an annotated tag of the commit that was built, or an asset
set that does not match the checkout: the four names, the recorded DOL digest,
the notice, the ZIP member list and `SHA256SUMS` (`tools/release_assets.py`).

## Rehearsal

A tag push publishes at once, so rehearse on the branch after any change to the
release workflow, the packager or the asset tool:

```sh
gh workflow run release.yml --ref <branch> -f rehearse=true
```

It needs no tag and publishes nothing: the build job assembles and verifies the
four assets and plays the DOL on the packaged core, and the publish job is
skipped, so no draft and no release are created. To check the built set locally:

```sh
gh run download <run-id> -n release-inputs -D <new-directory>
python3 -I tools/release_assets.py verify <new-directory>
```

## Recovery

A failed release is retried by dispatch, never by editing the workflow. The block
below looks at the release first. It deletes only a draft, which keeps the tag,
and it starts no retry for a public release. A retry that should publish needs
`-f dry_run=false`, because `dry_run` defaults to true.

```sh
state="$(gh release list --limit 1000 --json tagName,isDraft \
  --jq '.[] | select(.tagName == "v0.6.0") | .isDraft')" || state=unknown
case "$state" in
  true) gh release delete v0.6.0 --yes &&
        gh workflow run release.yml -f tag=v0.6.0 -f dry_run=false ;;
  "") gh workflow run release.yml -f tag=v0.6.0 -f dry_run=false ;;
  false) echo "v0.6.0 is public: do not delete it" ;;
  *) echo "the lookup failed or found two entries: nothing done" ;;
esac
```

If the release is already public, do not delete it and do not retry: the
workflow refuses it, and a rebuild need not give the same bytes. This is where a
failure of "Re-download and verify the public assets" leaves you. Compare what is
public with what the run tested, from a checkout of the tag and with two new
directories:

```sh
gh release download v0.6.0 -D <public-directory>
gh run download <run-id> -n release-inputs -D <tested-directory>
python3 -I tools/release_assets.py compare <tested-directory> <public-directory>
```

`RELEASE_ASSETS_PASS files=4` means the public assets are the tested ones: the
release stands, and the failed step is recorded with it. If they differ, do not
replace an asset; cut a new version. The run keeps `release-inputs` for seven
days.

The workflow builds tags from 0.6.0 on; older tags do not carry the asset tool.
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
