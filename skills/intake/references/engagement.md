# What kind of engagement this is, and the likely stack (DESIGN 18)

Load this in step 7 of the intake skill. The salesperson should not have to know whether this is
an OutSystems Developer Cloud job, an OutSystems 11 job, Agentic OutSystems or an AI-first
engagement: their documents usually say. Work it out, write it down with the evidence, and leave
it **not confirmed**. The plan confirms it with them in one question; nothing downstream treats an
unconfirmed type as final.

## The five types (`dcstate.ENGAGEMENT_TYPES`)

| type id | what it means | signals in the files |
|---|---|---|
| `outsystems-odc` | built on OutSystems Developer Cloud | "ODC", "Developer Cloud", "ODC Studio", "ODC Portal", cloud native OutSystems, a new OutSystems customer with no estate |
| `outsystems-o11` | built on OutSystems 11 | "O11", "OutSystems 11", "Service Studio", "Integration Studio", "Service Center", "LifeTime", "eSpace", "Application Objects" or "AOs" in a sizing sheet, self-managed or on-premises OutSystems, an existing O11 estate to extend |
| `outsystems-agentic` | AI agents, models and tools built on ODC | "AI agent" or "agentic" together with OutSystems or ODC, "Mentor", "AI Agent Builder", an agent that drafts, triages or decides inside an OutSystems app |
| `ai-first` | an AI-first agentic solution (the platform follows the agents) | agents, LLMs, GPT, Claude, Copilot, RAG or retrieval, MCP, "an assistant that does the work", evaluation of model answers, no platform named or one that is not OutSystems |
| `other` | another platform, or not decided | another low-code or build platform named as the target, or a request that names none and gives no AI signal |

Evidence that counts most, strongest first:
1. A file that names the target platform for this work ("to be built on ODC", "extend our O11
   estate", "an agentic solution").
2. Effort or sizing in the platform's own units (OutSystems hours, Application Objects).
3. Systems they run now and want to build beside (an O11 factory, an Azure AI estate).
4. The research technology angle (public case studies, job advertisements by role, statements),
   added by the research skill later.
5. The onboarding answer (`"doc": "onboarding"` already in `engagement.evidence` when they chose).

## Confidence

| confidence | when |
|---|---|
| `high` | a file names the target outright, or two strong signals agree |
| `medium` | one strong signal, or several weaker ones that agree |
| `low` | only general hints, or signals that disagree (say so in the evidence) |

The onboarding answer alone is `medium`. When the files contradict the onboarding answer, the
files win, the confidence is `low` or `medium`, and the plan's question shows both.

## The likely stack

Three to six plain names specific to this customer, not a sales list: the platform, then what the
files say it connects to. Examples:
- ODC: "OutSystems Developer Cloud", "OutSystems UI", "Microsoft Entra ID for sign-in", "REST to
  their finance system".
- O11: "OutSystems 11", "OutSystems UI", "their on-premises SQL Server", "Integration Studio
  connector to their ERP".
- Agentic OutSystems: "OutSystems Developer Cloud", "OutSystems AI agents", "<the model provider
  they named, or 'model provider to confirm'>", "their document store for retrieval".
- AI-first: "<agent framework or 'agent framework to confirm'>", "<model provider>", "MCP servers
  for <their systems>", "retrieval over <their knowledge base>", "a web front end".
Never name a model, vendor or product the files and research do not mention, except as "to
confirm".

## Write it (not confirmed)

```
python _tools/scaffold/dc.py set engagement.type <type id>
python _tools/scaffold/dc.py set engagement.stack '["<name>", "<name>", "<name>"]'
python _tools/scaffold/dc.py set engagement.confidence <high|medium|low>
python _tools/scaffold/dc.py set engagement.evidence '[{"doc": "00_Inputs/<file>", "ref": "<page, slide or heading>", "quote": "<short paraphrase>"}]'
```

- Set the type first: a new type brings its own name and default stack, so the stack comes after it.
- Evidence: up to five pieces, strongest first, each `doc` a path from the project root (or
  `onboarding`), `ref` the place, `quote` a short paraphrase in plain words. Keep the onboarding
  piece when there is one. People by role, never names. Write quotes without apostrophes so the
  single-quoted command stays whole (`they do not`, not `they don't`).
- Never `engagement.confirmed true` here: only the person confirms it, at the plan.
- No signal at all: leave the type empty (null) and say nothing; the plan asks with the most likely
  type for this kind of app first, at `low` confidence.
- Files added later: read the new evidence, update the type, stack, confidence and evidence the
  same way, and if the type changes after the plan confirmed it, say so in one line (the tools
  unconfirm it; the plan's question runs again).

Also add each piece of evidence to the research board as an `inputs` fact (`"data": {"topic":
"stack"}`, cited to its file) in step 8, so the research board and the Instant Expert see it.

## Say it

One line in the intake finish, plain words, never "engagement type": "From their files this looks
like an OutSystems 11 job (they want to extend their current OutSystems estate). I'll check that
with you when we plan." With no signal, say nothing.
