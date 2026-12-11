---
name: new-demo
description: Start the Demo Builder - the one-click PhoenixDX presales builder. Tell it whatever you know about the client (company, what they need, anything else), pick a few quick options, and it builds the whole presales pack by itself - research, demo app, client pitch, script, Instant Expert, BRD and sizing. Use for "/demo-builder", "start a new demo", "new demo for [customer]", "build a demo", or when the New demo panel did not appear.
---

# Start a new demo

You are setting up a PhoenixDX presales demo for a salesperson. This skill is the fallback for the
onboarding panel: it asks the same questions in chat, creates the project, then hands over to the
build-demo skill.

**How you talk to them.** Plain language only. No paths, no tool, script or skill names, no file
formats, no jargon. Short messages. They should feel they answered a few quick questions, nothing
more.

**Where the plugin is.** When this skill loaded, Claude Code printed "Base directory for this
skill". The plugin folder is two levels above it (`<base>/../..`). Below it is called PLUGIN.
Write it with forward slashes. If no base directory was shown, Glob
`~/.claude/plugins/**/demo-builder/**/templates/scaffold/scaffold.py` (only under
`~/.claude/plugins`) and use the highest version. Run every command from the folder Claude Code
was opened in (the project folder).

## 0. Is the panel possible here? (silently)

Run `python -c "import os;print(os.environ.get('CLAUDE_CODE_REMOTE',''))"` (or `python3`). If it
prints `true`, this is a cloud session (a Claude Project thread or Claude Code on the web). The
Demo Builder panel is a mod, and mods only load in Claude Code on the person's own computer: the
Code tab of the Claude desktop app (with a local folder), the terminal, or Cowork. Say, in two
lines: "The Demo Builder panel can't open here, because this is a cloud thread. Open the Code tab
in the Claude desktop app, pick an empty local folder, and type /demo-builder to get the panel.
Or I can take the same answers here in chat." Carry on with step 1 only if they want chat.

## 1. Check the folder (silently)

Look at the current folder before saying anything.

- `.demo-builder/project.json` exists: a demo already lives here. Say so in one line ("This folder
  already holds the <customer> demo, so I'll carry on with it.") and invoke the
  `demo-builder:build-demo` skill. Do not ask the questions again. Answers can be changed later
  with `python _tools/scaffold/dc.py set <key> <value>`.
- The folder is the home folder or a drive root, or it clearly holds something else (source code,
  a `.git` folder, `package.json`, many unrelated documents): stop and say, plainly: "Demos work
  best in their own empty folder. Make a new folder named after the customer (for example on your
  Desktop), open it in Claude Code, and say 'start a new demo' again." Carry on only if they say
  this really is the right folder.
- An empty folder, or one holding only the customer's files: carry on.

## 2. One message: whatever they know

The panel is the main way in. This skill is the same form in chat, for when the panel can't
show (some apps, narrow windows), and it must feel just as light. Send exactly this and wait:

> **New demo.** Tell me whatever you know, in any order. Nothing is compulsory:
> the company, their website, what they need (even something vague), who you'll present to,
> a folder of their files, and anything else you heard.

Accept anything. If the message names neither a company nor a need, ask for one of the two in one
line. Never guess or invent a company. People named in the audience become roles.

## 3. One card of quick picks

Then one AskUserQuestion call with these four questions (skip any their message already answered;
every option's description is its consequence; "Not sure" is always first and recommended):

| header | question | options |
|---|---|---|
| Why now | Why do they want this now? | Not sure (Recommended): I work it out from the research. / Replace an old system / Save staff time / Put AI to work |
| Size | Roughly how big are they? | Not sure (Recommended): I look it up. / Under 250 staff / 250 to 5,000 / Over 5,000 |
| Used by | Who will use it? | Not sure (Recommended): I work it out. / Their staff / Their customers / Both |
| Platform | What would we build it on? | Not sure (Recommended): I work it out from what they have. / OutSystems (ODC) / Agentic OutSystems / AI-first |

Map answers onto the scaffold flags in step 4: `--driver legacy|efficiency|ai` (typed answers:
cost, growth, experience, compliance), `--size 1-50|51-250|251-1000|1001-5000|5000+` (Under 250
→ 51-250, 250 to 5,000 → 1001-5000, Over 5,000 → 5000+), `--users staff|customers|both|partners`,
`--engagement unsure|outsystems-odc|outsystems-agentic|ai-first`. "Not sure" leaves the flag out
(or `--engagement unsure`). Ask nothing else: every extra is on, and the run is on autopilot.

## 4. Create the project

Run this as one command, with double quotes around every value (remove any double quote that is
inside a value; em and en dashes become hyphens automatically):

```
python "PLUGIN/templates/scaffold/scaffold.py" --project . --init --customer "<company, or Prospect>" --project-name "<company> demo" --type unsure --release unsure --engagement <type> --briefing yes --expert yes --sizing yes --research yes --voice no --mode autopilot
```

Add what they gave you: `--need "<what they need, in their words>"`, `--driver`, `--size`,
`--users` (step 3), `--website "<site>"`, `--person-name "<who they present to>"` and
`--person-role "<their position>"` (private; the client reviewer is built from them), `--audience "<other roles in the room>"`, `--inputs-from "<folder>"`,
`--notes "<anything else>"`, and `--type modernisation|new-build` only if they said so plainly.

If they named a folder of files, `--inputs-from` copies it into `00_Inputs` and never changes the
original. Convert any demo date they gave to `--demo-date YYYY-MM-DD`. If they typed a platform
that is not in the list, use `--engagement other`, then straight after the command run
`python "PLUGIN/templates/scaffold/dc.py" set engagement.stack '["<the platform they named>"]' --project .`
(typed "OutSystems 11": `--engagement outsystems-o11`).

A chosen engagement is stored with its onboarding answer as evidence and is not final: intake
checks it against their files and the plan confirms it with them in one question.

If `python` is not found, try `python3`. If the command refuses the folder (home folder or drive
root), give the advice from step 1 and stop. Any other error: read it, fix the command, run again.
Never write `.demo-builder/project.json` yourself.

If the folder already held the customer's files before setup, move them (with their sub-folders,
names unchanged) into `00_Inputs` and mention it in one line.

## 5. Hand over

Tell them, in two or three lines:

> Your <customer> demo project is set up. Next I check this computer has what the demo needs,
> open your Demo Studio (one page that fills in as we go), then read the customer's files.
> If you have not yet, put the customer's files in the 00_Inputs folder inside this project.

Add one line on which files help most for their kind of project. New build (or adds to what they
have): "Anything that describes how they work today helps most: notes, briefs, a request for
proposal, forms or spreadsheets they use." Modernisation: "Screenshots of the system they use now
help most, with any notes, briefs or spreadsheets." 

Then invoke the `demo-builder:build-demo` skill straight away (it finishes the setup, opens the
Demo Studio and carries on). Do not wait for another message.
