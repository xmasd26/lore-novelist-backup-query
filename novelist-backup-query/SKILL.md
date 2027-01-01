---
name: novelist-backup-query
description: Import a Novelist app backup (.nov) and answer keyword questions about the novel from the backup itself. Use when the user provides a .nov backup or asks where a character, setting, item, or phrase appears in their Novelist project, wants cards/chapters searched, or wants annotations and supplements kept in a portable file across AI tools.
---

# Novelist Backup Query

A keyword lookup tool for one Novelist project at a time. Data from
different books/projects must never be mixed.

## Core workflow: search first, associate second

1. When the user asks about their novel, **search the imported library
   first** with the script below. Quote hits with their card/chapter
   titles and the snippet containing the keyword.
2. Only if the search finds nothing, say so plainly, then offer
   association or inference — clearly labelled as not from the backup.
   Never present a guess as a backup fact.
3. Original text and the annotation/supplement layer are separate.
   Anything you write as a supplement goes into the annotations file,
   never into the imported library, and must be labelled as a
   supplement when shown.

## Import

The tool is a single Python 3 script using only the standard library:

```bash
python3 scripts/novelist_query.py import <backup.nov> \
  --config <config.json> --out library.json
```

- If the user has no config yet, start from
  `assets/example-config.json`, show them the collections it defines,
  and ask how they want plot / write / organize mapped to their own
  collection names. See `references/configuration.md`.
- For an updated backup, add `--existing library.json`. The import
  reports added / changed / unchanged / removed cards by fingerprint.
  Annotations live in a separate file and are preserved as-is,
  including manual placements.
- Empty shell chapters are skipped. Exclusion markers (for example
  draft/NG markers) are user-configured; ask the user for their
  markers instead of assuming any.
- Duplicate handling is user-configured: `pick-first`, `pick-last`,
  `merge`, `latest`, or `keep-both`.

## Search and read

```bash
python3 scripts/novelist_query.py search library.json "<keyword>" \
  [--annotations annotations.json]
python3 scripts/novelist_query.py show library.json <card-id> \
  [--annotations annotations.json]
```

Report per-collection hit counts, including collections with 0 hits.
`show` returns the full card plus previous/next card ids in the same
collection.

## Annotations and supplements (portable layer)

```bash
python3 scripts/novelist_query.py annotate annotations.json \
  --target <card-id> --kind tag|note|supplement|placement \
  --body "<text>" [--collection <collection-id>] [--author <label>]
python3 scripts/novelist_query.py annotations-merge a.json b.json \
  --out merged.json [--on-conflict newer|keep-both|fail]
python3 scripts/novelist_query.py annotations-export annotations.json \
  --out exported.json
```

The format is specified in `references/exchange-format.md`. Key
properties: stable ids that do not depend on import order, per-entry
fingerprints, timestamps, deterministic canonical export — importing
and re-exporting an unchanged file produces byte-identical output, so
the file can move between AI tools.

## Viewer

```bash
python3 scripts/novelist_query.py viewer library.json \
  [--annotations annotations.json] --out viewer.html
```

Produces one self-contained HTML file: keyword search, horizontally
scrolling collection chips with hit counts (hit collections are
highlighted), expandable cards, previous/next navigation, and the
supplement layer shown distinctly from the original text.

## Privacy rules

- The backup contains the user's unpublished writing. Do not upload it
  or quote more of it than the answer needs.
- Never invent settings, plot points, or card contents. If it is not
  in the search results, it is not established.
- One project per library file. If the user provides another book,
  import it into a separate library.

## Try it with fictional data

`assets/example.nov` is a fully fictional sample project and
`assets/example-config.json` a sample configuration. Use them to
verify the tool works before touching a real backup.
