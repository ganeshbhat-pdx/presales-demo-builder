---
name: new-demo
description: Start a new customer demo in this folder. Use when you want to set up a demo for a new customer or project, say "start a new demo" or "new demo for [customer]", or when the "Start a new demo" panel did not appear (for example in VS Code or a narrow window).
user-invocable: false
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

## 2. Ask for the names (one short message)

Send one message like this and wait for the reply:

> Let's set up the demo. Please tell me:
> 1. The customer's name
> 2. The project name (what the customer calls this piece of work)
> 3. The app's name, if it has one (optional)
> 4. The customer's website (optional)
> 5. Who will watch the demo, by role (optional), and the demo date if you know it
> 6. Where their files are: the folder holding what they sent (optional; I copy it and never change it)

Accept answers in any shape. If the customer or project name is missing, ask for just that one.
Never guess or invent a name. Do not look anything up yet.

People are described by role, never by name. If they name people in the audience ("Sarah Jones
and her team"), keep only the roles ("the operations manager and her team") and do not repeat the
names back.

## 3. Ask the choices

Skip any question their first reply already answered. Otherwise make one AskUserQuestion call
with these four questions (put each consequence in the option's description). The first one, the
kind of project, decides how the whole demo tells its story, so it carries a small `preview` sketch
on each option (shown below the table).

| header | question | options (label: description) |
|---|---|---|
| Project | What kind of project is this? | New build: something they do not have yet; the demo shows their day today, then the same day with the new app. / Modernisation: it replaces a system they use now; the demo shows what we keep, fix and add, using screenshots of that system. / Adds to what they already have: a new app beside or on top of a product they keep; built like a new build, and their product appears as a connected system, never rebuilt. |
| Releases | Will this be delivered in one go, or in phases? | One release: everything in the demo is in scope. / Phased: later-phase features appear as clearly marked "coming later" chips. |
| Extras | Which extras do you want? The prototype, demo script and requirements document are always made. (multiSelect) | For PDX briefing: a narrated internal walkthrough for the PhoenixDX team, hidden inside the prototype. / Sizing workbook: a spreadsheet the architects fill in with effort estimates. |
| Web search | May I look up the customer's public website, brand and industry online? | Yes, search: better colours, wording and industry knowledge; only public information about the customer and their industry is looked up, and none of your files are uploaded to any website. / No, files only: I work only from the files you give me. |

Previews for the Project options, one per option (ASCII, as written: each is under 12 lines and
44 characters, and shows the shape of the story, never numbers):

New build:
```
What you told us
      v
Your day today
  who does what, hand-offs, waits
      v
The same day with the new app
Everything in it is new
```

Modernisation:
```
What you gave us, what you told us
      v
Your current screens
      v
Kept  |  Fixed  |  New
Best with screenshots of the
system they use now
```

Adds to what they already have:
```
Their product  <---->  The new app
(stays as it is)       (all new)
      v
Your day today, then the same
day with both, connected
```

If they pick "Adds to what they already have", ask in one plain line, and wait: "What do they
already have that this adds to? A few words is enough, for example 'their client portal'." It
becomes `--existing` in step 4. Never ask anything about old screens for a new build: it has none.

Then one more AskUserQuestion call, always with the first three questions (Engagement, Expert,
Run) and with the fourth (Voice) only if "For PDX briefing" was chosen:

| header | question | options |
|---|---|---|
| Engagement | What kind of engagement is this? | Work it out from the files (Recommended): I read their documents, tell you what I think it is and why, and check it with you when we plan. / OutSystems (ODC or 11): built on OutSystems; I take OutSystems Developer Cloud unless their files say OutSystems 11, and check it with you when we plan. / Agentic OutSystems: AI agents, models and tools built on OutSystems Developer Cloud; the demo shows what the agents do, honestly marked, and the blueprint designs them. / AI-first: an AI-first solution where agents, the model, tools and their knowledge come first; the blueprint designs the agents, their checks and how we test them. |
| Expert | Shall I make you an Instant Expert pack, a private crash course on their industry? | Yes, make it (Recommended): their processes, the words they use with how to say them, the measures that matter, tough questions, a quick quiz and a one-page cheat sheet, so you sound like an insider in the room. Internal, never shown to the customer. / No thanks: skipped; say "make me the Instant Expert" any time to add it. |
| Run | Shall I build it all by myself, or stop for you at each step? | Autopilot (Recommended): I build the whole demo, take the recommended answer at each step and note why, and you review everything at the end. / Step by step: I stop at each checkpoint so you can look, choose and refine. |
| Voice | Should the For PDX briefing have a spoken Australian voice? | Yes, voice: sounds natural; the briefing script (which never names people) is sent once to Microsoft's speech service to make the audio. / No, captions: timed captions with no sound; the script is not sent to any speech service. |

The Instant Expert pack is on unless they say no: if the question was skipped or the answer is
unclear, make it. The engagement defaults to working it out: a skipped or unclear answer is
"Work it out from the files". Typed answers: "OutSystems 11" or "O11" is OutSystems 11; any other
platform ("Power Apps", "not decided") is another platform, and its name goes in step 4.

If they type their own answer ("Other"), work out what they meant. If it is still unclear, ask
again in one plain sentence. Do not ask anything else here: roles, screens and the demo story
come later, in the plan.

## 4. Create the project

Run this as one command, with double quotes around every value (remove any double quote that is
inside a value; em and en dashes become hyphens automatically):

```
python "PLUGIN/templates/scaffold/scaffold.py" --project . --init --customer "<customer>" --project-name "<project>" --type <new-build|modernisation> --release <single|phased> --engagement <type> --briefing <yes|no> --expert <yes|no> --sizing <yes|no> --research <yes|no> --voice <yes|no>
```

Add `--mode autopilot` or `--mode guided` from the Run answer (skipped or unclear: autopilot), and
`--inputs-from "<folder>"` when they named a folder of files (the scaffold copies it into
`00_Inputs` and never changes the original). Add only what they gave you: `--app "<app name>"`, `--website "<site>"`,
`--audience "<roles>"`, `--demo-date YYYY-MM-DD` (convert any date they gave), and
`--notes "<anything else useful they said>"`.

| answer | flag |
|---|---|
| New build / Modernisation | `--type new-build` / `--type modernisation` |
| Adds to what they already have | `--type new-build --existing "<what they already have, in their words>"` |
| One release / Phased | `--release single` / `--release phased` |
| For PDX briefing ticked / not | `--briefing yes` / `--briefing no` |
| Sizing workbook ticked / not | `--sizing yes` / `--sizing no` |
| Yes, search / No, files only | `--research yes` / `--research no` |
| Yes, voice / No, captions (or no briefing) | `--voice yes` / `--voice no` |
| Instant Expert: Yes, make it / No thanks | `--expert yes` / `--expert no` |
| Work it out from the files | `--engagement unsure` |
| OutSystems (ODC or 11) | `--engagement outsystems-odc` (typed "OutSystems 11": `--engagement outsystems-o11`) |
| Agentic OutSystems / AI-first | `--engagement outsystems-agentic` / `--engagement ai-first` |
| another platform (typed) | `--engagement other`, then straight after the command: `python "PLUGIN/templates/scaffold/dc.py" set engagement.stack '["<the platform they named>"]' --project .` |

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
