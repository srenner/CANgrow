---
name: Firmware Release
description: Prepare a CANgrow node firmware release with version bump, human-reviewed release notes, and built site zip.
---

# Firmware release

Use when node firmware changes and a new downloadable release is needed.

## Rules

- Read `AGENTS.md` first. Never run git commands that change state without
  explicit permission.
- Do not deploy or commit. Leave changes in the working tree and report them.
- Release notes need human input. Draft them from the diff, but wait for the
  human to confirm or edit the wording before finishing.

## Node mapping

| Node | Source | Manifest name | Public zip |
|---|---|---|---|
| environment | `src/nodes/environment` | `cangrow-env` | `site/public/firmware/cangrow-env-v<protocol>.<seq>.zip` |
| plant | `src/nodes/plant` | `cangrow-plant` | `site/public/firmware/cangrow-plant-v<protocol>.<seq>.zip` |

## Workflow

1. Identify the changed node type from the working tree diff.
2. Read `src/nodes/<node>/version.py`.
   - Propose incrementing `BUILD_SEQ` by 1 for firmware changes.
   - Propose incrementing `PROTOCOL_VERSION` only for wire-protocol changes.
   - Ask before editing `version.py`; confirm the requested version.
3. Create or update
   `site/src/content/releases/<node_type>-v<protocol_version>.<build_seq>.md`.
   Use this frontmatter:

   ```yaml
   ---
   title: <Environment|Plant> firmware v<protocol_version>.<build_seq>
   node_type: <environment|plant>
   protocol_version: <protocol_version>
   build_seq: <build_seq>
   release_date: "<YYYY-MM-DD>"
   zip: /firmware/<manifest-name>-v<protocol_version>.<build_seq>.zip
   ---
   ```

   Add short release-note bullets based on the actual changes. Ask the human to
   review or edit the note, then use their confirmed wording.
4. Once the release note exists and matches the version, build the zip from the
   repo root:

   ```bash
   python3 src/nodes/tools/build_release.py --node <environment|plant>
   ```

5. Verify:
   - `site/public/firmware/<manifest-name>-v<protocol_version>.<build_seq>.zip`
     exists.
   - The release note's `node_type`, `protocol_version`, `build_seq`, and `zip`
     path match `src/nodes/<node>/version.py` and the built zip.
   - No missing-release-note or version-mismatch warning was printed by the
     build.
6. Report the version, release note path, zip path, and any verification that
   was not run. Do not commit, push, or deploy unless explicitly asked.
