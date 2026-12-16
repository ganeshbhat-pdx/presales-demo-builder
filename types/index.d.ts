// Demo Builder mod: the $.state contract (plugin.json "types").
// Every value the hooks module keeps for the session lives here, so a hot
// reload (which resets the module's own variables) never loses where the
// onboarding form, the pane or the create guard stood.

/** A stage's status, as dcstate.py writes it into project.json. */
export type DemoStageStatus = 'todo' | 'doing' | 'done' | 'skipped' | 'blocked'

/** One stage of the pipeline as the band draws it (DESIGN-v2.md section A). */
export type DemoStage = {
  id: string
  label: string
  status: DemoStageStatus
  note?: string
}

/**
 * The engagement type as the band's chip shows it (project.json `engagement`,
 * DESIGN.md section 18): null until a type or a label is set.
 */
export type DemoEngagement = {
  /** outsystems-odc | outsystems-o11 | outsystems-agentic | ai-first | other, or null when only a label is set. */
  type: string | null
  /** The chip's words: "ODC", "OutSystems 11", "Agentic OutSystems", "AI-first", or the label for another platform. */
  short: string
  /** The plan has confirmed it with the person; until then the chip says "(to confirm)". */
  confirmed: boolean
}

/** What the band and the status line need from .demo-builder/project.json. */
export type DemoProject = {
  customer: string
  project: string
  appName: string
  /** The demo date as YYYY-MM-DD, or null when none is set or it does not read as a date. */
  demoDate: string | null
  /** The engagement type, or null when none is set yet. */
  engagement: DemoEngagement | null
  stages: DemoStage[]
  /** The first stage that is not done or skipped; null once every stage is. */
  current: string | null
  /** 1-based place of `current` among the stages that are not skipped. */
  position: number
  /** How many stages are not skipped. */
  total: number
  /** How many of those are done. */
  done: number
  /** project.json's modification time when it was read, to skip rereads. */
  mtimeMs: number
}

/** What the band shows: nothing, the "start a new demo" offer, or progress. */
export type DemoMode = 'none' | 'onboarding' | 'project'

export type DemoProjectType = 'new-build' | 'modernisation'
export type DemoReleaseModel = 'single' | 'phased'

/**
 * The project type as the onboarding pane offers it. `extension` ("Adds to
 * what they already have") is written to project.json as projectType
 * `new-build` plus `existingSystem` (DESIGN.md 16.3).
 */
export type DemoProjectChoice = 'unsure' | 'new-build' | 'modernisation' | 'extension'

/**
 * The engagement type as the onboarding pane offers it (DESIGN.md 18):
 * `unsure` ("Not sure, work it out from the documents") writes
 * engagement.type null; the others write that type.
 */
export type DemoEngagementChoice = 'unsure' | 'outsystems-odc' | 'outsystems-o11' | 'outsystems-agentic' | 'ai-first' | 'other'

/** The onboarding pane's answers while the person fills it in. */
export type DemoForm = {
  customer: string
  project: string
  appName: string
  website: string
  audience: string
  /** The main person being presented to (optional; private, written as brief.presentingTo.name). */
  personName: string
  /** Their position (optional; written as brief.presentingTo.role). */
  personRole: string
  /** The demo date as typed (DD Month YYYY or YYYY-MM-DD); written to project.json as YYYY-MM-DD. */
  demoDate: string
  projectType: DemoProjectChoice
  /** What they already have, in a few words; asked only for `extension`, written as existingSystem. */
  existingSystem: string
  engagement: DemoEngagementChoice
  releaseModel: DemoReleaseModel
  forPdxBriefing: boolean
  instantExpert: boolean
  sizingWorkbook: boolean
  webResearch: boolean
  neuralVoice: boolean
  /** What they need built, in their words (one line); written as brief.need. */
  need: string
  /** Why now: the business driver picked from a short list; written as brief.driver ('' for not sure). */
  driver: string
  /** Company size band; written as brief.companySize ('' for not sure). */
  companySize: string
  /** Who will use the app; written as brief.users ('' for not sure). */
  users: string
  /** Anything else heard in the meeting; written as notes. */
  notes: string
  /** Autopilot: run start to finish, taking the recommended answer at every checkpoint (written as mode). */
  autopilot: boolean
  /** With autopilot on: stop at the three team review moments (the default, written as mode "checkpoints"); off runs to the end. */
  teamCheckpoints?: boolean
  /** A folder of the customer's files, or one file such as a zip, to copy into 00_Inputs at setup (optional; written as inputsFrom). */
  inputsFrom: string
  /** What that folder or file holds, as the pane saw it ("2 zip files, 3 documents"); '' until looked at, 'not found' when the path is wrong. */
  inputsSeen?: string
  /**
   * Answers the section checks found by research for fields left blank, as
   * field -> where it came from (written as brief.researched). The person can
   * change any of them before Build.
   */
  researched: Record<string, string>
  /** A plain sentence shown under the form when Create cannot go ahead. */
  error: string | null
}

/** The four sections of the New demo pane, shown one at a time (v1.5). */
export type DemoSectionId = 'about' | 'need' | 'room' | 'files'

/**
 * Where one section stands: being filled in, sent to Claude to check (and to
 * research what was left blank), checked and waiting for approval, approved.
 */
export type DemoCheckPhase = 'editing' | 'checking' | 'checked' | 'approved'

/** One answer the check found for a field left blank, with where it came from. */
export type DemoFound = { field: string; value: string; why: string }

/** One section's check, as .demo-builder/onboarding/review.json reports it. */
export type DemoSectionCheck = {
  phase: DemoCheckPhase
  /** The id of the newest Check press; a review written for an older one is ignored. */
  request: string | null
  /** ok: nothing to fix; attention: something to look at before approving. */
  status: 'ok' | 'attention' | null
  /** What Claude found, in at most four plain lines. */
  say: string[]
  /** Answers found for blank fields; filled in on Approve. */
  found: DemoFound[]
}

/** The step-by-step form: which section is showing (4 is the final review) and each section's check. */
export type DemoWizard = {
  step: number
  sections: Record<DemoSectionId, DemoSectionCheck>
  /** review.json's modification time and size when last read, to skip rereads. */
  reviewStamp: string
}

/**
 * What the person has typed into the pane's text fields, kept apart from
 * `form` so typing never redraws the pane under their fingers; merged into
 * `form` on Enter, a toggle, a pick or Create.
 */
export type DemoDraft = {
  customer?: string
  project?: string
  appName?: string
  website?: string
  audience?: string
  demoDate?: string
  existingSystem?: string
  inputsFrom?: string
  need?: string
  notes?: string
  personName?: string
  personRole?: string
}

/** Why the folder looked the way it did at session start. */
export type DemoFolderKind = 'project' | 'empty' | 'inputs' | 'other'

/** Where one research lens stands (01_Research/board.json `lenses[].status`). */
export type DemoLensStatus = 'waiting' | 'running' | 'done'

/** One research lens as the Research board draws it: sources found against its minimum. */
export type DemoLens = {
  id: string
  label: string
  sources: number
  minimum: number
  /** Findings that are not sources (facts, terms, processes and the rest). */
  facts: number
  status: DemoLensStatus
}

/** One finding card: a line of 01_Research/board.jsonl, cleaned for drawing. */
export type DemoFinding = {
  ts: string
  lens: string
  kind: string
  title: string
  detail: string
  confidence: string
  /** Arrived since the board was last read, so it is drawn a little brighter. */
  isNew: boolean
}

/** An emerging theme: what several lenses agree on. */
export type DemoTheme = {
  title: string
  detail: string
  lenses: string[]
  /** How many sources back it. */
  sources: number
}

export type DemoResearchCounts = {
  sources: number
  facts: number
  terms: number
  processes: number
  kpis: number
  personas: number
  questions: number
  themes: number
}

/** The Research board's view of 01_Research/board.json (or the tail of board.jsonl), bounded for $.state. */
export type DemoResearch = {
  /** When the board was collated (ISO), or the newest finding's time. */
  updatedAt: string
  lenses: DemoLens[]
  counts: DemoResearchCounts
  themes: DemoTheme[]
  /** Newest first, at most 12. */
  latest: DemoFinding[]
  /** Colours found, as #RRGGBB. */
  palette: string[]
  /** One-line things to learn for the band, each at most 90 characters. */
  insights: string[]
  /** board.json and board.jsonl modification times and sizes when read, to skip rereads. */
  stamp: string
  /** `board` when board.json was current; `lines` when board.jsonl was newer and collated here. */
  from: 'board' | 'lines'
}

/** Where a refine round stands (refine_log.py `phase`). */
export type DemoRefinePhase = 'collecting' | 'applying' | 'applied'

/**
 * The open refine loop (DESIGN.md 17.2), read from .demo-builder/refine.jsonl
 * by the same rule `refine_log.py status --json` uses, field for field; notes
 * and changes are capped for $.state.
 */
export type DemoRefineLoop = {
  /** The checkpoint: research, expert, plan, blueprint, prototype, script, briefing, brd (or another stage id). */
  stage: string
  /** Its label as refine_log.py names it ("Solution Blueprint"). */
  label: string
  artefact: string | null
  loop: string | null
  round: number
  phase: DemoRefinePhase
  roundsLogged: number
  undone: number[]
  pins: { open: number; done: number }
  /** What changed this round (phase `applied` only), each a short plain line. */
  changes: string[]
  notes: string[]
  canUndo: boolean
  startedAt: string | null
  updatedAt: string | null
}

/** The checkpoint the newest loop in refine.jsonl approved, while no loop is open after it. */
export type DemoRefineApproval = {
  stage: string
  label: string
  /** When it was approved (ISO). */
  at: string
  rounds: number
}

/** The refine log as the band reads it. */
export type DemoRefine = {
  /** refine.jsonl's modification time and size when read, to skip rereads. */
  stamp: string
  /** The open loop, or null when none is open. */
  open: DemoRefineLoop | null
  /** Set while the newest loop ended approved and none is open: the band then says it is carrying on. */
  approved: DemoRefineApproval | null
}

declare module 'claude-code' {
  interface PluginState {
    'demo-builder': {
      mode: DemoMode
      folder: DemoFolderKind
      project: DemoProject | null
      form: DemoForm
      draft: DemoDraft
      /** The step-by-step form: the section showing and each section's check and approval. */
      wizard: DemoWizard
      /** The one Create press that won: guards double writes and double submits. */
      claim: string | null
      /** True while the onboarding pane is placed on screen. */
      paneOpen: boolean
      /** The pane was offered unasked once this session; never offer it again. */
      paneOffered: boolean
      /** The person closed the onboarding band with "Not now". */
      bandHidden: boolean
      /** .demo-builder/studio/index.html exists, so the band offers Open studio. */
      studio: boolean
      /** The Research board's data, from 01_Research/board.json or board.jsonl; null before any research. */
      research: DemoResearch | null
      /** True while the Research board pane is placed on screen. */
      researchOpen: boolean
      /** The Research board was offered unasked once this session; never again. */
      researchOffered: boolean
      /** Which insight the band shows; moved on by the insight clock, never faster than every 9 seconds. */
      insightAt: number
      /** The refine log (.demo-builder/refine.jsonl), read by refine_log.py's rule; null before any loop. */
      refine: DemoRefine | null
      /**
       * The stage the person pressed Pause on, while that pause stands: the band
       * then says "pausing after this step" instead of offering Pause again.
       * Cleared by the next prompt that is not the pause itself (Continue, say).
       */
      pause: string | null
    }
  }
}
