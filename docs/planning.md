# Private OpenGSD planning

The public checkout's planning mount point is `.planning/`. A normal clone
builds and runs its checks without that directory or private GitHub access.
Maintainers use a separate Git checkout at the mount point. The public tree
records the location and attachment procedure. GitHub access and the
repository URL are supplied locally.

From the public checkout, using the private repository name supplied to you
and authenticated GitHub CLI and Git access:

```sh
python3 tools/planning.py attach OWNER/PRIVATE_REPO
```

Use OpenGSD from the public project root as usual. After a planning session,
save and push the planning changes with one command:

```sh
python3 tools/planning.py sync -m "Record planning progress"
```

Use `save` for a local checkpoint. Sync checks GitHub visibility and uses a
normal, fast-forward-only push. If another checkout advanced planning, fetch
and reconcile in the private checkout before syncing again. A Git push
failure leaves the local planning commit available for the next sync.

OpenGSD reads and writes the same files in that checkout. Leave its
`commit_docs: false` setting in place. The standard GSD Git commit helper
targets the code repository, so it skips commits in this layout. Commit
implementation files through the public repository and let the script save
planning artifacts separately. The script verifies that OpenGSD is configured
to run the public normal and ASan/UBSan commands from `tools/regression.json`.

Run `python3 tools/planning.py install-hooks` in public clones that will make
commits or push. Git also installs these guards during attachment and save.
For a custom hooks directory, integrate the `pre-commit` and `pre-push`
subcommands into its existing hooks. The installed hooks guard the public index and inspect outgoing commit trees,
including intermediate commits that added and later deleted a private path.
A full public clone is required for that push check. Hooks are local and can
be bypassed, so review what you commit and where you push it.

Put library inventories, local paths, personal game notes, logs, and raw
machine results in `.local/` or outside both repositories. Run broad
filesystem scanners with `.planning`, `.local`, and build output excluded.
For publication reviews, scan the tracked public files and outgoing Git
objects. Files in older public revisions and existing clones remain
accessible. Keep historical refs holding unpublished planning content local.

The public tests retain only their reviewed source inventory and gate-decision
inputs. Older fixture receipts may still use historical path keys. The
current verifier reads the public evidence and checks it against those pins.
Historical producer and timing tools can still require their original
checkout and authorization.
