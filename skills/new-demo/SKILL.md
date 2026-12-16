---
name: new-demo
description: Start the Demo Builder - the PhoenixDX presales builder. Four short sections (about them, the need and their files, the room, notes), each of the first three checked and approved before the next, with anything left blank looked up and shown to you first; then it builds the whole presales pack - research, demo app (after you pick one of three designs), client pitch, script, Instant Expert, BRD and sizing. Also checks a section when the New demo panel's Check button asks (args "check" and the section name). Use for "/demo-builder", "start a new demo", "new demo for [customer]", "build a demo", "check section 2 of my new demo", or when the New demo panel did not appear.
---

# Start a new demo

You are setting up a PhoenixDX presales demo for a salesperson. Onboarding is a short
questionnaire in four sections, always in this order, and nothing moves on without them:

| | Section | What it holds |
|---|---|---|
| A | About them | the company (the only required answer), their website, roughly how many staff |
| B | The need | what they need, why now, what we would build it on, new or replacing or adding to, who uses it, and their files (a folder or one file such as a zip) |
| C | The room | who you present to and their position, who else is there, the demo date |
| D | Notes | anything else you heard; no check, it goes straight to the review |

For each section: they fill in what they know, **you check it** (does it make sense, does it fit
what we know), **you research what they left blank** and show it to them in plain text, and
**they approve** before the next section appears. D (notes) has no check. After D, one summary of everything, they
approve, and then you make it.

There are two ways in, and this skill serves both:

- **The panel** (the main way in, Claude Code on their computer). The panel shows one section at a
  time. Its Check button sends "Check section N of my new demo: <title>" and calls this skill with
  args `check <section>`: follow "Checking a section from the panel" below and nothing else.
- **The chat** (the panel cannot show, or they asked here): steps 0 to 5.

**How you talk to them.** Direct and short: the verdict first, then at most a few lines. No
greetings, no recap of what they said, no "great question", no paths, tool, script or skill names,
file formats or jargon. They should feel they answered a few quick questions, nothing more.

**Fast.** A section check takes about 30 seconds: at most two web searches for the section, run
together in one turn, and no page fetch unless a search result leaves the answer open.

**Where the plugin is.** When this skill loaded, Claude Code printed "Base directory for this
skill". The plugin folder is two levels above it (`<base>/../..`). Below it is called PLUGIN.
Write it with forward slashes. If no base directory was shown, Glob
`~/.claude/plugins/**/demo-builder/**/templates/scaffold/scaffold.py` (only under
`~/.claude/plugins`) and use the highest version. Run every command from the folder Claude Code
was opened in (the project folder).

## Checking a section from the panel (args `check <section>`)

`<section>` is `about`, `need` or `room` (Notes are never checked). The panel has already saved every answer,
and `inputsSeen` in answers.json says what their files hold ("1 zip file", "3 documents, 2 screenshots").
`onboard` below means `python "PLUGIN/templates/scaffold/onboard.py"` (use `python3` if `python`
is not found); the project has no tools of its own yet.

1. `onboard show` prints every answer, which fields were left blank ("blank: work it out"),
   which sections are approved, and whether web research is allowed.
2. **Check** the section's answers, and **research** what it left blank (the table below). Keep it
   quick: about 30 seconds, at most two web searches for the section (run together), public sources only. If web
   research is not allowed, check only and say that blanks will be worked out from their files.
   Never log in anywhere. Describe people by role; for the person they present to, use only their
   public professional profile (role, company bio, press); never their personal life, contact
   details or any sensitive attribute, and never infer one.
3. **Tell them, in plain text**, before anything else: a verdict line, then a small table of each
   field you found or have a doubt about (skip fields that are simply fine), at most 5 lines in
   all. End with: "Approve in the panel, or tell me what to change."
4. **Record it** so the panel shows it, in one command:
   `onboard check <section> --status ok|attention --say "<line>" ... --found "<field>=<value>|<where it came from>" ...`
   - `--status attention` when something needs their eye (a website that is not the company's,
     two companies with that name, notes that contradict an answer); otherwise `ok`.
   - `--say`: at most four short plain lines, the same points as your message.
   - `--found`: one per blank field you found an answer for, with the panel's value (the lists
     below). It only fills blanks: anything they typed stays theirs, and the tool refuses a found
     value for it. Say what you think of their own answers with `--say`.
5. End the turn. The panel shows the verdict, fills in what you found and waits for Approve.

What to check and look up, section by section:

| Section | Check | Look up when blank (the panel's value) |
|---|---|---|
| about | the company exists and is the one they mean; the website is its official site; the size fits | `website` (domain only), `companySize` (`1-50`, `51-250`, `251-1000`, `1001-5000`, `5000+`). No company: the panel will not send one; in the chat, ask for it |
| need | the need is clear enough to build a demo on and fits this company; the platform fits the need; their files, if given, exist (say what kinds, from `inputsSeen`; "not found" means ask for the right path) | `need` (the most likely need for this company in one line, marked as our reading), `driver` (`cost`, `legacy`, `growth`, `experience`, `efficiency`, `ai`, `compliance`), `engagement` (`outsystems-odc`, `outsystems-o11`, `outsystems-agentic`, `ai-first`, `other`), `projectType` (`new-build`, `modernisation`, `extension`), `existingSystem` (with `extension` only), `users` (`staff`, `customers`, `both`, `partners`) |
| room | the position fits the person and the company; the date is ahead and not a weekend or public holiday where they are | `personRole` (from their public professional profile), `audience` (the roles likely in the room for this need, as roles). The demo date and the name are theirs alone |

**They reply in the chat instead of the panel.**
- "Looks good", "yes", "approve": `onboard approve <section>`, then one line: "Approved. The next
  section is showing in the panel."
- A correction: the panel holds the answers, so say in one line where to change it ("Change the
  website in the panel, then press Check again"), and record it if it is a standing rule.

Never create the project from here, and never ask the other sections' questions: the panel moves
on by itself once the section is approved, and its last step is Build.

## 0. Is the panel possible here? (silently)

Run `python -c "import os;print(os.environ.get('CLAUDE_CODE_REMOTE',''))"` (or `python3`). If it
prints `true`, this is a cloud session (a Claude Project thread or Claude Code on the web). The
Demo Builder panel is a mod, and mods only load in Claude Code on the person's own computer: the
Code tab of the Claude desktop app (with a local folder), the terminal, or Cowork. Say, in two
lines: "The Demo Builder panel can't open here, because this is a cloud thread. Open the Code tab
in the Claude desktop app, pick an empty local folder, and type /demo-builder to get the panel.
Or I can take the same answers here in chat, one section at a time." Carry on with step 1 only if
they want chat.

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

## 2. The four sections, one at a time

The chat follows the panel exactly: one section per message, checked, blanks researched and shown,
approved, then the next. If their first message already answered some of a section, use it and
ask only for the rest.

**2.1 Ask the section.** One short message, then wait:

| Section | Send |
|---|---|
| A | **New demo, 1 of 4: about them.** The company, their website, and roughly how many staff. Tell me what you know; anything you leave out, I look up. |
| B | **2 of 4: the need.** What they need (even something vague), why now, what we would build it on if you know (OutSystems Developer Cloud, OutSystems 11, Agentic OutSystems, AI-first), whether it is new, replaces a system they use, or adds to one they keep, who will use it, and where their files are (a folder or a zip). All optional. |
| C | **3 of 4: the room.** Who you will present to and their position (the name stays private), who else will be there, and the demo date. |
| D | **4 of 4: notes.** Anything else you heard. Optional; no check, straight to the summary. |

The company is the one required answer: without it, ask for it in one line before going on.
Everything else is optional. Never guess or invent a company. People named in the room become roles, except the main
person, whose name is kept private.

**2.2 Check it and research the blanks**, exactly as the table in "Checking a section from the
panel" says (same checks, same limits, same privacy rules). Keep a note of every answer you found
and where it came from: it goes in the project at step 4.

**2.3 Show it in plain text**: the verdict line and the small table (what they said, what you
found and where from, anything that needs their eye), at most 5 lines.

**2.4 Approve.** One AskUserQuestion, header the section name (`About them`, `The need`, `The room`,
`Files`), question "Is this right?":
- "Yes, next section (Recommended)": "I move on to the next section." (after D: "I show you
  everything on one page before I build.")
- "Change something": "Tell me what to change; I check it again."

On a change: take it, check that part again, show it again, and ask again. Move on only on yes.

## 3. Approve, then make

After D, one message with everything on one page: a table by section, each answer with "(found)"
where research filled it, one line per section. Then one AskUserQuestion, header `Build`, question
"Build the demo from this?":
- "Yes, build my demo (Recommended)": "I set up the project and start: research, the plan, three
  designs for you to pick from, then the demo app and everything else."
- "Change something": "Tell me what to change; I show it again before building."

Build only on yes.

## 4. Create the project (chat only; the panel's Build button does this itself)

Run this as one command, with double quotes around every value (remove any double quote that is
inside a value; em and en dashes become hyphens automatically):

```
python "PLUGIN/templates/scaffold/scaffold.py" --project . --init --customer "<company, or Prospect>" --project-name "<company> demo" --type unsure --release unsure --engagement <type> --briefing yes --expert yes --sizing yes --research yes --voice no --mode checkpoints
```

Add every approved answer, theirs and the ones research found: `--need "<what they need, in
their words, or the reading they approved>"`, `--driver`, `--size`, `--users`, `--website "<site>"`, `--person-name "<who they present to>"` and
`--person-role "<their position>"` (private; the client reviewer is built from them), `--audience "<other roles in the room>"`, `--inputs-from "<folder>"`,
`--notes "<anything else>"`, and `--type modernisation|new-build` when they said so or approved
it (a new build that adds to a product they keep: `--type new-build --existing "<what it is>"`).

When research found any answers, record where each came from straight after the command, as one
JSON object of field and source:
`python "PLUGIN/templates/scaffold/dc.py" set brief.researched '{"website": "their official site", "companySize": "about 1,800 staff on their careers page"}' --project .`

If they named a folder of files, or one file such as a zip, `--inputs-from` copies it into `00_Inputs`
and never changes the original (intake unpacks zips). Convert any demo date they gave to `--demo-date YYYY-MM-DD`. If they typed a platform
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
