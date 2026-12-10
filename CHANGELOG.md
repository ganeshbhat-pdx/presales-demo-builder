# Changelog

All notable changes to `demo-builder` are recorded here. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

Planned, in priority order:
- A stronger path for vague briefs, such as "biz ops for an insurer": guided questions in the panel and a people-research lens limited to public professional context.
- Show "Autopilot" on the progress band, and a Decisions card in the Demo Studio.
- Offer two or three solution options and let the presenter pick one before the build.
- Infer the release approach from the documents instead of asking up front.
- A model choice per agent.
- A cleaner onboarding panel.

## [0.5.0] - 2026-12-10

### Added
- **Autopilot mode**, the default for new projects. The run goes from intake to handover without waiting. Each question that has a recommended answer is answered automatically and logged with its evidence in `.demo-builder/decisions.md` (`dc decide`). Each checkpoint becomes one self-review round instead of waiting for "Perfect, carry on". The salesperson reviews everything once at handover and can still open any piece in the normal refine loop. Autopilot still stops to install helper programs, before sending anything off the computer that wasn't allowed at onboarding, and when a stage is blocked. Rules: `skills/build-demo/references/autopilot.md`.
- **Files folder in the onboarding panel** ("Their files"). Point it at the folder the customer sent. At setup the scaffold copies it into `00_Inputs/` once, skips version-control, build and OS clutter, never overwrites, and never changes the original (`--inputs-from` on the command line).
- **Run choice in the panel and in `new-demo`**: Autopilot (on by default) or step by step (`--mode autopilot|guided`, `dc set mode ...`).
- **No-files path on autopilot**: with an empty inputs folder and web research allowed, it builds from the onboarding answers and the research instead of stopping, and records each assumption as a decision.
- `dc mode` and `dc decide` commands. A test covers `buildProject` writing `mode` and `inputsFrom`.

### Changed
- Projects made before 0.5.0, which have no `mode`, read as guided, so they behave exactly as before.
- The slash command is now `/demo-builder` (and `/demo-builder research`) instead of `/demo`, so it doesn't clash with Asaf's `demo-creator` when both are installed.

### Checked
- Scaffold: copied a sample folder (it skipped `.git`, `node_modules` and `Thumbs.db`), and a second run copied nothing new. `dc mode`, `dc decide` and `dc set mode` were checked, including rejecting a bad value.
- Panel: `register.tsx` and its tests compile, and `buildProject` returns `autopilot`, `guided` and the cleaned folder path. The full mod test suite still needs a machine where hook modules are allowed: run `claude plugin test .`.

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
