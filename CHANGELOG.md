# Changelog

All notable changes to `demo-builder` are recorded here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

Planned, in priority order:
- Autopilot mode: click "Create my demo" and run end to end without stopping at checkpoints.
- Folder intake from the panel: point it at a folder of customer files instead of copying them into `00_Inputs/`.
- Guided path for vague briefs (for example "biz ops for an insurer"), with web research on by default.
- Offer two or three solution options and let the presenter pick one before the build.
- Infer the release approach from the documents instead of asking up front.
- A model choice per agent.
- A cleaner onboarding panel.

## [0.4.0] - 2026-12-10

### Changed
- Forked from `demo-creator` 0.3.0 and renamed to `demo-builder` so both plugins can be installed side by side. Skills are now `demo-builder:*`, a demo project's state lives in `.demo-builder/`, and the panel and band IDs are renamed so they don't clash.
- Version set to 0.4.0.

### Added
- `README.md` with diagrams of the pipeline and agents.
- `CHANGELOG.md`.
- `.claude-plugin/marketplace.json` so the repo installs as a plugin marketplace.

### Checked
- Created a demo project with the renamed scaffold, and `dc next` returned `setup`. The hook tests were not run.

## [0.3.0] - baseline

- The original `demo-creator` plugin by Asaf Alazraki, imported unchanged as the first commit.
