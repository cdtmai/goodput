# Changelog fragments

Changes that are not yet in [CHANGELOG.md](../CHANGELOG.md), one file per pull request. Name the file `YYYY-MM-DD-slug.md`, with the UTC date and a few words about the change. Start it with the section it belongs in, then write the entry:

```markdown
### Fixed

- What changed, for someone outside the project.
```

The sections are `Results`, `Added`, `Changed`, `Fixed`, `Removed` and `Decisions`. Links are relative to this folder, so start a link to a file in the repository root with `../`.

## At release

Move each entry into its section of `CHANGELOG.md`, together with anything already under **Unreleased**, rewrite relative links so they work from the repository root (drop a leading `../`, and put `changelog.d/` in front of links to files in this folder), and delete the fragment files. Keep this file.
