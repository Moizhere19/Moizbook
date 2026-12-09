# Install Moizbook V1 offline

From a reviewed checkout, use Python 3.10+ to build a new portable artifact and
verify all archived bytes against its manifest:

```sh
python tools/build_moizbook_release.py --destination Moizbook-1.0.0.zip
python tools/build_moizbook_release.py --verify Moizbook-1.0.0.zip
```

Extract the verified ZIP to a clean location. From the extracted `moizbook-v1`
folder, install into a Codex project folder that already exists:

```sh
python tools/install_moizbook.py --project /path/to/project
```

The installer places the skill in the project's `.agents/skills/moizbook`
folder, with its runtime inside that skill. It installs no dependencies,
does not connect accounts, and will not replace an existing skill. Open the
project in Codex and invoke `$moizbook`. From the installed skill's `runtime`
directory, you can also run help for an offline command:

```sh
python -m moizbook.release_gate --help
python -m moizbook.sales_ledger --help
```

The portable ZIP contains the Moizbook skill and local runtime, not the legacy
BeyondWords skill, credentials, a publishing account, or a product listing.
The unchanged MIT license is provided alongside the skill. File-level SHA-256
checks detect accidental changes; they do not authenticate who made a ZIP.
Obtain artifacts from the expected source. Keep actual project records outside
the release source directories.
