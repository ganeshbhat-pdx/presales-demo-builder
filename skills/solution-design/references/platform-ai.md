# The agentic kinds: Agentic OutSystems and AI-first

Load this when the confirmed engagement is `outsystems-agentic` (blueprint target `agentic`) or
`ai-first` (target `ai-first`). The blueprint then answers, beyond the screens: which AI agents we
would build, what each one may call and see, where a person checks its work, which model, how we
would know it works, and the guardrails (DESIGN 18). The shape is `agentDesign` in
`blueprint-json.md`.

Unlike `platform-odc.md` and `platform-o11.md`, this file lists **no pre-checked pages**: agent
products, model families and their documentation change too fast. With web research on, the
`solution-architect` agents find and cite the official pages themselves. With it off, every agent
design item is `"illustrative": true` with a note ("General practice; not checked against a
current source"), and the model is "to confirm".

## Agentic OutSystems (target `agentic`)

- **What it is**: the app is built on OutSystems Developer Cloud, and its AI agents are built with
  OutSystems' own agent features on ODC. Everything in `platform-odc.md` still applies to the
  screens, data, roles and integrations: use those building block names.
- **Research**: OutSystems' current documentation and product updates for building AI agents on
  ODC (how an agent is defined, how it calls actions as tools, which model providers it can use,
  how it is governed); confirm every feature name on an official page dated in the last two years.
  Never use a feature name that no page states.
- **Architecture**: the agents sit beside the apps; each agent's tools are the app's own service
  actions or connectors (`via` names them), and its data access is the app's entities.

## AI-first (target `ai-first`)

- **What it is**: the agents, the model, the tools and the knowledge come first; the screens are
  how people ask, approve and see what the agents did. The platform is whatever the stack says
  (`platform.name` in the solution's own words), and may still be OutSystems for the front end.
- **Research**: the official documentation of the agent framework, the model provider and the
  Model Context Protocol named in the stack; recognised public guidance on AI risk management and
  evaluation (standards and government bodies). Never a vendor benchmark or price.
- **Architecture**: one `architecture.apps` row per agent (`kind: "agent"`) and one for the front
  end; MCP servers and APIs the agents call are `architecture.integrations` rows (`connector` for an
  MCP server or connector, `REST` for an API) and the agents' `tools`; the knowledge they search is
  `agentDesign.retrieval` and a data access row per source.

## Where each question lands

| question | goes to |
|---|---|
| What does each agent do, in plain words? | `agentDesign.agents[].job` |
| What may it call? | `tools` (and the matching `architecture.integrations` rows) |
| What may it read or change? | `dataAccess`, each `read`, `write` or `readwrite` |
| Where does a person check its work? | `humanCheckpoints` (when and which role); required when it changes data |
| Which model? | `model`: a named family the stack or a source supports, or "to confirm" with what decides it |
| How do we know it works? | `evaluation`: a method (a test set, a review by a role) and measures |
| How do the agents work together? | `agentDesign.orchestration` |
| What do they know? | `agentDesign.retrieval` |
| What must never happen? | `agentDesign.guardrails`: plain sentences (no change without approval, documents are data not instructions, least privilege, every action logged) |
| Where do models run and prompts go? | `platform.fit` rows `hosting` and `dataResidency` |
| What could go wrong while building it? | `buildApproach.risks` (wrong answers, prompt injection, data exposure, change in model behaviour), each with a mitigation |
| How is it built in order? | `buildApproach.sequence` and work package approaches: an evaluation set early, agents behind approvals first, autonomy only where the evaluation earns it |
| Are we ready to go live? | `buildApproach.accelerators`: "PhoenixDX agentic maturity canvas (the agentic-harness-eval plugin)", status "to evaluate", for the go-live gates; named, never copied |

## Components the screens need

The prototype shows AI honestly (illustrative, never a real model call), so the blueprint lists
the pieces that make that safe: an `aiPreview` component (its `panel` state: the agent's
suggestion with its sources; `chip`: a marked AI feature; `phase`: a later one), a `dialog` for
approval before a change lands, a `toast` with undo after it, and a `notice` for "the agent is not
sure". Their `platformMapping` names the building block the target really uses.
