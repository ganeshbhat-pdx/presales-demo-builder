/**
 * Demo Builder mod: the onboarding pane, the progress band above the prompt,
 * the status line and the /demo-builder command (docs/DESIGN.md section 12, with the
 * round 2 additions in docs/DESIGN-v2.md: twelve stages with Expert, the
 * Open studio button, the demo date and the visual progress strip), and the
 * round 5 Research board (section 16.1): a live pane that collates
 * 01_Research/board.json as the research runs, its Open research board
 * button, `/demo-builder research`, and the rotating insight line in the band.
 * Round 6 (section 17): the Refine band while a refine loop is open (read
 * from .demo-builder/refine.jsonl by refine_log.py's own rule), the band's
 * Pause and "Carrying on to <next stage>" for the self-driving pipeline; the
 * onboarding pane's third project type ("Adds to what they already have")
 * and the engagement type (section 18), shown as a chip on the band.
 *
 * Everything the drawings read lives in $.state (types/index.d.ts), so a hot
 * reload, which runs `register` and `session.start` again with fresh module
 * variables, never writes project.json or submits a prompt a second time.
 * The mod writes project.json once, at Create; after that only dcstate.py
 * (through `python _tools/scaffold/dc.py ...`) writes it and the mod reads it.
 * The mod never writes anything under 01_Research or .demo-builder/refine:
 * the research skill appends board.jsonl and templates/research/board.py
 * collates board.json; templates/refine/refine_log.py writes refine.jsonl.
 */
import { atom, read, update } from 'claude-code'
import type { Elements, EngineInterface, Register, RenderElement, Timer } from 'claude-code'

import type {
  DemoEngagement,
  DemoEngagementChoice,
  DemoFinding,
  DemoFolderKind,
  DemoForm,
  DemoFound,
  DemoLens,
  DemoLensStatus,
  DemoMode,
  DemoProject,
  DemoProjectChoice,
  DemoProjectType,
  DemoRefine,
  DemoRefineApproval,
  DemoRefineLoop,
  DemoRefinePhase,
  DemoReleaseModel,
  DemoResearch,
  DemoResearchCounts,
  DemoSectionCheck,
  DemoSectionId,
  DemoStage,
  DemoStageStatus,
  DemoTheme,
  DemoWizard,
} from '../types'

// ------------------------------------------------------------------ contract

export const PLUGIN = 'demo-builder'
export const PANE_ID = 'demo-builder-onboarding'
export const STATE_DIR = '.demo-builder'
export const STATE_FILE = 'project.json'

type ArtefactKey = 'prototype' | 'demoScript' | 'runSheet' | 'forPdxBriefing' | 'instantExpert' | 'brd' | 'sizingWorkbook' | 'clientPitch'

/** Pipeline order and labels, exactly as dcstate.STAGES (DESIGN-v2.md section A). */
export const STAGES: ReadonlyArray<{ id: string; label: string; optional: ArtefactKey | null }> = [
  { id: 'setup', label: 'Set up', optional: null },
  { id: 'intake', label: 'Read inputs', optional: null },
  { id: 'research', label: 'Research', optional: null },
  { id: 'expert', label: 'Expert', optional: 'instantExpert' },
  { id: 'plan', label: 'Plan', optional: null },
  { id: 'prototype', label: 'Prototype', optional: null },
  { id: 'verify', label: 'Test', optional: null },
  { id: 'script', label: 'Demo script', optional: 'demoScript' },
  { id: 'briefing', label: 'For PDX', optional: 'forPdxBriefing' },
  { id: 'brd', label: 'BRD', optional: 'brd' },
  { id: 'sizing', label: 'Sizing', optional: 'sizingWorkbook' },
  { id: 'handover', label: 'Handover', optional: null },
]

/** As dcstate.DEFAULT_ARTEFACTS, in its order. */
export const DEFAULT_ARTEFACTS: Record<ArtefactKey, boolean> = {
  prototype: true,
  demoScript: true,
  runSheet: true,
  forPdxBriefing: true,
  instantExpert: true,
  brd: true,
  sizingWorkbook: false,
  clientPitch: false,
}

const STATUSES: readonly DemoStageStatus[] = ['todo', 'doing', 'done', 'skipped', 'blocked']

export const EMPTY_FORM: DemoForm = {
  customer: '',
  project: '',
  appName: '',
  website: '',
  audience: '',
  personName: '',
  personRole: '',
  demoDate: '',
  projectType: 'unsure',
  existingSystem: '',
  engagement: 'unsure',
  releaseModel: 'single',
  forPdxBriefing: true,
  instantExpert: true,
  sizingWorkbook: true,
  webResearch: true,
  neuralVoice: false,
  need: '',
  driver: '',
  companySize: '',
  users: '',
  notes: '',
  autopilot: true,
  teamCheckpoints: true,
  inputsFrom: '',
  researched: {},
  error: null,
}

type TextField = 'customer' | 'project' | 'appName' | 'website' | 'audience' | 'personName' | 'personRole' | 'demoDate' | 'existingSystem' | 'inputsFrom' | 'need' | 'notes'
type Toggle = 'forPdxBriefing' | 'instantExpert' | 'sizingWorkbook' | 'webResearch' | 'neuralVoice' | 'autopilot' | 'teamCheckpoints'
type PickField = 'projectType' | 'engagement' | 'releaseModel' | 'driver' | 'companySize' | 'users'

/**
 * The project types the pane offers, each with its plain consequence. The
 * third is a new build beside a product they keep: written as projectType
 * new-build plus existingSystem, as `scaffold.py --init --existing` writes it.
 */
export const PROJECT_TYPES: ReadonlyArray<{ value: DemoProjectChoice; label: string; says: string }> = [
  {
    value: 'unsure',
    label: 'Not sure',
    says: 'I work out from what you know and the research whether it is new, a replacement or an add-on.',
  },
  {
    value: 'new-build',
    label: 'A new build',
    says: 'Something they do not have yet. The demo shows their day today, then the same day with the new app.',
  },
  {
    value: 'modernisation',
    label: 'Modernising an existing system',
    says: 'It replaces a system they use now. The demo shows what we keep, fix and add, with screenshots of it.',
  },
  {
    value: 'extension',
    label: 'Adds to what they already have',
    says: 'A new app beside a product they keep. Built like a new build; their product shows as a connected system.',
  },
]

/**
 * The engagement types the pane offers (DESIGN.md 18), each with its plain
 * consequence. `written` is project.json's engagement.label for the type
 * (dcstate.ENGAGEMENT_TYPES, "Another platform" for a platform named later)
 * and `short` the band's chip; `unsure` writes engagement.type null.
 */
export const ENGAGEMENTS: ReadonlyArray<{ value: DemoEngagementChoice; label: string; written: string | null; short: string; says: string }> = [
  {
    value: 'unsure',
    label: 'Not sure',
    written: null,
    short: '',
    says: 'I work it out from their files and the research, show you why, and you confirm it in the plan.',
  },
  {
    value: 'outsystems-odc',
    label: 'OutSystems Developer Cloud',
    written: 'OutSystems Developer Cloud (ODC)',
    short: 'ODC',
    says: 'The build is planned on OutSystems Developer Cloud, screen by screen. You confirm it in the plan.',
  },
  {
    value: 'outsystems-o11',
    label: 'OutSystems 11',
    written: 'OutSystems 11',
    short: 'OutSystems 11',
    says: 'The build is planned on OutSystems 11, for a customer who runs it today. You confirm it in the plan.',
  },
  {
    value: 'outsystems-agentic',
    label: 'Agentic OutSystems (AI agents on ODC)',
    written: 'Agentic OutSystems (AI agents on ODC)',
    short: 'Agentic OutSystems',
    says: 'AI agents on OutSystems Developer Cloud: what each one does, its tools and where a person checks it.',
  },
  {
    value: 'ai-first',
    label: 'AI-first agentic solution',
    written: 'AI-first agentic solution',
    short: 'AI-first',
    says: 'An AI-first solution: the agents, the model, their tools and data, guardrails and how it is tested.',
  },
  {
    value: 'other',
    label: 'Another platform',
    written: 'Another platform',
    short: 'Another platform',
    says: 'The plan stays platform neutral. Tell me the platform any time and I will use its words.',
  },
]

/** The one-click form's dropdowns (v1): short, plain, and '' always means "not sure, work it out". */
export const DRIVERS: ReadonlyArray<{ value: string; label: string }> = [
  { value: '', label: 'Not sure' },
  { value: 'cost', label: 'Cut costs' },
  { value: 'legacy', label: 'Replace an old system' },
  { value: 'growth', label: 'Grow or scale' },
  { value: 'experience', label: 'Better customer experience' },
  { value: 'efficiency', label: 'Save staff time' },
  { value: 'ai', label: 'Put AI to work' },
  { value: 'compliance', label: 'Compliance or risk' },
]

export const COMPANY_SIZES: ReadonlyArray<{ value: string; label: string }> = [
  { value: '', label: 'Not sure' },
  { value: '1-50', label: 'Under 50 staff' },
  { value: '51-250', label: '50 to 250' },
  { value: '251-1000', label: '250 to 1,000' },
  { value: '1001-5000', label: '1,000 to 5,000' },
  { value: '5000+', label: 'Over 5,000' },
]

export const USER_GROUPS: ReadonlyArray<{ value: string; label: string }> = [
  { value: '', label: 'Not sure' },
  { value: 'staff', label: 'Their staff' },
  { value: 'customers', label: 'Their customers' },
  { value: 'both', label: 'Staff and customers' },
  { value: 'partners', label: 'Partners or suppliers' },
]

const isOption = (list: ReadonlyArray<{ value: string }>, value: string): boolean => list.some(option => option.value === value)

const isProjectChoice = (value: string): value is DemoProjectChoice => PROJECT_TYPES.some(type => type.value === value)
const isEngagementChoice = (value: string): value is DemoEngagementChoice => ENGAGEMENTS.some(type => type.value === value)

// The prompts the mod submits as the person's own words. Before each, a note
// only the model reads says what to do (submit below); if the session refuses
// the note, a short pointer rides in the visible text instead.
export const CONTINUE_PROMPT = 'Continue building my demo'
export const STATUS_PROMPT = 'Where is my demo up to?'
export const STUDIO_PROMPT = 'Open my demo studio'
const CREATE_LEAD = 'Set up my new demo for '
const CHECK_LEAD = 'Check section '

export const STUDIO_PAGE = '.demo-builder/studio/index.html'

// The Refine band's prompts (DESIGN.md 17.2) and the band's Pause (17.3): what
// each button submits as the person's words. The refine skill's description
// and its table of what the person may say both name these exact words.
export const NOTES_PROMPT = 'Here are my notes'
export const PERFECT_PROMPT = 'Perfect, carry on'
export const UNDO_PROMPT = 'Undo the last round'
export const PAUSE_PROMPT = 'Pause after this step'

/** The buttons' own labels. */
export const NOTES_LABEL = 'Send my notes'
export const PERFECT_LABEL = 'Perfect, carry on'
export const UNDO_LABEL = 'Undo last round'
export const PAUSE_LABEL = 'Pause'

export function createPrompt(customer: string, project: string): string {
  return `${CREATE_LEAD}${customer} (${project}) and start building it.`
}

/** `note` is what only the model reads; `fallback` rides in brackets after the visible prompt when the note is refused. */
export type PromptNote = { note: string; fallback: string }

/** The open loop a refine prompt is about: its checkpoint, label and round. */
export type RefineAbout = Pick<DemoRefineLoop, 'stage' | 'label' | 'round'>

/** How a refine note names the loop and the skill: demo-builder:refine with args "prototype". */
function refineCall(loop: RefineAbout | null): { which: string; skill: string; fallback: string } {
  if (loop === null) {
    return {
      which: 'the refine loop that is open',
      skill: 'Use the Skill tool with demo-builder:refine; `python _tools/refine/refine_log.py status --json` names the loop that is open.',
      fallback: '/demo-builder:refine',
    }
  }

  return {
    which: `the refine loop on ${loop.label} (checkpoint ${loop.stage}, round ${loop.round})`,
    skill: `Use the Skill tool with demo-builder:refine and args "${loop.stage}"; the loop for that checkpoint is already open, so do not open another.`,
    fallback: `/demo-builder:refine ${loop.stage}`,
  }
}

/**
 * The hidden note for one of the mod's prompts; null for any other text.
 * `loop` is the open refine loop, named by the Refine band's three prompts.
 */
export function noteFor(text: string, loop: RefineAbout | null = null): PromptNote | null {
  if (text === NOTES_PROMPT || text === PERFECT_PROMPT || text === UNDO_PROMPT) {
    const call = refineCall(loop)
    const note =
      text === NOTES_PROMPT
        ? `The person pressed Send my notes on the Demo Builder Refine band, for ${call.which}. ${call.skill} ` +
          'Carry the loop on from its step 3: read the review pins on the page in the browser pane and anything typed in the chat, ' +
          'make every change, then show before and after. If there are no pins and nothing was typed, ask in one plain line what to change.'
        : text === PERFECT_PROMPT
          ? `The person pressed Perfect, carry on on the Demo Builder Refine band: the verdict "Perfect, carry on" for ${call.which}. ${call.skill} ` +
            'Approve it (its step 6, Perfect), hand back so the stage marks its checkpoint passed, then carry straight on to the next stage ' +
            'without waiting for Continue (DESIGN.md 17.3).'
          : `The person pressed Undo last round on the Demo Builder Refine band: the verdict "Undo the last round" for ${call.which}. ${call.skill} ` +
            'Put the last round back (its step 6, Undo), rebuild, reload the page on the same screen, then ask the verdict again.'

    return { note, fallback: call.fallback }
  }

  if (text === PAUSE_PROMPT) {
    return {
      fallback: 'finish the step in hand, then stop',
      note:
        "The person pressed Pause on the Demo Builder band. This pauses demo-builder:build-demo's self-driving run (DESIGN.md 17.3): " +
        'finish only the step in hand and check it as usual, then stop. Start no new stage, open no new checkpoint or refine loop, and do ' +
        'not carry on by yourself. If the work has already stopped, start nothing new. Then say in one plain line where the demo is up to ' +
        'and that Continue picks it up from there.',
    }
  }

  const asked = sectionOfPrompt(text)

  if (asked !== null) {
    const section = SECTIONS.find(spec => spec.id === asked)

    return {
      fallback: `/demo-builder:new-demo check ${asked}`,
      note:
        `The person pressed Check this section on the Demo Builder New demo panel, for section ${section?.step ?? ''} (${section?.title ?? asked}). ` +
        `The panel saved every answer so far to ${ONBOARD_DIR}/answers.json. Use the Skill tool with demo-builder:new-demo and args "check ${asked}", ` +
        'and follow its part "Checking a section from the panel": check only this section, research what was left blank, say it in plain text, ' +
        'and record the result so the panel can show it. Do not create the project and do not ask the other sections. The person approves in the panel.',
    }
  }

  if (text.startsWith(CREATE_LEAD)) {
    return {
      fallback: '/demo-builder:build-demo',
      note:
        'The Demo Builder onboarding panel has just written .demo-builder/project.json with the answers given in the panel. ' +
        'Do not run /demo-builder:new-demo and do not ask those questions again. Run /demo-builder:build-demo now; it starts at the setup stage.',
    }
  }

  if (text === CONTINUE_PROMPT) {
    return {
      fallback: '/demo-builder:build-demo',
      note: 'The person pressed Continue on the Demo Builder band. Run /demo-builder:build-demo: it reads the next stage from .demo-builder/project.json and carries on from there.',
    }
  }

  if (text === STATUS_PROMPT) {
    return {
      fallback: '/demo-builder:status',
      note: 'The person pressed Status on the Demo Builder band. Run /demo-builder:status and answer in plain words for a salesperson.',
    }
  }

  if (text === STUDIO_PROMPT) {
    return {
      fallback: 'rebuild it with python _tools/studio/build_studio.py and open it',
      note:
        'The person pressed Open studio on the Demo Builder band. First rebuild the Demo Studio page with ' +
        '`python _tools/studio/build_studio.py` from the project folder. Then open .demo-builder/studio/index.html in the browser pane: ' +
        'call preview_start with the launch configuration named "studio" (it serves this folder; the page is at /.demo-builder/studio/index.html). ' +
        'If .claude/launch.json has no "studio" configuration, start the "prototype" one, which serves the same folder, and go to that page. ' +
        'If the browser pane is not available, open the file in the default browser instead. ' +
        'Do not change any stage. Then tell the person in one plain line that the studio is open.',
    }
  }

  return null
}

// ------------------------------------------------------------------- state

const modeAtom = atom({ plugin: 'demo-builder', key: 'mode' } as const, 'none')
const folderAtom = atom({ plugin: 'demo-builder', key: 'folder' } as const, 'other')
const projectAtom = atom({ plugin: 'demo-builder', key: 'project' } as const, null)
const formAtom = atom({ plugin: 'demo-builder', key: 'form' } as const, EMPTY_FORM)
const draftAtom = atom({ plugin: 'demo-builder', key: 'draft' } as const, {})
const claimAtom = atom({ plugin: 'demo-builder', key: 'claim' } as const, null)
const paneOpenAtom = atom({ plugin: 'demo-builder', key: 'paneOpen' } as const, false)
const paneOfferedAtom = atom({ plugin: 'demo-builder', key: 'paneOffered' } as const, false)
const bandHiddenAtom = atom({ plugin: 'demo-builder', key: 'bandHidden' } as const, false)
const studioAtom = atom({ plugin: 'demo-builder', key: 'studio' } as const, false)
const researchAtom = atom({ plugin: 'demo-builder', key: 'research' } as const, null)
const researchOpenAtom = atom({ plugin: 'demo-builder', key: 'researchOpen' } as const, false)
const researchOfferedAtom = atom({ plugin: 'demo-builder', key: 'researchOffered' } as const, false)
const insightAtAtom = atom({ plugin: 'demo-builder', key: 'insightAt' } as const, 0)
const refineAtom = atom({ plugin: 'demo-builder', key: 'refine' } as const, null)
const pauseAtom = atom({ plugin: 'demo-builder', key: 'pause' } as const, null)

type Dollar = EngineInterface

// ----------------------------------------------------------------- helpers

const DASHES = /[\u2012\u2013\u2014\u2015\u2212]/g
const CONTROL = /[\u0000-\u001f\u007f]/g

/** One line of plain text: no em or en dashes, no control characters, trimmed. */
export function cleanText(value: unknown, max = 120): string {
  if (typeof value !== 'string') {
    return ''
  }

  return value.replace(DASHES, '-').replace(CONTROL, ' ').replace(/\s+/g, ' ').trim().slice(0, max)
}

const isRecord = (value: unknown): value is Record<string, unknown> =>
  value !== null && typeof value === 'object' && !Array.isArray(value)

/** Joins onto `dir` with the separator `dir` already uses. */
export function joinPath(dir: string, ...parts: string[]): string {
  const sep = dir.includes('\\') && !dir.includes('/') ? '\\' : '/'

  return [dir.replace(/[\\/]+$/, ''), ...parts].join(sep)
}

export const projectPathOf = (cwd: string): string => joinPath(cwd, STATE_DIR, STATE_FILE)
export const studioPathOf = (cwd: string): string => joinPath(cwd, STATE_DIR, 'studio', 'index.html')

/** `https://host` from what the person typed; '' when empty; null when it is not a web address. */
export function normaliseWebsite(raw: string): string | null {
  const text = cleanText(raw, 300)

  if (text === '') {
    return ''
  }

  if (/\s/.test(text)) {
    return null
  }

  try {
    const url = new URL(/^https?:\/\//i.test(text) ? text : `https://${text}`)

    if (!url.hostname.includes('.') || url.hostname.startsWith('.') || url.hostname.endsWith('.')) {
      return null
    }

    return url.pathname === '/' && url.search === '' && url.hash === '' ? `${url.protocol}//${url.host}` : url.href
  } catch {
    return null
  }
}

const pad = (n: number): string => String(Math.trunc(n)).padStart(2, '0')

// ------------------------------------------------------------------- dates

const MONTH_NAMES = [
  'January', 'February', 'March', 'April', 'May', 'June',
  'July', 'August', 'September', 'October', 'November', 'December',
] as const
const WEEKDAY_NAMES = ['Sunday', 'Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday'] as const
const DAY_MS = 86_400_000

function monthOf(word: string): number {
  const w = word.toLowerCase()

  if (w === 'sept') {
    return 9
  }

  const at = MONTH_NAMES.findIndex(name => name.toLowerCase() === w || name.slice(0, 3).toLowerCase() === w)

  return at < 0 ? 0 : at + 1
}

/** YYYY-MM-DD for a real calendar day between 2000 and 2100, else null. */
export function isoDay(year: number, month: number, day: number): string | null {
  if (!Number.isInteger(year) || !Number.isInteger(month) || !Number.isInteger(day)) {
    return null
  }

  if (year < 2000 || year > 2100 || month < 1 || month > 12 || day < 1) {
    return null
  }

  if (day > new Date(Date.UTC(year, month, 0)).getUTCDate()) {
    return null
  }

  return `${year}-${pad(month)}-${pad(day)}`
}

/**
 * The demo date as YYYY-MM-DD from what the person typed: "20 October 2026",
 * "20 Oct 2026", "Tuesday 20 October 2026", "2026-10-20" or "20/10/2026"
 * (day first, as Australians write it). '' when empty; null when it does not
 * read as a real date.
 */
export function parseDemoDate(raw: string): string | null {
  const text = cleanText(raw, 60).replace(/,/g, ' ').replace(/\s+/g, ' ').trim()

  if (text === '') {
    return ''
  }

  // A weekday in front ("Tue 20 Oct 2026") reads as the date after it.
  const bare = text.replace(/^(?:mon|tue|wed|thu|fri|sat|sun)[a-z]*\.?\s+/i, '')
  const iso = /^(\d{4})-(\d{1,2})-(\d{1,2})$/.exec(bare)

  if (iso !== null) {
    return isoDay(Number(iso[1]), Number(iso[2]), Number(iso[3]))
  }

  const dayFirst = /^(\d{1,2})(?:st|nd|rd|th)?[\s/.-]+([a-z]+)\.?[\s/.-]+(\d{4})$/i.exec(bare)

  if (dayFirst !== null) {
    return isoDay(Number(dayFirst[3]), monthOf(dayFirst[2] ?? ''), Number(dayFirst[1]))
  }

  const monthFirst = /^([a-z]+)\.?\s+(\d{1,2})(?:st|nd|rd|th)?\s+(\d{4})$/i.exec(bare)

  if (monthFirst !== null) {
    return isoDay(Number(monthFirst[3]), monthOf(monthFirst[1] ?? ''), Number(monthFirst[2]))
  }

  const numeric = /^(\d{1,2})[/.](\d{1,2})[/.](\d{4})$/.exec(bare)

  if (numeric !== null) {
    return isoDay(Number(numeric[3]), Number(numeric[2]), Number(numeric[1]))
  }

  return null
}

function partsOf(iso: string): { year: number; month: number; day: number } {
  const [year = 2000, month = 1, day = 1] = iso.split('-').map(Number)

  return { year, month, day }
}

/** "20 October 2026", or "Tuesday 20 October 2026" with the weekday; the year left off when `sameYearAs` shares it. */
export function longDate(iso: string, withWeekday = false, sameYearAs = ''): string {
  const { year, month, day } = partsOf(iso)
  const weekday = WEEKDAY_NAMES[new Date(Date.UTC(year, month - 1, day)).getUTCDay()] ?? ''
  const showYear = sameYearAs.slice(0, 4) !== String(year)
  const text = `${day} ${MONTH_NAMES[month - 1] ?? ''}${showYear ? ` ${year}` : ''}`

  return withWeekday ? `${weekday} ${text}` : text
}

/** Whole days from `today` to `iso`, both YYYY-MM-DD: 0 today, negative once passed. */
export function daysUntil(iso: string, today: string): number {
  return Math.round((Date.parse(`${iso}T00:00:00Z`) - Date.parse(`${today}T00:00:00Z`)) / DAY_MS)
}

/** ISO 8601 with the local offset, as dcstate.now_iso writes it: 2026-10-08T17:00:00+10:00. */
export function isoLocal(ms: number, offsetMinutes: number): string {
  const local = new Date(ms + offsetMinutes * 60_000).toISOString().slice(0, 19)
  const sign = offsetMinutes < 0 ? '-' : '+'
  const abs = Math.abs(offsetMinutes)

  return `${local}${sign}${pad(abs / 60)}:${pad(abs % 60)}`
}

/** Today's local date, YYYY-MM-DD. */
export const todayOf = (ms: number, offsetMinutes: number): string => isoLocal(ms, offsetMinutes).slice(0, 10)

export type Countdown = { text: string; isNear: boolean }

/** The band's countdown to the demo, long ("Demo 20 October, in 12 days") or short ("Demo in 12 days"). */
export function countdown(demoDate: string | null, today: string, isLong: boolean): Countdown | null {
  if (demoDate === null) {
    return null
  }

  const days = daysUntil(demoDate, today)
  const when = longDate(demoDate, false, today)

  if (days < 0) {
    return { text: isLong ? `Demo was ${when}` : 'Demo date passed', isNear: false }
  }

  if (days === 0) {
    return { text: 'Demo today', isNear: true }
  }

  if (days === 1) {
    return { text: isLong ? `Demo tomorrow, ${when}` : 'Demo tomorrow', isNear: true }
  }

  return { text: isLong ? `Demo ${when}, in ${days} days` : `Demo in ${days} days`, isNear: days <= 3 }
}

/** The line under the pane's date field: the day it reads as, or why it does not. */
export function describeDemoDate(typed: string, today: string): { text: string; isProblem: boolean } | null {
  const date = parseDemoDate(typed)

  if (date === '') {
    return null
  }

  if (date === null) {
    return { text: 'I could not read that date. Try 20 October 2026 or 2026-10-20.', isProblem: true }
  }

  const days = daysUntil(date, today)

  if (days < 0) {
    return { text: `${longDate(date, true)} has passed. Check the year, or leave it empty.`, isProblem: true }
  }

  const when = days === 0 ? 'today' : days === 1 ? 'tomorrow' : `in ${days} days`

  return { text: `${longDate(date, true)}, ${when}`, isProblem: false }
}

/** The plain sentence that stops Create, or null when the answers are enough. */
export function problemWith(form: DemoForm, today = ''): string | null {
  // The company is the one required answer (marked * on the pane); everything else is optional.
  if (cleanText(form.customer) === '') {
    return 'Add the company name. Everything else is optional.'
  }

  if (normaliseWebsite(form.website) === null) {
    return 'That website does not look right. Try something like northwind.com.au, or leave it empty.'
  }

  const date = parseDemoDate(form.demoDate)

  if (date === null) {
    return 'I could not read the demo date. Try 20 October 2026 or 2026-10-20, or leave it empty.'
  }

  if (date !== '' && today !== '' && daysUntil(date, today) < 0) {
    return 'The demo date has already passed. Check the year, or leave it empty.'
  }

  return null
}

/** What the pane says under the project type: the chosen option's consequence. */
export const projectTypeSays = (choice: DemoProjectChoice): string => PROJECT_TYPES.find(type => type.value === choice)?.says ?? ''

/** What the pane says under the engagement type: the chosen option's consequence. */
export const engagementSays = (choice: DemoEngagementChoice): string => ENGAGEMENTS.find(type => type.value === choice)?.says ?? ''

/** project.json's engagement for an answer, field for field as DESIGN.md 18 shows it; never confirmed at onboarding. */
export function engagementOf(choice: DemoEngagementChoice): Record<string, unknown> {
  const spec = ENGAGEMENTS.find(type => type.value === choice)
  const type = spec === undefined || spec.value === 'unsure' ? null : spec.value

  return {
    type,
    label: type === null ? null : (spec?.written ?? null),
    stack: [],
    confidence: null,
    evidence: [],
    confirmed: false,
    confirmedAt: null,
  }
}


// ------------------------------------------------- the step-by-step form (v1.5)
//
// The New demo pane shows one section at a time. Check this section saves the
// answers to .demo-builder/onboarding/answers.json and asks Claude (the
// new-demo skill, args "check <section>") to check it and research what was
// left blank. Claude says what it found in the chat and records it with
// onboard.py in .demo-builder/onboarding/review.json, which the pane reads:
// found answers fill the blank fields, and the person approves in the pane
// (or in the chat, which onboard.py records the same way). Approved, the next
// section shows; after the fourth comes one review and Build my demo.

export const ONBOARD_DIR = '.demo-builder/onboarding'
export const answersPathOf = (cwd: string): string => joinPath(cwd, ONBOARD_DIR, 'answers.json')
export const reviewPathOf = (cwd: string): string => joinPath(cwd, ONBOARD_DIR, 'review.json')

/** The four sections in order, with the form fields each one holds (onboard.py keeps the same lists). */
export const SECTIONS: ReadonlyArray<{ id: DemoSectionId; step: string; title: string; fields: readonly string[] }> = [
  { id: 'about', step: '01', title: 'About them', fields: ['customer', 'website', 'companySize'] },
  { id: 'need', step: '02', title: 'The need', fields: ['need', 'driver', 'engagement', 'projectType', 'existingSystem', 'users', 'inputsFrom'] },
  { id: 'room', step: '03', title: 'The room', fields: ['personName', 'personRole', 'audience', 'demoDate'] },
  { id: 'files', step: '04', title: 'Notes', fields: ['notes'] },
]

/** The step after the last section: everything on one page, then Build. */
export const REVIEW_STEP = SECTIONS.length

const EMPTY_CHECK: DemoSectionCheck = { phase: 'editing', request: null, status: null, say: [], found: [] }

export const EMPTY_WIZARD: DemoWizard = {
  step: 0,
  sections: { about: EMPTY_CHECK, need: EMPTY_CHECK, room: EMPTY_CHECK, files: EMPTY_CHECK },
  reviewStamp: '',
}

/** The step-by-step form's state; declared here, after its empty value, so module load finds it. */
const wizardAtom = atom({ plugin: 'demo-builder', key: 'wizard' } as const, EMPTY_WIZARD)

const isSectionId = (value: unknown): value is DemoSectionId => SECTIONS.some(spec => spec.id === value)

/** The words the Check button submits for a section, e.g. "Check section 1 of my new demo: About them". */
export function checkPrompt(id: DemoSectionId): string {
  const index = SECTIONS.findIndex(spec => spec.id === id)

  return `${CHECK_LEAD}${index + 1} of my new demo: ${SECTIONS[index]?.title ?? id}`
}

/** The section a check prompt asks about, or null for any other text. */
export function sectionOfPrompt(text: string): DemoSectionId | null {
  const match = /^Check section (\d) of my new demo\b/.exec(text)

  return match === null ? null : (SECTIONS[Number(match[1]) - 1]?.id ?? null)
}

/** The kinds of file a salesperson is sent, by extension, in the order they are listed. */
const INPUT_KINDS: ReadonlyArray<{ one: string; many: string; ext: RegExp }> = [
  { one: 'zip file', many: 'zip files', ext: /^(zip|7z|rar|tar|gz|tgz)$/ },
  { one: 'document', many: 'documents', ext: /^(pdf|doc|docx|ppt|pptx|key|odt|pages|rtf)$/ },
  { one: 'spreadsheet', many: 'spreadsheets', ext: /^(xls|xlsx|xlsm|csv|numbers|ods)$/ },
  { one: 'note', many: 'notes', ext: /^(txt|md|eml|msg|vtt|srt)$/ },
  { one: 'screenshot', many: 'screenshots', ext: /^(png|jpe?g|gif|webp|bmp|heic|svg)$/ },
  { one: 'recording', many: 'recordings', ext: /^(mp4|mov|m4a|mp3|wav|webm|avi)$/ },
]

/** What a folder listing (or one file) holds, in words: "2 zip files, 3 documents, 1 folder"; "empty" for nothing. */
export function describeInputs(entries: ReadonlyArray<{ name: string; kind: string }>): string {
  const counts = new Map<string, number>()
  const add = (word: string): void => void counts.set(word, (counts.get(word) ?? 0) + 1)

  for (const entry of entries) {
    const name = entry.name.toLowerCase()

    if (name.startsWith('.') || name.startsWith('~$') || IGNORED.has(name)) {
      continue
    }

    if (entry.kind === 'dir') {
      add('folder')
      continue
    }

    const ext = name.includes('.') ? name.slice(name.lastIndexOf('.') + 1) : ''
    add(INPUT_KINDS.find(kind => kind.ext.test(ext))?.one ?? 'other file')
  }

  const order = [...INPUT_KINDS.map(kind => kind.one), 'folder', 'other file']
  const plurals: Record<string, string> = { folder: 'folders', 'other file': 'other files', ...Object.fromEntries(INPUT_KINDS.map(kind => [kind.one, kind.many])) }
  const words = order.filter(word => counts.has(word)).map(word => {
    const n = counts.get(word) ?? 0

    return `${n} ${n === 1 ? word : plurals[word]}`
  })

  return words.length === 0 ? 'empty' : words.join(', ')
}

/** The fields research may fill when they were left blank, and the label each shows. */
export const FOUNDABLE: Record<string, string> = {
  customer: 'Company',
  website: 'Website',
  companySize: 'Size',
  need: 'What they need',
  driver: 'Why now',
  engagement: 'Platform',
  projectType: 'Starting point',
  existingSystem: 'Adds to',
  users: 'Used by',
  personRole: 'Their position',
  audience: 'Also in the room',
}

/** A found value made safe for its field, or null when it is not a value the field can hold. */
export function cleanFound(field: string, value: unknown): string | null {
  if (typeof value !== 'string' || !(field in FOUNDABLE)) {
    return null
  }

  const text = cleanText(value, field === 'need' || field === 'audience' ? 300 : 120)

  if (text === '') {
    return null
  }

  switch (field) {
    case 'website': {
      const site = normaliseWebsite(text)

      return site === null || site === '' ? null : site.replace(/^https:\/\//, '')
    }
    case 'companySize':
      return isOption(COMPANY_SIZES, text) ? text : null
    case 'driver':
      return isOption(DRIVERS, text) ? text : null
    case 'users':
      return isOption(USER_GROUPS, text) ? text : null
    case 'engagement':
      return isEngagementChoice(text) && text !== 'unsure' ? text : null
    case 'projectType':
      return isProjectChoice(text) && text !== 'unsure' ? text : null
    default:
      return text
  }
}

/** Whether a field was left for me to work out: empty text, "Not sure", or no chip pressed. */
export function isBlank(form: DemoForm, field: string): boolean {
  const value = (form as unknown as Record<string, unknown>)[field]

  if (field === 'projectType' || field === 'engagement') {
    return value === 'unsure'
  }

  return typeof value !== 'string' || cleanText(value) === ''
}

/** How a field's value reads on the pane: a pick's label, or the text itself. */
export function shownValue(field: string, value: string): string {
  const lists: Record<string, ReadonlyArray<{ value: string; label: string }>> = {
    companySize: COMPANY_SIZES,
    driver: DRIVERS,
    users: USER_GROUPS,
    engagement: ENGAGEMENTS,
    projectType: PROJECT_TYPES,
  }
  const list = lists[field]

  return list === undefined ? value : (list.find(option => option.value === value)?.label ?? value)
}

/** Fills the blank fields with what the check found; fields the person filled always win. */
export function applyFound(form: DemoForm, found: readonly DemoFound[]): { form: DemoForm; filled: string[] } {
  const next: Record<string, unknown> = { ...form, researched: { ...form.researched } }
  const filled: string[] = []

  for (const item of found) {
    const value = cleanFound(item.field, item.value)

    if (value === null || !isBlank(next as unknown as DemoForm, item.field)) {
      continue
    }

    next[item.field] = value
    ;(next.researched as Record<string, string>)[item.field] = cleanText(item.why, 160) || 'found by research'
    filled.push(item.field)
  }

  // "Adds to what they already have" needs its note: a found product it extends brings the type with it.
  if (filled.includes('existingSystem') && next.projectType === 'unsure') {
    next.projectType = 'extension'
  }

  return { form: next as unknown as DemoForm, filled }
}

/** The plain sentence that stops a section's check, or null when it can go to Claude. */
export function sectionProblem(form: DemoForm, id: DemoSectionId, today = ''): string | null {
  if (id === 'about' && cleanText(form.customer) === '') {
    return 'Add the company name. It is the one thing I need.'
  }

  if (id === 'about' && normaliseWebsite(form.website) === null) {
    return 'That website does not look right. Try something like northwind.com.au, or leave it empty.'
  }

  if (id === 'room') {
    const date = parseDemoDate(form.demoDate)

    if (date === null) {
      return 'I could not read the demo date. Try 20 October 2026 or 2026-10-20, or leave it empty.'
    }

    if (date !== '' && today !== '' && daysUntil(date, today) < 0) {
      return 'The demo date has already passed. Check the year, or leave it empty.'
    }
  }

  return null
}

/** What the pane saves for Claude at each Check and Approve: every answer, which section is asked, which are approved. */
export function answersFile(form: DemoForm, wizard: DemoWizard, asked: DemoSectionId | null, request: string | null, at: string): Record<string, unknown> {
  const answers: Record<string, string> = {}
  const blank: string[] = []

  for (const spec of SECTIONS) {
    for (const field of spec.fields) {
      const value = (form as unknown as Record<string, unknown>)[field]
      answers[field] = typeof value === 'string' ? cleanText(value, field === 'notes' ? 2000 : 300) : ''

      if (isBlank(form, field)) {
        blank.push(field)
      }
    }
  }

  return {
    schema: 1,
    at,
    asked,
    request,
    sections: SECTIONS.map(spec => ({ id: spec.id, title: spec.title, fields: spec.fields, phase: wizard.sections[spec.id].phase })),
    approved: SECTIONS.filter(spec => wizard.sections[spec.id].phase === 'approved').map(spec => spec.id),
    answers,
    blank,
    researched: form.researched,
    inputsSeen: form.inputsSeen ?? '',
    webResearch: form.webResearch,
  }
}

/**
 * review.json as the pane uses it: per section, the check written for the
 * newest Check press (an older one is ignored) and whether it was approved
 * in the chat. Unknown sections, fields and values are dropped.
 */
export function readReview(raw: unknown): Partial<Record<DemoSectionId, { request: string; status: 'ok' | 'attention'; say: string[]; found: DemoFound[]; approved: boolean }>> {
  const out: Partial<Record<DemoSectionId, { request: string; status: 'ok' | 'attention'; say: string[]; found: DemoFound[]; approved: boolean }>> = {}
  const sections = isRecord(raw) && isRecord(raw.sections) ? raw.sections : {}

  for (const [id, value] of Object.entries(sections)) {
    if (!isSectionId(id) || !isRecord(value)) {
      continue
    }

    const say = Array.isArray(value.say) ? value.say.map(line => cleanText(line, 200)).filter(line => line !== '').slice(0, 4) : []
    const found: DemoFound[] = []

    for (const item of Array.isArray(value.found) ? value.found : []) {
      if (!isRecord(item) || typeof item.field !== 'string') {
        continue
      }

      const clean = cleanFound(item.field, item.value)

      if (clean !== null) {
        found.push({ field: item.field, value: clean, why: cleanText(item.why, 160) })
      }
    }

    out[id] = {
      request: typeof value.request === 'string' ? value.request : '',
      status: value.status === 'attention' ? 'attention' : 'ok',
      say,
      found,
      approved: value.approved === true,
    }
  }

  return out
}

/**
 * The wizard after review.json was read: a check for the newest press moves
 * its section to checked (its found answers go to the caller to fill in); an
 * approval made in the chat approves it and, when it is the section showing,
 * moves the pane on.
 */
export function mergeReview(
  wizard: DemoWizard,
  review: ReturnType<typeof readReview>,
  stamp: string,
): { wizard: DemoWizard; found: DemoFound[]; advanced: boolean } {
  const sections = { ...wizard.sections }
  let found: DemoFound[] = []
  let step = wizard.step

  for (const spec of SECTIONS) {
    const got = review[spec.id]
    const now = sections[spec.id]

    if (got === undefined || now.request === null || got.request !== now.request) {
      continue
    }

    const checked: DemoSectionCheck =
      now.phase === 'checking' ? { ...now, phase: 'checked', status: got.status, say: got.say, found: got.found } : now

    if (now.phase === 'checking') {
      found = [...found, ...got.found]
    }

    if (got.approved && checked.phase !== 'approved') {
      sections[spec.id] = { ...checked, phase: 'approved' }

      if (step === SECTIONS.indexOf(spec)) {
        step = nextStep({ ...sections }, step)
      }
    } else {
      sections[spec.id] = checked
    }
  }

  return { wizard: { step, sections, reviewStamp: stamp }, found, advanced: step !== wizard.step }
}

/** Where Approve goes from `from`: the next section not yet approved, or the review. */
export function nextStep(sections: DemoWizard['sections'], from: number): number {
  const next = SECTIONS.findIndex((spec, index) => index > from && sections[spec.id].phase !== 'approved')

  return next === -1 ? REVIEW_STEP : next
}

/** The first field a section's cursor lands on, or the Build button on the review. */
export function firstKeyOf(step: number): string {
  const spec = SECTIONS[step]

  return spec === undefined ? 'create' : (spec.fields[0] ?? 'check')
}

// ---------------------------------------------------------- project.json

/** The initial .demo-builder/project.json, field for field as DESIGN.md section 3. */
export function buildProject(form: DemoForm, nowMs: number, offsetMinutes: number): Record<string, unknown> {
  const stamp = isoLocal(nowMs, offsetMinutes)
  // v1 one-click form: no field is compulsory, so names fall back to plain placeholders the research can correct.
  const customer = cleanText(form.customer) || 'Prospect'
  const project = cleanText(form.project) || `${customer} demo`
  const date = parseDemoDate(form.demoDate)
  const stages: Record<string, { status: DemoStageStatus }> = {}
  // "Adds to what they already have" is a new build with a note of what it sits beside (DESIGN.md 3 and 16.3).
  const projectType: DemoProjectType = form.projectType === 'modernisation' ? 'modernisation' : 'new-build'
  const existing = form.projectType === 'extension' ? (cleanText(form.existingSystem, 200) || 'their existing system (to confirm)') : ''

  for (const stage of STAGES) {
    stages[stage.id] = { status: 'todo' }
  }

  return {
    schema: 1,
    customer,
    project,
    appName: cleanText(form.appName),
    website: normaliseWebsite(form.website) ?? '',
    projectType,
    releaseModel: form.releaseModel,
    demoDate: date === null || date === '' ? null : date,
    audience: cleanText(form.audience, 300),
    notes: cleanText(form.notes, 2000),
    // Where scaffold.py --init --existing puts it: after notes, and only when there is one.
    ...(existing !== '' ? { existingSystem: existing } : {}),
    artefacts: {
      prototype: true,
      demoScript: true,
      runSheet: true,
      forPdxBriefing: form.forPdxBriefing,
      instantExpert: form.instantExpert,
      brd: true,
      sizingWorkbook: form.sizingWorkbook,
      clientPitch: true,
    },
    consents: { webResearch: form.webResearch, neuralVoice: form.neuralVoice },
    engagement: engagementOf(form.engagement),
    // The one-click brief (v1): what they need, why now, how big they are and who uses it; '' is "not sure".
    brief: {
      need: cleanText(form.need, 300),
      driver: isOption(DRIVERS, form.driver) ? form.driver : '',
      companySize: isOption(COMPANY_SIZES, form.companySize) ? form.companySize : '',
      users: isOption(USER_GROUPS, form.users) ? form.users : '',
      // The main person in the room (optional). Private: the client persona reviewer is built from their
      // public professional profile, and the name never appears in anything the client sees.
      ...(cleanText(form.personName, 120) !== '' || cleanText(form.personRole, 120) !== ''
        ? { presentingTo: { name: cleanText(form.personName, 120), role: cleanText(form.personRole, 120) } }
        : {}),
      // Answers the section checks found by research for fields left blank (field: where it came from).
      ...(Object.keys(form.researched ?? {}).length > 0 ? { researched: { ...form.researched } } : {}),
      // What the pane saw in their files, so intake knows what to expect.
      ...((form.inputsSeen ?? '') !== '' && form.inputsSeen !== 'not found' ? { inputsSeen: form.inputsSeen } : {}),
    },
    // Left for intake and the plan to work out and log as autopilot decisions.
    infer: { projectType: form.projectType === 'unsure', releaseModel: true },
    // Since 1.7.0 the default is checkpoints: it runs by itself and stops at the three team review moments
    // (first look, the look, the demo). autopilot only stops for the design pick; guided stops at every
    // checkpoint (build-demo/references/team-checkpoints.md and autopilot.md).
    mode: !form.autopilot ? 'guided' : form.teamCheckpoints === false ? 'autopilot' : 'checkpoints',
    // The scaffold copies this folder into 00_Inputs at setup, once, and never changes the original.
    ...(cleanPath(form.inputsFrom) !== '' ? { inputsFrom: cleanPath(form.inputsFrom) } : {}),
    createdAt: stamp,
    updatedAt: stamp,
    createdBy: 'onboarding-panel',
    stages,
    prototype: { file: null, version: 0, frozenAt: null },
    toolchain: {},
    // The scaffold picks the first free port (8790 to 8799) at setup and records it here.
    preview: { port: null },
  }
}

/** The chip's words for each engagement type dcstate.ENGAGEMENT_TYPES knows. */
const ENGAGEMENT_SHORT: Record<string, string> = Object.fromEntries(
  ENGAGEMENTS.filter(spec => spec.value !== 'unsure' && spec.value !== 'other').map(spec => [spec.value, spec.short]),
)

/**
 * project.json's engagement as the band's chip: the type's short name, or the
 * label for another platform; null until a type or a label is set.
 */
export function engagementChip(raw: unknown): DemoEngagement | null {
  if (!isRecord(raw)) {
    return null
  }

  const type = typeof raw.type === 'string' && raw.type.trim() !== '' ? cleanText(raw.type, 40) : null
  const label = cleanText(raw.label, 60)
  const generic = label === '' || /^another platform\b/i.test(label)
  const short = (type !== null ? ENGAGEMENT_SHORT[type] : undefined) ?? (generic ? (type === null ? '' : 'Another platform') : clip(label, 28))

  return short === '' ? null : { type, short, confirmed: raw.confirmed === true }
}

/** What the band needs from project.json, normalised the way dcstate.normalise reads it. */
export function summarise(raw: unknown, mtimeMs: number): DemoProject | null {
  if (!isRecord(raw)) {
    return null
  }

  const artefacts: Record<string, unknown> = { ...DEFAULT_ARTEFACTS, ...(isRecord(raw.artefacts) ? raw.artefacts : {}) }
  const entries = isRecord(raw.stages) ? raw.stages : {}

  const stages: DemoStage[] = STAGES.map(stage => {
    const entry = isRecord(entries[stage.id]) ? (entries[stage.id] as Record<string, unknown>) : {}
    const given = String(entry.status ?? '') as DemoStageStatus
    let status: DemoStageStatus = STATUSES.includes(given) ? given : 'todo'

    if (stage.optional !== null && !artefacts[stage.optional] && status === 'todo') {
      status = 'skipped'
    }

    const note = cleanText(entry.note, 160)

    return note === '' ? { id: stage.id, label: stage.label, status } : { id: stage.id, label: stage.label, status, note }
  })

  const counted = stages.filter(stage => stage.status !== 'skipped')
  const current = stages.find(stage => stage.status !== 'done' && stage.status !== 'skipped') ?? null
  const date = parseDemoDate(cleanText(raw.demoDate, 60))

  return {
    customer: cleanText(raw.customer) || 'Untitled customer',
    project: cleanText(raw.project) || 'Untitled project',
    appName: cleanText(raw.appName),
    demoDate: date === null || date === '' ? null : date,
    engagement: engagementChip(raw.engagement),
    stages,
    current: current?.id ?? null,
    position: current === null ? counted.length : counted.indexOf(current) + 1,
    total: counted.length,
    done: counted.filter(stage => stage.status === 'done').length,
    mtimeMs,
  }
}

const stageOf = (project: DemoProject, id: string | null): DemoStage | undefined =>
  id === null ? undefined : project.stages.find(stage => stage.id === id)

/** `Demo: <stage label> (n/N)`, the line under the prompt; `Demo: <label> review, round n (n/N)` while a refine loop is open. */
export function statusLine(project: DemoProject, loop: Pick<DemoRefineLoop, 'label' | 'round'> | null = null): string {
  const current = stageOf(project, project.current)

  if (loop !== null) {
    return `Demo: ${loop.label} review, round ${loop.round} (${current === undefined ? project.total : project.position}/${project.total})`
  }

  if (current === undefined) {
    return `Demo: every stage done (${project.total}/${project.total})`
  }

  const waiting = current.status === 'blocked' ? ', waiting on you' : ''

  return `Demo: ${current.label}${waiting} (${project.position}/${project.total})`
}

const listOf = (words: string[]): string =>
  words.length < 2 ? (words[0] ?? '') : `${words.slice(0, -1).join(', ')} and ${words.at(-1) ?? ''}`

/** A stage note fit for a toast: no closing full stop, cut at a word near `max`. */
export function shortNote(note: string | undefined, max = 90): string {
  const text = cleanText(note, 400).replace(/[.\s]+$/, '')

  if (text.length <= max) {
    return text
  }

  const cut = text.slice(0, max)
  const space = cut.lastIndexOf(' ')

  return `${(space > max / 2 ? cut.slice(0, space) : cut).replace(/[,;:\s]+$/, '')}...`
}

/**
 * The toast when stages turn done between two reads; null when none did.
 * One stage with a note quotes it ("Research done: palette passes AA").
 */
export function doneToast(before: DemoProject | null, after: DemoProject): string | null {
  if (before === null) {
    return null
  }

  const was = new Map(before.stages.map(stage => [stage.id, stage.status]))
  const finished = after.stages.filter(stage => stage.status === 'done' && was.has(stage.id) && was.get(stage.id) !== 'done')

  if (finished.length === 0) {
    return null
  }

  const next = stageOf(after, after.current)
  const then = next === undefined ? 'Every stage is finished.' : `Next: ${next.label}.`
  const [only] = finished

  if (finished.length === 1 && only !== undefined) {
    const note = shortNote(only.note)

    if (note !== '') {
      return next === undefined ? `${only.label} done: ${note}${note.endsWith('...') ? '' : '.'} ${then}` : `${only.label} done: ${note}`
    }

    return `${only.label} done. ${then}`
  }

  return `Done: ${listOf(finished.map(stage => stage.label))}. ${then}`
}

/** What each stage does, in words that read after "Next up:" and "In progress:". */
const STAGE_WORK: Record<string, string> = {
  setup: 'setting up the folder and checking the helpers',
  intake: "reading the customer's files",
  research: 'researching the customer, their sector and their brand colours',
  expert: 'building the Instant Expert pack, so you sound like an industry insider',
  plan: 'agreeing the direction with you, in a few quick questions',
  prototype: 'building the clickable prototype for you to look at',
  verify: 'testing the prototype at every screen size and fixing what I find',
  script: 'writing the demo script and the presenter run-sheet',
  briefing: 'making the narrated For PDX walkthrough',
  brd: 'freezing the prototype, with your OK, and writing the BRD',
  sizing: 'sizing the work packages in a workbook',
  handover: 'checking everything one last time and handing it over',
}

/** The calm one-line hint under the rail: what happens next, in plain words. */
export function nextHint(project: DemoProject, isWorking: boolean, hasStudio: boolean): string {
  const current = stageOf(project, project.current)

  if (current === undefined) {
    return `Everything is ready to hand over. ${hasStudio ? 'Open studio to see it all in one place.' : 'Press Status for a summary.'}`
  }

  const work = STAGE_WORK[current.id] ?? current.label.toLowerCase()

  if (current.status === 'blocked') {
    return isWorking ? `Working on ${current.label}.` : `${current.label} is waiting on you. Press Continue and I will ask what it needs.`
  }

  if (isWorking) {
    return `Working on it: ${work}.`
  }

  return current.status === 'doing' ? `In progress: ${work}. Press Continue to carry on.` : `Next up: ${work}.`
}

// --------------------------------------------------------- folder reading

const IGNORED = new Set(['.claude', '.demo-builder', '.ds_store', 'thumbs.db', 'desktop.ini', '.localized', '.vscode', '.idea'])

const CODE_NAMES = new Set([
  '.git', '.hg', '.svn', '.github', '.gitignore', 'node_modules', 'package.json', 'package-lock.json',
  'pyproject.toml', 'setup.py', 'setup.cfg', 'requirements.txt', 'pipfile', 'poetry.lock', 'cargo.toml',
  'go.mod', 'pom.xml', 'build.gradle', 'gradlew', 'gemfile', 'composer.json', 'makefile', 'cmakelists.txt',
  'dockerfile', 'docker-compose.yml', 'tsconfig.json', 'deno.json', 'src', 'lib', 'app', 'bin', 'obj',
  'dist', 'build', 'out', 'target', 'vendor', 'packages', 'venv', '.venv', '__pycache__',
])

const DOC_EXTENSIONS = new Set([
  'pdf', 'doc', 'docx', 'dot', 'dotx', 'rtf', 'odt', 'txt', 'md', 'xls', 'xlsx', 'xlsm', 'csv', 'ods',
  'ppt', 'pptx', 'potx', 'odp', 'key', 'pages', 'numbers', 'vsd', 'vsdx', 'png', 'jpg', 'jpeg', 'gif',
  'webp', 'bmp', 'tif', 'tiff', 'heic', 'svg', 'zip', '7z', 'rar', 'eml', 'msg', 'json', 'xml', 'html',
  'htm', 'mp4', 'mov', 'mp3', 'm4a', 'wav', 'url', 'webloc',
])

const INPUT_FOLDER = /input|brief|doc|customer|client|discovery|rfp|rfq|tender|screen|shot|file|material|attach|requirement|research|^\d{2}[ _-]/i

/**
 * `empty` (nothing that matters), `inputs` (only customer files, the kind a
 * salesperson drops in) or `other` (a code project, a home folder, anything
 * else). One listing, no recursion. session-start.mjs keeps the same rule.
 */
export function classifyFolder(entries: ReadonlyArray<{ name: string; kind: string }>): DemoFolderKind {
  if (entries.length > 60) {
    return 'other'
  }

  let inputs = 0

  for (const entry of entries) {
    const name = entry.name.toLowerCase()

    if (IGNORED.has(name) || name.startsWith('~$')) {
      continue
    }

    if (CODE_NAMES.has(name)) {
      return 'other'
    }

    if (entry.kind === 'dir') {
      if (!INPUT_FOLDER.test(entry.name)) {
        return 'other'
      }

      inputs += 1
      continue
    }

    const dot = name.lastIndexOf('.')
    const ext = dot > 0 ? name.slice(dot + 1) : ''

    if (!DOC_EXTENSIONS.has(ext)) {
      return 'other'
    }

    inputs += 1
  }

  return inputs === 0 ? 'empty' : 'inputs'
}

// ------------------------------------------------------- the research board
//
// DESIGN.md section 16.1. The research skill appends one JSON object per line
// to 01_Research/board.jsonl as each lens reports, and
// templates/research/board.py collates it into 01_Research/board.json. The
// mod reads board.json; when board.jsonl is newer (findings landing between
// two collations) it collates the lines itself and keeps what only board.json
// knows (lens labels and minimums, finished lenses, themes, curated insights),
// so the board moves as each finding lands. Everything here is pure.

export const RESEARCH_PANE_ID = 'demo-builder-research'
export const RESEARCH_TITLE = 'Research board'
export const RESEARCH_DIR = '01_Research'
/** The insight line moves on every this many milliseconds, never faster. */
export const INSIGHT_MS = 9000

const LATEST_MAX = 12
const THEMES_MAX = 6
const PALETTE_MAX = 8
const INSIGHTS_MAX = 40
const INSIGHT_CHARS = 90

export const boardPathOf = (cwd: string): string => joinPath(cwd, RESEARCH_DIR, 'board.json')
export const linesPathOf = (cwd: string): string => joinPath(cwd, RESEARCH_DIR, 'board.jsonl')

export type LensSpec = { id: string; label: string; tag: string; color: string; minimum: number }

/** The nine lenses in the contract's order, each with a mid-tone colour that reads on light and dark themes. */
export const LENSES: readonly LensSpec[] = [
  { id: 'customer', label: 'The customer', tag: 'customer', color: '#4C8BF5', minimum: 5 },
  { id: 'users', label: 'Their customers and users', tag: 'users', color: '#A371F7', minimum: 5 },
  { id: 'industry', label: 'The industry', tag: 'industry', color: '#D29922', minimum: 5 },
  { id: 'processes', label: 'Core processes', tag: 'processes', color: '#2DA39A', minimum: 5 },
  { id: 'peers', label: 'Peers and alternatives', tag: 'peers', color: '#8B949E', minimum: 5 },
  { id: 'technology', label: 'Technology landscape', tag: 'technology', color: '#3AA7C9', minimum: 5 },
  { id: 'ux', label: 'Best in class UX', tag: 'UX', color: '#DB61A2', minimum: 5 },
  { id: 'brand', label: 'Brand and accessibility', tag: 'brand', color: '#E5653E', minimum: 5 },
  { id: 'inputs', label: 'Your files', tag: 'your files', color: '#57A55A', minimum: 1 },
]

const LENS_BY_ID = new Map(LENSES.map(lens => [lens.id, lens]))

/** A lens by id; one the contract does not name keeps its own id and a quiet grey. */
export const lensOf = (id: string): LensSpec => LENS_BY_ID.get(id) ?? { id, label: id, tag: id, color: '#8B949E', minimum: 5 }

/** A small glyph per kind of finding, each one cell wide. */
export const KIND_GLYPH: Record<string, string> = {
  source: '↗',
  fact: '•',
  quote: '“',
  term: '≡',
  process: '→',
  kpi: '%',
  colour: '■',
  persona: '◐',
  question: '?',
  theme: '✦',
}

/** The kind of a finding in a word a salesperson reads without help. */
export const KIND_WORD: Record<string, string> = {
  source: 'Source',
  fact: 'Fact',
  quote: 'Quote',
  term: 'Term',
  process: 'Process',
  kpi: 'Measure',
  colour: 'Colour',
  persona: 'Persona',
  question: 'Question',
  theme: 'Theme',
}

const LENS_STATUSES: readonly DemoLensStatus[] = ['waiting', 'running', 'done']
const CONFIDENCES = ['high', 'medium', 'low']

/** One line of 01_Research/board.jsonl, as the contract writes it. */
export type BoardLine = {
  ts: string
  lens: string
  kind: string
  title: string
  detail: string
  sourceId: string | null
  confidence: string
}

const count = (value: unknown): number => (typeof value === 'number' && Number.isFinite(value) && value > 0 ? Math.floor(value) : 0)
const timeOf = (iso: string): number => {
  const ms = Date.parse(iso)

  return Number.isNaN(ms) ? 0 : ms
}

/** "1 source", "3 sources", "1 process", "2 processes". */
export const plural = (n: number, one: string, many = `${one}s`): string => `${n} ${n === 1 ? one : many}`

/** Text cut at a word so it fits `max` characters, "..." marking the cut. */
export function clip(value: unknown, max: number): string {
  const text = cleanText(value, 600)

  if (text.length <= max) {
    return text
  }

  const cut = text.slice(0, max - 3)
  const space = cut.lastIndexOf(' ')

  return `${(space > max / 2 ? cut.slice(0, space) : cut).replace(/[,;:.\s]+$/, '')}...`
}

/** One finding from a parsed JSON line; null when it has no kind or title. */
export function parseBoardLine(raw: unknown): BoardLine | null {
  if (!isRecord(raw)) {
    return null
  }

  const kind = cleanText(raw.kind, 20).toLowerCase()
  const title = cleanText(raw.title, 200)

  if (kind === '' || title === '') {
    return null
  }

  const confidence = cleanText(raw.confidence, 10).toLowerCase()

  return {
    ts: cleanText(raw.ts, 40),
    lens: cleanText(raw.lens, 24).toLowerCase() || 'other',
    kind,
    title,
    detail: cleanText(raw.detail, 400),
    sourceId: typeof raw.sourceId === 'string' && raw.sourceId.trim() !== '' ? cleanText(raw.sourceId, 80) : null,
    confidence: CONFIDENCES.includes(confidence) ? confidence : 'medium',
  }
}

/** Every readable line of board.jsonl. A line still being written (cut short) is left for the next read. */
export function parseBoardLines(text: string): BoardLine[] {
  const lines: BoardLine[] = []

  for (const row of text.split(/\r?\n/)) {
    const trimmed = row.trim()

    if (trimmed === '') {
      continue
    }

    let raw: unknown = null

    try {
      raw = JSON.parse(trimmed)
    } catch {
      continue // the writer is mid-line; the next read sees it whole
    }

    const line = parseBoardLine(raw)

    if (line !== null) {
      lines.push(line)
    }
  }

  return lines
}

/** #RRGGBB in capitals from #RGB or #RRGGBB anywhere in the text; null when there is none. */
export function hexIn(text: string): string | null {
  const found = /#([0-9a-f]{6}|[0-9a-f]{3})(?![0-9a-z])/i.exec(text)

  if (found === null) {
    return null
  }

  const digits = found[1] ?? ''
  const full = digits.length === 3 ? digits.split('').map(d => d + d).join('') : digits

  return `#${full.toUpperCase()}`
}

/** The site's host from a url, for a source card: "harbourline.example". */
export function hostOf(url: string): string {
  try {
    return new URL(url).hostname.replace(/^www\./, '')
  } catch {
    return url
  }
}

const lowerFirst = (text: string): string => (/^[A-Z][a-z]/.test(text) ? text.charAt(0).toLowerCase() + text.slice(1) : text)

const INSIGHT_WORD: Record<string, string> = { term: 'Term', kpi: 'Measure', process: 'Process', fact: 'Fact', persona: 'Who', quote: 'Heard' }

/** A finding as one line to learn from: "Term: consignment note: the paperwork that travels with freight". */
export function insightOf(kind: string, title: string, detail: string): string | null {
  const word = INSIGHT_WORD[kind]

  if (word === undefined || title === '') {
    return null
  }

  const body = detail !== '' && kind !== 'fact' && kind !== 'quote' ? `${title}: ${lowerFirst(detail)}` : title

  return clip(`${word}: ${body}`, INSIGHT_CHARS)
}

/** Insights from findings, kinds taken in turn (a term, a measure, a process, a fact...) so the line varies. */
export function insightsFrom(items: ReadonlyArray<{ kind: string; title: string; detail: string; confidence?: string }>): string[] {
  const order = ['term', 'kpi', 'process', 'fact', 'persona', 'quote']
  const byKind = new Map(order.map(kind => [kind, [] as string[]]))

  for (const item of items) {
    if (item.confidence === 'low') {
      continue // the band teaches what is known, not what is doubtful
    }

    const line = insightOf(item.kind, item.title, item.detail)
    const list = byKind.get(item.kind)

    if (line !== null && list !== undefined && !list.includes(line)) {
      list.push(line)
    }
  }

  const out: string[] = []

  for (let round = 0; out.length < INSIGHTS_MAX; round += 1) {
    const before = out.length

    for (const kind of order) {
      const line = byKind.get(kind)?.[round]

      if (line !== undefined && out.length < INSIGHTS_MAX) {
        out.push(line)
      }
    }

    if (out.length === before) {
      break
    }
  }

  return out
}

/** A list of short things (terms, processes) given as strings or as {title, detail}. */
function itemsOf(value: unknown, kind: string): Array<{ kind: string; title: string; detail: string; confidence: string }> {
  if (!Array.isArray(value)) {
    return []
  }

  return value.flatMap(item => {
    if (typeof item === 'string') {
      const [title = '', ...rest] = item.split(':')

      return [{ kind, title: cleanText(title), detail: cleanText(rest.join(':'), 300), confidence: 'medium' }]
    }

    const line = isRecord(item) ? parseBoardLine({ kind, ...item }) : null

    return line === null ? [] : [{ kind, title: line.title, detail: line.detail, confidence: line.confidence }]
  })
}

const EMPTY_COUNTS: DemoResearchCounts = { sources: 0, facts: 0, terms: 0, processes: 0, kpis: 0, personas: 0, questions: 0, themes: 0 }

const COUNT_OF_KIND: Partial<Record<string, keyof DemoResearchCounts>> = {
  source: 'sources',
  fact: 'facts',
  term: 'terms',
  process: 'processes',
  kpi: 'kpis',
  persona: 'personas',
  question: 'questions',
  theme: 'themes',
}

function countsOf(lines: readonly BoardLine[]): DemoResearchCounts {
  const counts = { ...EMPTY_COUNTS }

  for (const line of lines) {
    const key = COUNT_OF_KIND[line.kind]

    if (key !== undefined) {
      counts[key] += 1
    }
  }

  return counts
}

function themeOf(raw: unknown): DemoTheme | null {
  if (!isRecord(raw)) {
    return null
  }

  const title = cleanText(raw.title, 160)

  if (title === '') {
    return null
  }

  const lenses = Array.isArray(raw.lenses) ? raw.lenses.map(id => cleanText(id, 24).toLowerCase()).filter(id => id !== '') : []
  const sources = Array.isArray(raw.sourceIds) ? raw.sourceIds.length : count(raw.sources)

  return { title, detail: cleanText(raw.detail, 300), lenses: [...new Set(lenses)].slice(0, 9), sources }
}

/**
 * The board as the pane and the band draw it, from board.json (`board`), the
 * lines of board.jsonl when they are newer (`lines`, else null), the newest
 * finding the last read showed (`freshSince`: later ones are marked new) and
 * the files' stamp. Tolerant: any part missing or malformed reads as empty.
 */
export function collateBoard(board: unknown, lines: readonly BoardLine[] | null, freshSince: string, stamp: string): DemoResearch {
  const given = isRecord(board) ? board : {}
  const givenLenses = Array.isArray(given.lenses) ? given.lenses.filter(isRecord) : []
  const fromLines = lines ?? []

  // Lenses: board.json's order and labels, else the contract's nine; any lens a line names joins the end.
  const ids = givenLenses.length > 0 ? givenLenses.map(lens => cleanText(lens.id, 24).toLowerCase()).filter(id => id !== '') : LENSES.map(lens => lens.id)

  for (const line of fromLines) {
    if (!ids.includes(line.lens)) {
      ids.push(line.lens)
    }
  }

  const lenses: DemoLens[] = [...new Set(ids)].map(id => {
    const spec = lensOf(id)
    const raw = givenLenses.find(lens => cleanText(lens.id, 24).toLowerCase() === id) ?? {}
    const status = String(raw.status ?? '') as DemoLensStatus
    const own = fromLines.filter(line => line.lens === id)
    const sources = lines === null ? count(raw.sources) : Math.max(count(raw.sources), own.filter(line => line.kind === 'source').length)
    // What a lens found besides sources: board.py writes it as `findings` (its `facts` are facts and quotes alone),
    // the same thing the lines count, so the number holds still when board.py collates them.
    const given = count(raw.findings) || count(raw.facts)
    const facts = lines === null ? given : Math.max(given, own.filter(line => line.kind !== 'source').length)
    let settled: DemoLensStatus = LENS_STATUSES.includes(status) ? status : 'waiting'

    if (settled !== 'done' && own.length > 0) {
      settled = 'running'
    }

    return { id, label: cleanText(raw.label, 40) || spec.label, sources, minimum: count(raw.minimum) || spec.minimum, facts, status: settled }
  })

  // Counts never go backwards: board.json's, or the lines' when they say more.
  const givenCounts = isRecord(given.counts) ? given.counts : {}
  const lineCounts = countsOf(fromLines)
  const counts = { ...EMPTY_COUNTS }

  for (const key of Object.keys(EMPTY_COUNTS) as Array<keyof DemoResearchCounts>) {
    counts[key] = Math.max(count(givenCounts[key]), lineCounts[key])
  }

  // The newest findings, newest first: the lines' tail when they are newer, else board.json's latest.
  const tail = lines !== null ? fromLines.slice(-LATEST_MAX) : (Array.isArray(given.latest) ? given.latest : []).map(parseBoardLine).filter((line): line is BoardLine => line !== null)
  const since = timeOf(freshSince)
  const latest: DemoFinding[] = tail
    .map((line, at) => ({ line, at }))
    .sort((a, b) => timeOf(b.line.ts) - timeOf(a.line.ts) || b.at - a.at)
    .slice(0, LATEST_MAX)
    .map(({ line }) => ({
      ts: line.ts,
      lens: line.lens,
      kind: line.kind,
      title: line.title,
      detail: line.detail,
      confidence: line.confidence,
      isNew: since > 0 && timeOf(line.ts) > since,
    }))

  // Themes: board.json's, else the theme lines, newest first.
  const givenThemes = (Array.isArray(given.themes) ? given.themes : []).map(themeOf).filter((theme): theme is DemoTheme => theme !== null)
  const lineThemes = fromLines
    .filter(line => line.kind === 'theme')
    .reverse()
    .map(line => ({ title: line.title, detail: line.detail, lenses: [line.lens], sources: 0 }))
  const themes = (givenThemes.length > 0 ? givenThemes : lineThemes).slice(0, THEMES_MAX)

  // Palette: board.json's colours, then any colour line, each once.
  const palette: string[] = []
  const colourTexts = [
    ...(Array.isArray(given.palette) ? given.palette.map(value => (isRecord(value) ? String(value.hex ?? value.title ?? '') : String(value))) : []),
    ...fromLines.filter(line => line.kind === 'colour').map(line => `${line.title} ${line.detail}`),
  ]

  for (const text of colourTexts) {
    const hex = hexIn(text)

    if (hex !== null && !palette.includes(hex) && palette.length < PALETTE_MAX) {
      palette.push(hex)
    }
  }

  // Insights: board.json's own, else made from the findings.
  const givenInsights = (Array.isArray(given.insights) ? given.insights : [])
    .map(value => clip(value, INSIGHT_CHARS))
    .filter(value => value !== '')
  const insights =
    givenInsights.length > 0
      ? [...new Set(givenInsights)].slice(0, INSIGHTS_MAX)
      : insightsFrom(
          fromLines.length > 0
            ? fromLines
            : [...itemsOf(given.terms, 'term'), ...itemsOf(given.processes, 'process'), ...tail],
        )

  const newest = latest[0]?.ts ?? ''

  return {
    updatedAt: cleanText(given.updatedAt, 40) || newest,
    lenses,
    counts,
    themes,
    latest,
    palette,
    insights,
    stamp,
    from: lines !== null ? 'lines' : 'board',
  }
}

const statusOf = (project: DemoProject | null, id: string): DemoStageStatus | undefined => project?.stages.find(stage => stage.id === id)?.status

/** True while research, or the Instant Expert built from it, is in hand. */
export const isResearching = (project: DemoProject | null): boolean =>
  statusOf(project, 'research') === 'doing' || statusOf(project, 'expert') === 'doing'

/** The band offers Open research board once research or the Instant Expert is in hand or done. */
export function hasResearchStage(project: DemoProject | null): boolean {
  return ['research', 'expert'].some(id => {
    const status = statusOf(project, id)

    return status === 'doing' || status === 'done'
  })
}

/** The insight line for the band: one of the board's insights while any stage is in hand; null otherwise. */
export function insightFor(project: DemoProject | null, research: DemoResearch | null, at: number): string | null {
  const insights = research?.insights ?? []

  if (project === null || insights.length === 0 || !project.stages.some(stage => stage.status === 'doing')) {
    return null
  }

  return insights[((at % insights.length) + insights.length) % insights.length] ?? null
}

/** The toast when research turns done: "Research done: 42 sources, 118 facts, 36 terms"; null otherwise. */
export function researchDoneToast(before: DemoProject | null, after: DemoProject, research: DemoResearch | null): string | null {
  if (before === null || research === null || statusOf(before, 'research') === 'done' || statusOf(after, 'research') !== 'done') {
    return null
  }

  const { sources, facts, terms } = research.counts

  return `Research done: ${plural(sources, 'source')}, ${plural(facts, 'fact')}, ${plural(terms, 'term')}`
}

export type BoardLook = 'running' | 'done' | 'waiting' | 'blocked'

/** The board's header state: the calm "Researching" while it runs, then what was found. */
export function boardState(project: DemoProject | null, research: DemoResearch | null): { look: BoardLook; text: string; aside: string } {
  const lenses = research?.lenses ?? []
  const done = lenses.filter(lens => lens.status === 'done').length
  const stage = statusOf(project, 'research')
  const expert = statusOf(project, 'expert')

  if (stage === 'blocked') {
    return { look: 'blocked', text: 'Research is waiting on you', aside: 'press Continue and I will ask what it needs' }
  }

  if (stage === 'doing') {
    return research === null
      ? { look: 'running', text: 'Researching', aside: 'waiting for the first findings' }
      : { look: 'running', text: 'Researching', aside: `${done} of ${lenses.length} lenses done` }
  }

  if (stage === 'done' && expert === 'doing') {
    return { look: 'running', text: 'Building the Instant Expert', aside: 'from this research' }
  }

  if (stage === 'done') {
    const counts = research?.counts

    return { look: 'done', text: 'Research done', aside: counts === undefined ? '' : `${plural(counts.sources, 'source')}, ${plural(counts.facts, 'fact')}` }
  }

  return { look: 'waiting', text: 'Research has not started yet', aside: '' }
}

/** The tool calls that may have changed the board: anything naming 01_Research or the board files. */
export function touchesResearch(input: Readonly<Record<string, unknown>>): boolean {
  return ['command', 'file_path', 'path', 'notebook_path'].some(key => {
    const value = input[key]

    return typeof value === 'string' && /01_Research|board\.jsonl?\b|research[\\/]board\.py/i.test(value)
  })
}

// ---------------------------------------------------------- the refine loop
//
// DESIGN.md 17.2. templates/refine/refine_log.py appends one JSON object per
// event to .demo-builder/refine.jsonl: {ts, event, stage, round, notes[],
// changes[], pins{open,done}, approved, ...}, event open | snapshot | pins |
// round | next | undo | approved | closed. A loop for a checkpoint is open
// from its "open" until its "approved" or "closed". The mod reads the file
// itself with the rule `refine_log.py status --json` uses (its loops() and
// summarise(), field for field), so the band never waits on a process.
// Everything here is pure.

export const REFINE_FILE = 'refine.jsonl'
export const refinePathOf = (cwd: string): string => joinPath(cwd, STATE_DIR, REFINE_FILE)

/** Each checkpoint's label, exactly as refine_log.py LABELS. */
export const REFINE_LABELS: Record<string, string> = {
  research: 'Research',
  expert: 'Instant Expert',
  plan: 'Plan',
  blueprint: 'Solution Blueprint',
  prototype: 'Prototype',
  verify: 'Test',
  script: 'Demo script and run-sheet',
  briefing: 'For PDX briefing',
  brd: 'BRD',
  sizing: 'Sizing',
  handover: 'Handover',
  studio: 'Demo Studio',
  setup: 'Set up',
  intake: 'Read inputs',
}

const REFINE_LIST_MAX = 12
const PHASE_EVENTS = ['open', 'snapshot', 'round', 'undo', 'next']

export type RefineRecord = Record<string, unknown>

/** One loop's records, as refine_log.py loops() groups them; `ended` is approved, closed or superseded. */
export type RefineLoopRecords = { stage: string | null; records: RefineRecord[]; ended: string | null }

/** `refine_log.py status --json` for one loop: the open loop, or an ended one. */
export type RefineStatus = DemoRefineLoop & { open: boolean; approved: boolean; ended: string | null }

/** Every readable record of refine.jsonl, in file order. A line still being written (cut short) is left for the next read. */
export function parseRefineLog(text: string): RefineRecord[] {
  const out: RefineRecord[] = []

  for (const row of text.split(/\r?\n/)) {
    const trimmed = row.trim()

    if (trimmed === '') {
      continue
    }

    try {
      const raw: unknown = JSON.parse(trimmed)

      if (isRecord(raw)) {
        out.push(raw)
      }
    } catch {
      continue // the writer is mid-line; the next read sees it whole
    }
  }

  return out
}

const stageKey = (value: unknown): string | null => (typeof value === 'string' ? value : null)
const eventOf = (record: RefineRecord): string => (typeof record.event === 'string' ? record.event : '')
const roundOf = (record: RefineRecord): number | null =>
  typeof record.round === 'number' && Number.isInteger(record.round) ? record.round : null
const tsOf = (record: RefineRecord | undefined): string | null => (record !== undefined && typeof record.ts === 'string' ? cleanText(record.ts, 40) : null)

/** refine_log.py loops(): each loop starts at an "open" (a second "open" supersedes the first) and ends at "approved" or "closed". */
export function refineLoops(records: readonly RefineRecord[]): RefineLoopRecords[] {
  const out: RefineLoopRecords[] = []
  const current = new Map<string | null, RefineLoopRecords>()

  for (const record of records) {
    const stage = stageKey(record.stage)
    const event = eventOf(record)

    if (event === 'open') {
      const before = current.get(stage)

      if (before !== undefined) {
        before.ended = 'superseded'
      }

      const loop: RefineLoopRecords = { stage, records: [record], ended: null }
      current.set(stage, loop)
      out.push(loop)
      continue
    }

    let loop = current.get(stage)

    if (loop === undefined) {
      loop = { stage, records: [], ended: null }
      current.set(stage, loop)
      out.push(loop)
    }

    loop.records.push(record)

    if (event === 'approved' || event === 'closed') {
      loop.ended = event
      current.delete(stage)
    }
  }

  return out
}

/** Python's str.capitalize: the first letter up, the rest down. */
const capitalise = (text: string): string => text.charAt(0).toUpperCase() + text.slice(1).toLowerCase()

const countOf = (value: unknown): number => {
  const n = typeof value === 'number' ? value : typeof value === 'string' ? Number(value) : 0

  return Number.isFinite(n) ? Math.trunc(n) : 0
}

const linesOf = (value: unknown): string[] =>
  (Array.isArray(value) ? value : [])
    .map(item => clip(item, 160))
    .filter(item => item !== '')
    .slice(0, REFINE_LIST_MAX)

/** refine_log.py summarise(): where a loop stands, round n and its phase (collecting notes, applying, applied), pins, changes. */
export function summariseLoop(loop: RefineLoopRecords): RefineStatus {
  const recs = loop.records
  const undone = new Set(recs.filter(r => eventOf(r) === 'undo').map(r => roundOf(r) ?? r.round ?? null))
  const numbered = recs.filter(r => ['round', 'snapshot', 'undo'].includes(eventOf(r))).map(roundOf).filter((n): n is number => n !== null)
  const maxSeen = Math.max(0, ...numbered)
  let phaseAt = -1

  for (let at = recs.length - 1; at >= 0; at -= 1) {
    if (PHASE_EVENTS.includes(eventOf(recs[at] ?? {}))) {
      phaseAt = at
      break
    }
  }

  const phaseRec = phaseAt < 0 ? undefined : recs[phaseAt]
  const event = phaseRec === undefined ? 'open' : eventOf(phaseRec)
  let phase: DemoRefinePhase = 'collecting'
  let round = maxSeen + 1
  let changes: unknown = []
  let notes: unknown = []

  if (event === 'snapshot') {
    phase = 'applying'
    round = (phaseRec === undefined ? null : roundOf(phaseRec)) || maxSeen
  } else if (event === 'round') {
    phase = 'applied'
    round = (phaseRec === undefined ? null : roundOf(phaseRec)) || maxSeen
    changes = phaseRec?.changes ?? []
    notes = phaseRec?.notes ?? []
  } else {
    notes = phaseRec === undefined ? [] : recs.slice(phaseAt + 1).filter(r => eventOf(r) === 'pins').flatMap(r => (Array.isArray(r.notes) ? r.notes : []))
  }

  let pins = { open: 0, done: 0 }

  for (const r of recs) {
    if (eventOf(r) !== 'snapshot' && isRecord(r.pins)) {
      pins = { open: countOf(r.pins.open), done: countOf(r.pins.done) }
    }
  }

  const logged = new Set(recs.filter(r => eventOf(r) === 'round').map(r => roundOf(r) ?? r.round ?? null))

  for (const n of undone) {
    logged.delete(n)
  }

  const canUndo = recs.some(r => eventOf(r) === 'snapshot' && !undone.has(roundOf(r) ?? r.round ?? null))
  const stage = loop.stage ?? ''
  const firstText = (key: string): string | null => {
    const found = recs.find(r => typeof r[key] === 'string' && r[key] !== '')?.[key]

    return typeof found === 'string' ? cleanText(found, 200) : null
  }

  return {
    open: loop.ended === null,
    stage,
    label: REFINE_LABELS[stage] ?? capitalise(stage),
    artefact: firstText('artefact'),
    loop: firstText('loop'),
    round,
    phase,
    roundsLogged: logged.size,
    undone: [...undone].filter((n): n is number => typeof n === 'number' && Number.isInteger(n)).sort((a, b) => a - b),
    pins,
    changes: linesOf(changes),
    notes: linesOf(notes),
    canUndo,
    approved: loop.ended === 'approved',
    ended: loop.ended,
    startedAt: tsOf(recs[0]),
    updatedAt: tsOf(recs.at(-1)),
  }
}

/** `refine_log.py status [--stage X] --json`: the newest open loop (for one stage when given), or `{open: false}`. */
export function refineStatus(records: readonly RefineRecord[], stage: string | null = null): RefineStatus | { open: false } {
  const loop = [...refineLoops(records)].reverse().find(each => each.ended === null && (stage === null || each.stage === stage))

  return loop === undefined ? { open: false } : summariseLoop(loop)
}

/** A loop's status as $.state keeps it: the fields of DemoRefineLoop alone. */
function loopOnly(status: RefineStatus): DemoRefineLoop {
  const { stage, label, artefact, loop, round, phase, roundsLogged, undone, pins, changes, notes, canUndo, startedAt, updatedAt } = status

  return { stage, label, artefact, loop, round, phase, roundsLogged, undone, pins, changes, notes, canUndo, startedAt, updatedAt }
}

/**
 * The refine log as the band reads it: the newest open loop, and, while none
 * is open, the checkpoint the newest ending approved (a pause, "closed", is
 * not a pass). `stamp` is the file's time and size.
 */
export function readRefine(text: string, stamp: string): DemoRefine {
  const records = parseRefineLog(text)
  const loops = refineLoops(records)
  const status = refineStatus(records)
  const open = 'stage' in status ? loopOnly(status) : null
  let approved: DemoRefineApproval | null = null

  if (open === null) {
    const last = [...records].reverse().find(record => ['approved', 'closed'].includes(eventOf(record)))
    const loop = last === undefined || eventOf(last) !== 'approved' ? undefined : loops.find(each => each.records.includes(last))

    if (last !== undefined && loop !== undefined) {
      const summary = summariseLoop(loop)

      approved = { stage: summary.stage, label: summary.label, at: tsOf(last) ?? '', rounds: summary.roundsLogged }
    }
  }

  return { stamp, open, approved }
}

/** The stage each checkpoint belongs to: the Solution Blueprint is made inside the plan stage. */
const CHECKPOINT_STAGE: Record<string, string> = { blueprint: 'plan' }

/** What follows a checkpoint, in words that read after "Carrying on to". */
const NEXT_WORDS: Record<string, string> = {
  setup: 'setting up',
  intake: "reading the customer's files",
  research: 'the research',
  expert: 'the Instant Expert',
  plan: 'the plan',
  prototype: 'the prototype',
  verify: 'testing',
  script: 'the demo script',
  briefing: 'the For PDX briefing',
  brd: 'the BRD',
  sizing: 'the sizing workbook',
  handover: 'the handover',
}

/**
 * Where the self-driving pipeline goes after a checkpoint passed (DESIGN.md
 * 17.3), in words: "testing" after the prototype, "the Solution Blueprint"
 * after the plan (made inside the plan stage). Null once that next step is
 * already in hand (the band's own line shows it) or nothing follows.
 */
export function carryingOnTo(project: DemoProject, approved: DemoRefineApproval | null): string | null {
  if (approved === null) {
    return null
  }

  const stageId = CHECKPOINT_STAGE[approved.stage] ?? approved.stage
  const at = project.stages.findIndex(stage => stage.id === stageId)
  const own = project.stages[at]

  if (own === undefined) {
    return null
  }

  if (approved.stage === 'plan') {
    return own.status === 'done' || own.status === 'skipped' ? null : 'the Solution Blueprint'
  }

  const next = project.stages.slice(at + 1).find(stage => stage.status !== 'done' && stage.status !== 'skipped')

  if (next === undefined || next.status === 'doing' || next.status === 'blocked') {
    return null
  }

  return NEXT_WORDS[next.id] ?? next.label
}

/** The toast when an open loop is approved between two reads: "Prototype locked in. Carrying on to testing."; null otherwise. */
export function approvalToast(before: DemoRefine | null, after: DemoRefine | null, project: DemoProject | null): string | null {
  const was = before?.open ?? null
  const passed = after?.approved ?? null

  if (was === null || passed === null || passed.stage !== was.stage || after?.open !== null) {
    return null
  }

  const next = project === null ? null : carryingOnTo(project, passed)

  return next === null ? `${passed.label} locked in.` : `${passed.label} locked in. Carrying on to ${next}.`
}

// ---------------------------------------------------------- colour swatches

const B64 = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/'

/** Standard padded base64, with no runtime help. */
export function base64(bytes: Uint8Array): string {
  let out = ''

  for (let at = 0; at < bytes.length; at += 3) {
    const n = ((bytes[at] ?? 0) << 16) | ((bytes[at + 1] ?? 0) << 8) | (bytes[at + 2] ?? 0)

    out += B64.charAt((n >> 18) & 63) + B64.charAt((n >> 12) & 63)
    out += at + 1 < bytes.length ? B64.charAt((n >> 6) & 63) : '='
    out += at + 2 < bytes.length ? B64.charAt(n & 63) : '='
  }

  return out
}

/** The terminal's own colour, for a Raster cell. */
export const DEFAULT_CELL_COLOUR = 0x01000000

/** A Raster's `cells`: each cell [codePoint, foreground, background] as little-endian u32s, base64. */
export function rasterCells(cells: ReadonlyArray<readonly [number, number, number]>): string {
  const bytes = new Uint8Array(cells.length * 12)
  const view = new DataView(bytes.buffer)

  cells.forEach(([codePoint, foreground, background], at) => {
    view.setUint32(at * 12, codePoint, true)
    view.setUint32(at * 12 + 4, foreground, true)
    view.setUint32(at * 12 + 8, background, true)
  })

  return base64(bytes)
}

const rgbOf = (hex: string): number => Number.parseInt(hex.slice(1, 7), 16)

function luminance(hex: string): number {
  const rgb = rgbOf(hex)
  const channel = (shift: number): number => {
    const c = ((rgb >> shift) & 255) / 255

    return c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4
  }

  return 0.2126 * channel(16) + 0.7152 * channel(8) + 0.0722 * channel(0)
}

/** The label colour on a swatch: near black or white, whichever reads better. */
export function inkOn(hex: string): string {
  const l = luminance(hex)

  return (l + 0.05) / 0.05 >= 1.05 / (l + 0.05) ? '#161616' : '#FFFFFF'
}

/** A swatch is nine cells: " #0B3D5C " on the colour, with half-block rims above and below. */
export const SWATCH_COLUMNS = 9
export const SWATCH_ROWS = 3

/** One Raster's cells for a row of swatches, one cell apart. */
export function swatchCells(colours: readonly string[]): { columns: number; rows: number; cells: string } {
  const columns = colours.length * (SWATCH_COLUMNS + 1) - 1
  const grid: Array<readonly [number, number, number]> = []
  const blank = [0x20, DEFAULT_CELL_COLOUR, DEFAULT_CELL_COLOUR] as const

  for (let row = 0; row < SWATCH_ROWS; row += 1) {
    colours.forEach((hex, at) => {
      const colour = rgbOf(hex)
      const label = ` ${hex} `.padEnd(SWATCH_COLUMNS).slice(0, SWATCH_COLUMNS)

      for (let x = 0; x < SWATCH_COLUMNS; x += 1) {
        if (row === 0) {
          grid.push([0x2584, colour, DEFAULT_CELL_COLOUR]) // lower half block: the chip's top rim
        } else if (row === SWATCH_ROWS - 1) {
          grid.push([0x2580, colour, DEFAULT_CELL_COLOUR]) // upper half block: its bottom rim
        } else {
          grid.push([label.charCodeAt(x), rgbOf(inkOn(hex)), colour])
        }
      }

      if (at < colours.length - 1) {
        grid.push(blank)
      }
    })
  }

  return { columns, rows: SWATCH_ROWS, cells: rasterCells(grid) }
}

const xmlEscape = (text: string): string => text.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;')

/** The palette as one SVG: rounded chips in rows of `perRow`, each labelled with its hex in a colour that reads on it. */
export function paletteSvg(colours: readonly string[], perRow: number): { source: string; width: number; height: number } {
  const across = Math.max(1, Math.min(perRow, colours.length))
  const chipW = 92
  const chipH = 40
  const gap = 8
  const rows = Math.ceil(colours.length / across)
  const width = across * chipW + (across - 1) * gap
  const height = rows * chipH + (rows - 1) * gap
  const chips = colours.map((hex, at) => {
    const x = (at % across) * (chipW + gap)
    const y = Math.floor(at / across) * (chipH + gap)

    return (
      `<rect x="${x + 0.5}" y="${y + 0.5}" width="${chipW - 1}" height="${chipH - 1}" rx="8" fill="${hex}" stroke="#80808059"/>` +
      `<text x="${x + chipW / 2}" y="${y + chipH / 2 + 4.5}" text-anchor="middle" fill="${inkOn(hex)}" ` +
      `font-family="ui-monospace,SFMono-Regular,Consolas,monospace" font-size="13" font-weight="600">${xmlEscape(hex)}</text>`
    )
  })

  return {
    source: `<svg xmlns="http://www.w3.org/2000/svg" width="${width}" height="${height}" viewBox="0 0 ${width} ${height}">${chips.join('')}</svg>`,
    width,
    height,
  }
}

// ------------------------------------------------------------------ views

type Kit = Pick<Elements['terminal'], 'Box' | 'Text' | 'Button'>
type FormKit = Kit & Pick<Elements['terminal'], 'Input' | 'Select'>

const BRAND = '#D81F26'

/** How a stage is drawn: its status, or `current` for the stage in hand (the first not done or skipped). */
export type StageLook = DemoStageStatus | 'current'

export const lookOf = (stage: DemoStage, project: DemoProject): StageLook =>
  stage.id === project.current && (stage.status === 'todo' || stage.status === 'doing') ? 'current' : stage.status

const GLYPH: Record<StageLook, string> = { done: '●', doing: '◉', current: '◉', todo: '○', skipped: '◌', blocked: '▲' }

type Tone = { color?: string; dimColor?: true; bold?: true }

// Only the stage in hand is bright: finished stages are a quiet green, the rest dim.
const TONE: Record<StageLook, Tone> = {
  done: { color: 'success', dimColor: true },
  doing: { color: 'claude', bold: true },
  current: { color: 'claude', bold: true },
  todo: { dimColor: true },
  skipped: { dimColor: true },
  blocked: { color: 'warning', bold: true },
}

// The strip: a heavy bar for work done or in hand, a light rule for work to come, dots for skipped.
const BAR: Record<StageLook, string> = { done: '━', doing: '━', current: '━', blocked: '━', todo: '─', skipped: '┄' }

const BAR_TONE: Record<StageLook, Tone> = {
  done: { color: 'success' },
  doing: { color: 'claude', bold: true },
  current: { color: 'claude', bold: true },
  todo: { dimColor: true },
  skipped: { dimColor: true },
  blocked: { color: 'warning', bold: true },
}

export type RailTier = 'full' | 'focus' | 'brief'

const doneText = (project: DemoProject): string => `${project.done}/${project.total} done`
const FOCUS_BAR = 3
const SEPARATOR = '  ·  '

/** Each stage's width in the full strip: its label, at least three cells. */
const fullWidth = (stage: DemoStage): number => Math.max(3, stage.label.length)

function stripWidth(project: DemoProject, tier: RailTier): number {
  const n = project.stages.length

  if (tier === 'full') {
    return project.stages.reduce((sum, stage) => sum + fullWidth(stage), 0) + (n - 1)
  }

  return tier === 'focus' ? n * FOCUS_BAR + (n - 1) : n
}

/** How much of the strip fits: a labelled segment per stage, a bar per stage, or one compact bar. */
export function railTier(project: DemoProject, columns: number): RailTier {
  const tail = 2 + doneText(project).length

  if (columns >= stripWidth(project, 'full') + tail) {
    return 'full'
  }

  return columns >= stripWidth(project, 'focus') + tail ? 'focus' : 'brief'
}

/** `research` is the Research board button's label, or null when the band has no room or nothing to show. */
export type BandButtons = { go: boolean; studio: boolean; status: boolean; research: string | null }

export const RESEARCH_LABEL = 'Open research board'
export const RESEARCH_SHORT = 'Research'

/**
 * Which buttons the title row carries: Continue first (the main action), then
 * Open studio, Open research board and Status. The research button opens a
 * pane and submits nothing, so it stays while a turn runs (that is when the
 * research is being done); it takes the room the others leave the title, its
 * short label when tight. `reserved` is what else sits in the title row's
 * right-hand group (the countdown, when the strip has no room for it).
 */
export function bandButtons(project: DemoProject, columns: number, isWorking: boolean, hasStudio: boolean, hasResearch = false, reserved = 0): BandButtons {
  const isFinished = project.current === null
  const studio = hasStudio && !isWorking && (columns >= 40 || isFinished)
  const base: BandButtons = {
    go: !isWorking && !isFinished,
    studio,
    status: !isWorking && (columns >= (studio ? 60 : 44) || isFinished),
    research: null,
  }

  if (!hasResearch) {
    return base
  }

  // The full label while the title keeps the customer and most of the project; the short one while the customer's name fits.
  const title = 2 + project.customer.length + 5 + project.project.length
  const room = columns - reserved - buttonsWidth(base, isWorking) - 1
  const research =
    room - (RESEARCH_LABEL.length + 4) >= Math.min(44, title)
      ? RESEARCH_LABEL
      : room - (RESEARCH_SHORT.length + 4) >= Math.min(24, title)
        ? RESEARCH_SHORT
        : null

  return { ...base, research }
}

/**
 * The band's Pause (DESIGN.md 17.3): `offer` while a turn works on a stage in
 * hand, `asked` once pressed (the band says it is pausing), `none` otherwise.
 * A pause is pressed once: the button gives way to the words.
 */
export type PauseLook = 'none' | 'offer' | 'asked'

export const PAUSING_TEXT = 'pausing after this step'

export function pauseLook(project: DemoProject, isWorking: boolean, paused: string | null): PauseLook {
  const current = stageOf(project, project.current)

  if (!isWorking || current === undefined) {
    return 'none'
  }

  if (paused !== null && paused === current.id) {
    return 'asked'
  }

  return current.status === 'doing' ? 'offer' : 'none'
}

/** Cells the title row's right-hand group takes on the terminal (`[ label ]` per button). */
function buttonsWidth(buttons: BandButtons, isWorking: boolean, pause: PauseLook = 'none'): number {
  const parts = [
    isWorking && pause !== 'asked' ? 'working'.length : 0,
    pause === 'asked' ? PAUSING_TEXT.length : 0,
    pause === 'offer' ? PAUSE_LABEL.length + 4 : 0,
    buttons.go ? 'Continue'.length + 4 : 0,
    buttons.studio ? 'Open studio'.length + 4 : 0,
    buttons.research !== null ? buttons.research.length + 4 : 0,
    buttons.status ? 'Status'.length + 4 : 0,
  ].filter(width => width > 0)

  return parts.reduce((sum, width) => sum + width, 0) + Math.max(0, parts.length - 1)
}

export type BandLayout = {
  tier: RailTier
  /** "5/12 done", or "5/12" when tight. */
  tail: string
  /** The countdown at the end of the strip, when it fits there. */
  countdown: Countdown | null
  /** The countdown in the title row instead, when the strip had no room for it. */
  titleCountdown: Countdown | null
  showCurrent: boolean
  showHint: boolean
  /** The rotating insight line, last; it goes after the hint when the band is short. */
  showInsight: boolean
  /** "Carrying on to testing" after a checkpoint passed; it goes after the insight, before the labels. */
  showCarryOn: boolean
}

/** What the band draws at this size: the strip tier, the strip's tail, where the countdown goes, and which lines fit. */
export function bandLayout(
  project: DemoProject,
  columns: number,
  maxRows: number,
  today: string,
  rightWidth = 0,
  hasInsight = false,
  hasCarryOn = false,
): BandLayout {
  let tier = railTier(project, columns)
  const hasNote = stageOf(project, project.current)?.note !== undefined
  // Title, strip (two rows when labelled), the current stage, the hint when a note took that line, the carry-on line, then the insight.
  let rows = 1 + (tier === 'full' ? 2 : 1) + 1 + (hasNote ? 1 : 0) + (hasCarryOn ? 1 : 0) + (hasInsight ? 1 : 0)
  let showHint = hasNote
  let showInsight = hasInsight
  let showCarryOn = hasCarryOn
  let showCurrent = true

  if (rows > maxRows && showHint) {
    showHint = false
    rows -= 1
  }

  if (rows > maxRows && showInsight) {
    showInsight = false
    rows -= 1
  }

  if (rows > maxRows && showCarryOn) {
    showCarryOn = false
    rows -= 1
  }

  if (rows > maxRows && tier === 'full') {
    tier = 'focus'
    rows -= 1
  }

  if (rows > maxRows) {
    showCurrent = false
  }

  const room = columns - stripWidth(project, tier) - 2
  const done = doneText(project)
  const brief = `${project.done}/${project.total}`
  const tail = room >= done.length ? done : brief
  const long = countdown(project.demoDate, today, true)
  const short = countdown(project.demoDate, today, false)
  const fits = (extra: Countdown | null): boolean => extra !== null && room >= tail.length + SEPARATOR.length + extra.text.length
  const inStrip = fits(long) ? long : fits(short) ? short : null
  // Otherwise beside the buttons, while the title keeps room for the customer's name.
  const inTitle = inStrip === null && short !== null && columns - rightWidth - 2 - short.text.length >= 28 ? short : null

  return { tier, tail, countdown: inStrip, titleCountdown: inTitle, showCurrent, showHint, showInsight, showCarryOn }
}

function stripView(kit: Kit, project: DemoProject, layout: BandLayout): RenderElement {
  const { Box, Text } = kit
  const tail = (
    <Box flexShrink={0}>
      <Text>
        <Text bold>{layout.tail}</Text>
        {layout.countdown !== null ? <Text dimColor>{SEPARATOR}</Text> : null}
        {layout.countdown !== null ? (
          <Text {...(layout.countdown.isNear ? { color: 'warning', bold: true as const } : {})}>{layout.countdown.text}</Text>
        ) : null}
      </Text>
    </Box>
  )

  if (layout.tier === 'full') {
    return (
      <Box flexDirection="row" columnGap={2}>
        <Box flexDirection="row" columnGap={1} flexShrink={0}>
          {project.stages.map(stage => {
            const look = lookOf(stage, project)

            return (
              <Box flexDirection="column" width={fullWidth(stage)} flexShrink={0}>
                <Text {...BAR_TONE[look]}>{BAR[look].repeat(fullWidth(stage))}</Text>
                <Text {...TONE[look]} wrap="truncate-end">{stage.label}</Text>
              </Box>
            )
          })}
        </Box>
        {tail}
      </Box>
    )
  }

  const width = layout.tier === 'focus' ? FOCUS_BAR : 1

  return (
    <Box flexDirection="row" columnGap={2}>
      <Box flexDirection="row" columnGap={layout.tier === 'focus' ? 1 : 0} flexShrink={0}>
        {project.stages.map(stage => {
          const look = lookOf(stage, project)

          return <Text {...BAR_TONE[look]}>{BAR[look].repeat(width)}</Text>
        })}
      </Box>
      {tail}
    </Box>
  )
}

/** The line under the strip: the stage in hand, then its note (or the hint when it has none). */
function currentView(kit: Kit, project: DemoProject, hint: string): RenderElement {
  const { Box, Text } = kit
  const current = stageOf(project, project.current)

  if (current === undefined) {
    return (
      <Box>
        <Text wrap="truncate-end">
          <Text color="success" bold>{`${GLYPH.done} Every stage done`}</Text>
          <Text dimColor>{`  ${hint}`}</Text>
        </Text>
      </Box>
    )
  }

  const look = lookOf(current, project)

  return (
    <Box>
      <Text wrap="truncate-end">
        <Text {...TONE[look]}>{`${GLYPH[look]} ${current.label}`}</Text>
        <Text {...(current.note === undefined ? { dimColor: true as const } : {})}>{`  ${current.note ?? hint}`}</Text>
      </Text>
    </Box>
  )
}

/** The insight line's glyph: a small star, the colour of a suggestion. */
export const INSIGHT_GLYPH = '✦'

/** "Term: consignment note: ..." splits into its lead word ("Term:") and the rest, so the lead can be tinted. */
export function splitInsight(text: string): { lead: string; rest: string } {
  const found = /^([A-Z][A-Za-z]{1,11}:)\s+(.+)$/.exec(text)

  return found === null ? { lead: '', rest: text } : { lead: found[1] ?? '', rest: found[2] ?? '' }
}

/** The insight line: one thing to learn while the work runs. */
function insightView(kit: Kit, insight: string): RenderElement {
  const { Box, Text } = kit
  const { lead, rest } = splitInsight(insight)

  return (
    <Box>
      <Text wrap="truncate-end">
        <Text color="suggestion">{`${INSIGHT_GLYPH} `}</Text>
        {lead !== '' ? <Text color="suggestion">{`${lead} `}</Text> : null}
        <Text>{rest}</Text>
      </Text>
    </Box>
  )
}

export type BandActions = {
  go: () => void
  status: () => void
  studio: () => void
  research: () => void
  start: () => void
  hide: () => void
  /** The Refine band's three verdicts and the band's Pause. */
  notes: () => void
  perfect: () => void
  undo: () => void
  pause: () => void
}

export type BandInput = {
  columns: number
  maxRows: number
  isWorking: boolean
  hasStudio: boolean
  today: string
  /** The band offers Open research board (research or the Instant Expert in hand or done, and the pane not open). */
  hasResearch?: boolean
  /** The insight to show under the strip, or null. */
  insight?: string | null
  /** Pause: offered, already asked, or neither. */
  pause?: PauseLook
  /** Where the pipeline carries on to after a checkpoint passed ("testing"), or null. */
  carryOn?: string | null
}

/** The engagement chip's words: "ODC (to confirm)" until the plan confirms it, then "ODC". */
export function chipText(engagement: DemoEngagement | null): { short: string; aside: string } | null {
  return engagement === null ? null : { short: engagement.short, aside: engagement.confirmed ? '' : ' (to confirm)' }
}

/** The title row's own words, given the room it has: the app name and the engagement chip go first when tight. */
export function titleParts(project: DemoProject, columns: number, room: number): { title: string; chip: boolean } {
  const chip = chipText(project.engagement)
  const chipWidth = chip === null ? 0 : SEPARATOR.length + chip.short.length + chip.aside.length
  const withApp = project.appName !== '' && columns >= 90 ? `${project.project}, ${project.appName}` : project.project
  const width = (title: string): number => 2 + project.customer.length + SEPARATOR.length + title.length

  if (chip === null) {
    return { title: withApp, chip: false }
  }

  if (width(withApp) + chipWidth <= room) {
    return { title: withApp, chip: true }
  }

  // The chip outranks the app name, never the project: it shows whole or not at all.
  return width(project.project) + chipWidth <= room ? { title: project.project, chip: true } : { title: withApp, chip: false }
}

/** The line after a checkpoint passed: what was locked in, and where the pipeline carries on to by itself. */
function carryOnView(kit: Kit, next: string, label: string): RenderElement {
  const { Box, Text } = kit

  return (
    <Box>
      <Text wrap="truncate-end">
        <Text color="success">{`${CARRY_GLYPH} `}</Text>
        <Text color="claude">{`Carrying on to ${next}`}</Text>
        {label !== '' ? <Text dimColor>{`${SEPARATOR}${label} locked in`}</Text> : null}
      </Text>
    </Box>
  )
}

/** The carry-on line's glyph: an arrow, one cell wide. */
export const CARRY_GLYPH = '→'

function projectBand(kit: Kit, project: DemoProject, input: BandInput, actions: BandActions, lockedIn = ''): RenderElement {
  const { Box, Text, Button } = kit
  const { columns, isWorking, hasStudio } = input
  const insight = input.insight ?? null
  const carryOn = input.carryOn ?? null
  const pause = input.pause ?? 'none'
  const rows = Math.max(1, input.maxRows)
  // Pause sits beside "working"; its room is held before the research button takes what is left.
  const pauseExtra = buttonsWidth({ go: false, studio: false, status: false, research: null }, isWorking, pause) - (isWorking ? 'working'.length : 0)
  // The countdown keeps its place beside the buttons: the research button takes what is left after it.
  const plain = bandButtons(project, columns, isWorking, hasStudio)
  const first = bandLayout(project, columns, rows, input.today, buttonsWidth(plain, isWorking, pause), insight !== null, carryOn !== null)
  const reserved = (first.titleCountdown === null ? 0 : first.titleCountdown.text.length + 2) + pauseExtra
  const offered = bandButtons(project, columns, isWorking, hasStudio, input.hasResearch === true, reserved)
  const second = bandLayout(project, columns, rows, input.today, buttonsWidth(offered, isWorking, pause), insight !== null, carryOn !== null)
  // Never at the countdown's expense: where the button would push it out, the band goes without the button.
  const keepsCountdown = first.titleCountdown === null || second.titleCountdown !== null
  const buttons = keepsCountdown ? offered : plain
  const layout = keepsCountdown ? second : first
  const right = buttonsWidth(buttons, isWorking, pause) + (layout.titleCountdown === null ? 0 : layout.titleCountdown.text.length + 2)
  const { title, chip: showsChip } = titleParts(project, columns, columns - right - 1)
  const chip = showsChip ? chipText(project.engagement) : null
  const hint = nextHint(project, isWorking, hasStudio)
  const current = stageOf(project, project.current)
  const near = (left: Countdown): Tone => (left.isNear ? { color: 'warning', bold: true } : {})

  return (
    <Box flexDirection="column" width={columns}>
      <Box flexDirection="row" justifyContent="space-between" columnGap={1}>
        <Box flexShrink={1}>
          <Text wrap="truncate-end">
            <Text color={BRAND}>◆ </Text>
            <Text bold>{project.customer}</Text>
            <Text dimColor>{SEPARATOR}</Text>
            <Text>{title}</Text>
            {chip !== null ? <Text dimColor>{SEPARATOR}</Text> : null}
            {chip !== null ? <Text color="suggestion">{chip.short}</Text> : null}
            {chip !== null && chip.aside !== '' ? <Text dimColor>{chip.aside}</Text> : null}
          </Text>
        </Box>
        <Box flexDirection="row" columnGap={1} flexShrink={0}>
          {layout.titleCountdown !== null ? <Text {...near(layout.titleCountdown)}>{`${layout.titleCountdown.text} `}</Text> : null}
          {isWorking && pause !== 'asked' ? <Text dimColor>working</Text> : null}
          {pause === 'asked' ? <Text color="warning">{PAUSING_TEXT}</Text> : null}
          {pause === 'offer' ? <Button key="pause" label={PAUSE_LABEL} dimColor onPress={actions.pause} /> : null}
          {buttons.go ? <Button key="continue" variant="primary" label="Continue" onPress={actions.go} /> : null}
          {buttons.studio ? <Button key="studio" label="Open studio" onPress={actions.studio} /> : null}
          {buttons.research !== null ? <Button key="research" label={buttons.research} onPress={actions.research} /> : null}
          {buttons.status ? <Button key="status" label="Status" onPress={actions.status} /> : null}
        </Box>
      </Box>
      {stripView(kit, project, layout)}
      {layout.showCurrent ? currentView(kit, project, hint) : null}
      {layout.showCurrent && layout.showHint && current?.note !== undefined ? (
        <Box>
          <Text dimColor wrap="truncate-end">{hint}</Text>
        </Box>
      ) : null}
      {layout.showCarryOn && carryOn !== null ? carryOnView(kit, carryOn, lockedIn) : null}
      {layout.showInsight && insight !== null ? insightView(kit, insight) : null}
    </Box>
  )
}

// --------------------------------------------------------- the Refine band

/** The Refine band's buttons at a width: each label, or null when it is not drawn (none while a turn works). */
export type RefineButtons = { notes: string | null; perfect: string | null; undo: string | null }

const NOTES_SHORT = 'Send notes'
const PERFECT_SHORT = 'Perfect'

/**
 * Which verdicts the Refine band's title row carries: Send my notes (the main
 * action), Perfect, carry on, then Undo last round while there is a round to
 * undo. Undo goes first when the title needs the room, then the labels
 * shorten; while a turn works there is nothing to press.
 */
export function refineButtons(loop: Pick<DemoRefineLoop, 'canUndo'>, columns: number, isWorking: boolean, titleWidth: number): RefineButtons {
  if (isWorking) {
    return { notes: null, perfect: null, undo: null }
  }

  const need = Math.min(titleWidth, 28)
  const width = (labels: Array<string | null>): number => {
    const shown = labels.filter((label): label is string => label !== null)

    return shown.reduce((sum, label) => sum + label.length + 4, 0) + Math.max(0, shown.length - 1)
  }
  const tries: RefineButtons[] = [
    { notes: NOTES_LABEL, perfect: PERFECT_LABEL, undo: loop.canUndo ? UNDO_LABEL : null },
    { notes: NOTES_LABEL, perfect: PERFECT_LABEL, undo: null },
    { notes: NOTES_SHORT, perfect: PERFECT_SHORT, undo: null },
  ]

  for (const each of tries) {
    if (columns - width([each.notes, each.perfect, each.undo]) - 1 >= need) {
      return each
    }
  }

  return { notes: NOTES_SHORT, perfect: PERFECT_SHORT, undo: null }
}

const PHASE_WORDS: Record<DemoRefinePhase, { glyph: string; text: string; tone: Tone }> = {
  collecting: { glyph: '○', text: 'Waiting for your notes', tone: { color: 'suggestion' } },
  applying: { glyph: '◉', text: 'Making the changes', tone: { color: 'claude', bold: true } },
  applied: { glyph: '●', text: 'Changes made', tone: { color: 'success' } },
}

/** The Refine band's last line: what to do now, in plain words. */
export function refineHint(loop: Pick<DemoRefineLoop, 'phase'>, isWorking: boolean): string {
  if (isWorking) {
    return loop.phase === 'applied' ? 'Working on it.' : 'Working on your notes. The page reloads on the same screen when the changes are in.'
  }

  if (loop.phase === 'collecting') {
    return 'Click Feedback on the page to pin a note, or type it here. Then press Send my notes.'
  }

  return loop.phase === 'applying'
    ? 'Some changes are in. Press Send my notes to have the rest made.'
    : 'Look at the before and after. Perfect, carry on locks it in; new pins start another round.'
}

export type RefineLayout = { showStatus: boolean; showStrip: boolean; showHint: boolean }

/** Which of the Refine band's rows fit: the title always, then the status, the strip and the hint, the hint going first. */
export function refineLayout(maxRows: number): RefineLayout {
  const rows = Math.max(1, maxRows)

  return { showStatus: rows >= 2, showStrip: rows >= 3, showHint: rows >= 4 }
}

/**
 * The Refine band (DESIGN.md 17.2), drawn instead of the progress band while
 * a loop is open: the piece under review and its round, open pins and the
 * changes this round, a one-row strip of the whole demo, and the three
 * verdicts as buttons.
 */
function refineBand(kit: Kit, project: DemoProject, loop: DemoRefineLoop, input: BandInput, actions: BandActions): RenderElement {
  const { Box, Text, Button } = kit
  const { columns, isWorking } = input
  const name = `${loop.label} review`
  const round = `Round ${loop.round}`
  const titleWidth = 2 + name.length + SEPARATOR.length + round.length
  const buttons = refineButtons(loop, columns, isWorking, titleWidth)
  const rows = refineLayout(input.maxRows)
  // The strip on one row (a bar per stage), with the done count and the countdown when they fit.
  const strip = bandLayout(project, columns, 3, input.today)
  const phase = PHASE_WORDS[loop.phase]
  const { open, done } = loop.pins
  const changes = loop.phase === 'applied' ? loop.changes.length : null

  return (
    <Box flexDirection="column" width={columns}>
      <Box flexDirection="row" justifyContent="space-between" columnGap={1}>
        <Box flexShrink={1}>
          <Text wrap="truncate-end">
            <Text color={BRAND}>◆ </Text>
            <Text bold>{name}</Text>
            <Text dimColor>{SEPARATOR}</Text>
            <Text color="claude" bold>{round}</Text>
            <Text dimColor>{`${SEPARATOR}${project.customer}`}</Text>
          </Text>
        </Box>
        <Box flexDirection="row" columnGap={1} flexShrink={0}>
          {isWorking ? <Text dimColor>working</Text> : null}
          {buttons.notes !== null ? <Button key="refine-notes" variant="primary" label={buttons.notes} onPress={actions.notes} /> : null}
          {buttons.perfect !== null ? <Button key="refine-perfect" label={buttons.perfect} onPress={actions.perfect} /> : null}
          {buttons.undo !== null ? <Button key="refine-undo" label={buttons.undo} onPress={actions.undo} /> : null}
        </Box>
      </Box>
      {rows.showStatus ? (
        <Box>
          <Text wrap="truncate-end">
            <Text {...phase.tone}>{`${phase.glyph} ${phase.text}`}</Text>
            <Text dimColor>{SEPARATOR}</Text>
            <Text {...(open > 0 ? { color: 'claude', bold: true as const } : { dimColor: true as const })}>
              {open > 0 ? plural(open, 'open pin') : 'no open pins'}
            </Text>
            {done > 0 ? <Text dimColor>{`, ${done} done`}</Text> : null}
            {changes !== null ? <Text dimColor>{SEPARATOR}</Text> : null}
            {changes !== null ? <Text bold>{`${plural(changes, 'change')} this round`}</Text> : null}
          </Text>
        </Box>
      ) : null}
      {rows.showStrip ? stripView(kit, project, { ...strip, tier: strip.tier === 'full' ? 'focus' : strip.tier }) : null}
      {rows.showHint ? (
        <Box>
          <Text dimColor wrap="truncate-end">{refineHint(loop, isWorking)}</Text>
        </Box>
      ) : null}
    </Box>
  )
}

function onboardingBand(kit: Kit, folder: DemoFolderKind, columns: number, actions: BandActions): RenderElement {
  const { Box, Text, Button } = kit
  const line =
    folder === 'inputs'
      ? "I can see the customer's files here. Turn them into a demo?"
      : 'This folder is empty. Set up a customer demo here?'

  return (
    <Box flexDirection="row" justifyContent="space-between" columnGap={1} width={columns}>
      <Box flexShrink={1}>
        <Text wrap="truncate-end">
          <Text color={BRAND}>◆ </Text>
          <Text bold>New demo</Text>
          <Text dimColor>{`  ${line}`}</Text>
        </Text>
      </Box>
      <Box flexDirection="row" columnGap={1} flexShrink={0}>
        <Button key="start" variant="primary" label="Start a new demo" onPress={actions.start} />
        {columns >= 40 ? <Button key="hide" label="Not now" onPress={actions.hide} /> : null}
      </Box>
    </Box>
  )
}

/** A folder path as typed: quotes and outer spaces gone, everything else kept (backslashes included). */
export function cleanPath(value: unknown): string {
  if (typeof value !== 'string') {
    return ''
  }

  return value.replace(CONTROL, ' ').trim().replace(/^["']+|["']+$/g, '').trim().slice(0, 500)
}

export type PaneActions = {
  text: (field: TextField) => (value: string) => void
  enter: (field: TextField) => (value: string) => void
  pick: (field: PickField) => (value: string) => void
  toggle: (field: Toggle) => () => void
  /** Check this section: save the answers and ask Claude to check and research it. */
  check: () => void
  /** Approve this section and show the next (or the review after the fourth). */
  approve: () => void
  /** Back to the section before, to change an answer. */
  back: () => void
  /** From the review: open a section to change it; Continue comes back. */
  goto: (step: number) => void
  create: () => void
  close: () => void
}

const FIELD_LABELS: Record<TextField, { label: string; placeholder: string }> = {
  customer: { label: 'Company', placeholder: 'e.g. Northwind Logistics' },
  project: { label: 'Project', placeholder: 'e.g. Dispatch Modernisation' },
  appName: { label: 'App name', placeholder: 'what the prototype is called' },
  website: { label: 'Website', placeholder: 'e.g. northwind.com.au' },
  audience: { label: 'Also in the room', placeholder: 'roles, e.g. ops leads, IT manager' },
  personName: { label: 'Presenting to', placeholder: 'their name, e.g. Alex Morgan' },
  personRole: { label: 'Their position', placeholder: 'e.g. Chief Operating Officer' },
  demoDate: { label: 'Demo date', placeholder: 'e.g. 20 October' },
  existingSystem: { label: 'Adds to', placeholder: 'what they already have' },
  inputsFrom: { label: 'Their files', placeholder: 'paste a folder or a zip, e.g. C:\\Clients\\Northwind' },
  need: { label: 'What they need', placeholder: 'even something vague, e.g. faster price gathering' },
  notes: { label: 'Notes', placeholder: 'anything else you heard' },
}

/** The pane's text fields in the order they are drawn, for Enter to move through within a section. */
const PANE_ORDER: readonly string[] = ['customer', 'website', 'need', 'existingSystem', 'personName', 'personRole', 'audience', 'demoDate', 'inputsFrom', 'notes']

const CHIP_WORDS: Partial<Record<PickField, Record<string, string>>> = {
  companySize: { '1-50': '<50', '51-250': '50–250', '251-1000': '250–1k', '1001-5000': '1k–5k', '5000+': '5k+' },
  users: { staff: 'Staff', customers: 'Customers', both: 'Both', partners: 'Partners' },
  projectType: { 'new-build': 'New build', modernisation: 'Modernise', extension: 'Extend' },
}

/** One short line under each section's title. */
const SECTION_SAYS: Record<string, string> = {
  about: 'Only * is required. Leave the rest, I look it up.',
  need: 'What to build, and anything they sent. All optional.',
  room: 'Who you present to. Optional; names stay private.',
  files: 'Anything else you heard. Optional, no check needed.',
}

/** The one field the pane must have; everything else is optional. */
const REQUIRED: ReadonlySet<string> = new Set(['customer'])

/**
 * The New demo pane (v1.6): a slim sidebar. One section at a time under a
 * four-segment progress bar, labels over fields, one main button. Checked
 * sections show a one-line verdict; the review is one line per section with
 * Edit beside it.
 */
function onboardingPane(kit: FormKit, form: DemoForm, wizard: DemoWizard, columns: number, _today: string, actions: PaneActions): RenderElement {
  const { Box, Text, Button, Input, Select } = kit
  const width = Math.max(30, columns)
  const inner = Math.max(26, width - 2)
  const twoUp = inner >= 56
  const half = Math.floor((inner - 2) / 2)
  const step = Math.min(Math.max(0, wizard.step), REVIEW_STEP)
  const spec = SECTIONS[step]
  const check = spec === undefined ? null : wizard.sections[spec.id]
  const isFound = (key: string): boolean => form.researched[key] !== undefined

  const label = (text: string, key: string, hint?: string): RenderElement => (
    <Text wrap="truncate-end">
      <Text bold>{text}</Text>
      {REQUIRED.has(key) ? <Text color={BRAND} bold>{' *'}</Text> : null}
      {isFound(key) ? <Text color={BRAND}>{'  ✦ found'}</Text> : hint !== undefined && inner >= 40 ? <Text dimColor>{`  ${hint}`}</Text> : null}
    </Text>
  )
  const field = (key: TextField, opts: { autoFocus?: boolean; rows?: number; hint?: string } = {}): RenderElement => (
    <Box key={`f-${key}`} flexDirection="column">
      {label(FIELD_LABELS[key].label, key, opts.hint)}
      <Input
        key={key}
        placeholder={FIELD_LABELS[key].placeholder}
        value={form[key]}
        {...(opts.rows !== undefined && opts.rows > 1 && { rows: opts.rows })}
        {...(opts.autoFocus === true && { autoFocus: true as const })}
        onInput={actions.text(key)}
        onSubmit={actions.enter(key)}
      />
    </Box>
  )
  const dropdown = (key: PickField, name: string, options: ReadonlyArray<{ value: string; label: string }>): RenderElement => (
    <Box key={`f-${key}`} flexDirection="column">
      {label(name, key)}
      <Select key={key} value={form[key]} options={options.map(o => ({ value: o.value, label: o.label }))} onSelect={actions.pick(key)} />
    </Box>
  )
  // Chips: one pressed at a time, pressed again to go back to "not sure".
  const chips = (key: PickField, name: string, hint?: string): RenderElement => (
    <Box key={`f-${key}`} flexDirection="column">
      {label(name, key, hint)}
      <Box flexDirection="row" flexWrap="wrap" columnGap={1} rowGap={0}>
        {Object.entries(CHIP_WORDS[key] ?? {}).map(([value, word]) => {
          const on = form[key] === value

          return (
            <Button
              key={`${key}-${value}`}
              label={on ? `✓ ${word}` : word}
              {...(on && { variant: 'primary' as const })}
              onPress={() => actions.pick(key)(on ? (key === 'projectType' ? 'unsure' : '') : value)}
            />
          )
        })}
      </Box>
    </Box>
  )
  const pair = (left: RenderElement, right: RenderElement): RenderElement =>
    twoUp ? (
      <Box flexDirection="row" columnGap={2}>
        <Box width={half}>{left}</Box>
        <Box width={half}>{right}</Box>
      </Box>
    ) : (
      <Box flexDirection="column" rowGap={1}>
        {left}
        {right}
      </Box>
    )

  // Four segments: done green, the one showing in the brand colour, the rest quiet.
  const segment = Math.max(3, Math.floor((inner - 3) / 4))
  const progress = (
    <Box key="progress" flexDirection="row" columnGap={1}>
      {SECTIONS.map((item, index) => {
        const done = wizard.sections[item.id].phase === 'approved'
        const here = index === step

        return (
          <Text key={`seg-${item.id}`} {...(here ? { color: BRAND, bold: true as const } : done ? { color: 'success' } : { dimColor: true as const })}>
            {(here || done ? '━' : '─').repeat(segment)}
          </Text>
        )
      })}
    </Box>
  )

  const body = (id: string): RenderElement[] => {
    switch (id) {
      case 'about':
        return [pair(field('customer', { autoFocus: true }), field('website')), chips('companySize', 'Size', 'staff')]
      case 'need':
        return [
          field('need', { rows: 2, autoFocus: true }),
          pair(dropdown('driver', 'Why now', DRIVERS), dropdown('engagement', 'Platform', ENGAGEMENTS)),
          chips('projectType', 'Starting point'),
          ...(form.projectType === 'extension' ? [field('existingSystem')] : []),
          chips('users', 'Used by'),
          <Box key="files" flexDirection="column">
            {field('inputsFrom', { hint: 'copied, never changed' })}
            {(form.inputsSeen ?? '') !== '' ? (
              <Text wrap="truncate-end" {...(form.inputsSeen === 'not found' ? { color: 'warning' } : { dimColor: true as const })}>
                {form.inputsSeen === 'not found' ? '  Not found. Check the path.' : `  Seen: ${form.inputsSeen}`}
              </Text>
            ) : null}
          </Box>,
        ]
      case 'room':
        return [pair(field('personName', { autoFocus: true }), field('personRole')), pair(field('audience', { hint: 'roles' }), field('demoDate'))]
      default:
        return [field('notes', { rows: 4, autoFocus: true })]
    }
  }

  // The check in one or two lines: the verdict, then what research filled in.
  const verdict = (state: DemoSectionCheck): RenderElement | null => {
    if (state.phase === 'checking') {
      return <Text key="verdict" color={BRAND}>◌ Checking. Read along in the chat.</Text>
    }

    if (state.phase === 'editing' || state.status === null) {
      return null
    }

    const filled = state.found.map(item => FOUNDABLE[item.field] ?? item.field)

    return (
      <Box key="verdict" flexDirection="column">
        {state.status === 'ok' ? (
          <Text color="success" bold>✓ Looks right</Text>
        ) : (
          <Text color="warning" bold wrap="wrap">{`! ${state.say[0] ?? 'Worth a look before you approve'}`}</Text>
        )}
        {filled.length > 0 ? <Text dimColor wrap="truncate-end">{`  Filled in: ${filled.join(', ')}`}</Text> : null}
      </Box>
    )
  }

  // The review: one line per section, what research found marked, Edit beside it.
  const summaryOf = (fields: readonly string[]): string =>
    fields
      .filter(key => !isBlank(form, key) && key !== 'personName')
      .map(key => {
        const raw = (form as unknown as Record<string, unknown>)[key]

        return `${shownValue(key, cleanText(typeof raw === 'string' ? raw : '', 40))}${isFound(key) ? ' ✦' : ''}`
      })
      .join(' · ') || 'I work it out'
  const review = SECTIONS.map((item, index) => (
    <Box key={`rv-${item.id}`} flexDirection="row" columnGap={1} alignItems="center">
      <Box width={Math.min(16, Math.floor(inner / 3))}>
        <Text bold wrap="truncate-end">{item.title}</Text>
      </Box>
      <Box flexGrow={1}>
        <Text dimColor wrap="truncate-end">{summaryOf(item.fields)}</Text>
      </Box>
      <Button key={`edit-${item.id}`} plain label="Edit" onPress={() => actions.goto(index)} />
    </Box>
  ))

  const back = step > 0 ? <Button key="back" plain dimColor label="←" onPress={actions.back} /> : null
  const main = (): RenderElement => {
    if (spec === undefined || check === null) {
      return <Button key="create" variant="primary" label="Build my demo  →" onPress={actions.create} />
    }

    // Notes need no check: straight on to the review.
    if (spec.id === 'files') {
      return <Button key="approve" variant="primary" label="Continue  →" onPress={actions.approve} />
    }

    if (check.phase === 'checked' || check.phase === 'approved') {
      return (
        <Box flexDirection="row" columnGap={2} alignItems="center">
          <Button key="approve" variant="primary" label={check.phase === 'approved' ? 'Continue  →' : 'Approve  →'} onPress={actions.approve} />
          <Button key="check" plain label="Check again" onPress={actions.check} />
        </Box>
      )
    }

    return (
      <Button
        key="check"
        {...(check.phase === 'editing' && { variant: 'primary' as const })}
        label={check.phase === 'checking' ? 'Check again' : 'Check  →'}
        onPress={actions.check}
      />
    )
  }

  return (
    <Box flexDirection="column" width={width} rowGap={1} paddingX={1}>
      <Box flexDirection="column" rowGap={0}>
        <Box flexDirection="row" justifyContent="space-between">
          <Box flexDirection="row" columnGap={1}>
            <Text color={BRAND}>◆</Text>
            <Text bold>New demo</Text>
          </Box>
          <Text dimColor>{spec === undefined ? 'Review' : `${step + 1} of 4`}</Text>
        </Box>
        {progress}
      </Box>

      <Box flexDirection="column" rowGap={0}>
        <Text bold color={BRAND}>{spec?.title ?? 'Ready to build'}</Text>
        <Text dimColor wrap="wrap">{spec === undefined ? 'One look, then build. ✦ marks what I found.' : SECTION_SAYS[spec.id]}</Text>
      </Box>

      <Box flexDirection="column" rowGap={spec === undefined ? 0 : 1}>{spec === undefined ? review : body(spec.id)}</Box>

      {check !== null ? verdict(check) : null}
      {form.error !== null ? <Text color="error" wrap="wrap">{form.error}</Text> : null}

      <Box flexDirection="row" columnGap={2} alignItems="center">
        {main()}
        {back}
        <Button key="close" role="dismiss" plain dimColor label="Not now" onPress={actions.close} />
      </Box>
      {spec === undefined ? <Text dimColor wrap="wrap">Then I research, and show you 3 designs before building the app.</Text> : null}
    </Box>
  )
}

function noFormPane(kit: Kit, close: () => void): RenderElement {
  const { Box, Text, Button } = kit

  return (
    <Box flexDirection="column">
      <Text bold>Start a new demo</Text>
      <Text wrap="wrap">
        This form needs Claude Code on your computer. You can also just tell me the customer and the project here and I will set it up.
      </Text>
      <Button key="close" role="dismiss" label="Close" onPress={close} />
    </Box>
  )
}

// ---------------------------------------------------- the research board pane

/** Draws a row of colour swatches at a width: a Raster on the terminal, an SVG elsewhere, coloured text as a last resort. */
export type SwatchDraw = (colours: readonly string[], width: number) => RenderElement

const LOOK_TONE: Record<BoardLook, Tone> = {
  running: { color: 'claude', bold: true },
  done: { color: 'success', bold: true },
  waiting: { dimColor: true },
  blocked: { color: 'warning', bold: true },
}

const LOOK_GLYPH: Record<BoardLook, string> = { running: '◉', done: '●', waiting: '○', blocked: '▲' }
const LENS_WORD: Record<DemoLensStatus, string> = { waiting: 'waiting', running: 'searching', done: 'done' }
const LENS_GLYPH: Record<DemoLensStatus, string> = { waiting: '○', running: '◉', done: '●' }

const LENS_TONE: Record<DemoLensStatus, Tone> = {
  waiting: { dimColor: true },
  running: { color: 'claude' },
  done: { color: 'success' },
}

/** `found`: room for what each lens found beside its status ("· 12 found"). */
export type LensLayout = { label: number; bar: number; count: number; found: boolean }

/**
 * The lens rows' columns at a width: the label, the bar, the count ("7/5"),
 * the status (up to "◌ not covered", 13 cells), then what it found.
 */
export function lensLayout(width: number): LensLayout {
  const label = width >= 72 ? 25 : width >= 56 ? 18 : 13
  const count = 5
  const found = width >= 64
  const bar = Math.max(4, Math.min(24, width - label - count - 13 - 3 - (found ? 11 : 0)))

  return { label, bar, count, found }
}

/** Cells of a lens bar filled: sources against the minimum, full once it is met, one cell for any start. */
export function barFill(sources: number, minimum: number, width: number): number {
  if (sources <= 0) {
    return 0
  }

  return minimum <= 0 ? width : Math.max(1, Math.round(Math.min(1, sources / minimum) * width))
}

const COUNTERS: ReadonlyArray<{ key: keyof DemoResearchCounts; one: string; many: string }> = [
  { key: 'sources', one: 'source', many: 'sources' },
  { key: 'facts', one: 'fact', many: 'facts' },
  { key: 'terms', one: 'term', many: 'terms' },
  { key: 'processes', one: 'process', many: 'processes' },
  { key: 'questions', one: 'question', many: 'questions' },
]

function boardHead(kit: Kit, title: string, aside: string, width: number): RenderElement {
  const { Box, Text } = kit

  return (
    <Box flexDirection="row" columnGap={2} marginTop={1}>
      <Box flexShrink={0}>
        <Text bold>{title}</Text>
      </Box>
      {aside !== '' && width >= 46 ? (
        <Box flexShrink={1}>
          <Text dimColor wrap="truncate-end">{aside}</Text>
        </Box>
      ) : null}
    </Box>
  )
}

function lensRow(kit: Kit, lens: DemoLens, layout: LensLayout, isSettled: boolean): RenderElement {
  const { Box, Text } = kit
  const spec = lensOf(lens.id)
  // Once the research stage is done, a lens still marked running has finished with it, and one
  // never started was not covered this time (web research off, say): neither is left "waiting".
  const status: DemoLensStatus = isSettled && lens.status === 'running' ? 'done' : lens.status
  const isUncovered = isSettled && status === 'waiting'
  const filled = barFill(lens.sources, lens.minimum, layout.bar)
  const word = isUncovered ? 'not covered' : lens.id === 'inputs' && status === 'running' ? 'reading' : LENS_WORD[status]
  const glyph = isUncovered ? '◌' : LENS_GLYPH[status]
  // What the lens found beside its sources, so a lens built from your files reads as the work it is.
  const found = lens.facts > 0 && layout.found ? `· ${lens.facts} found` : ''

  return (
    <Box flexDirection="row" columnGap={1}>
      <Box width={layout.label} flexShrink={0}>
        <Text wrap="truncate-end" {...(status === 'waiting' ? { dimColor: true as const } : {})}>{lens.label}</Text>
      </Box>
      <Box flexShrink={0}>
        <Text>
          <Text color={spec.color}>{'━'.repeat(filled)}</Text>
          <Text dimColor>{'─'.repeat(layout.bar - filled)}</Text>
        </Text>
      </Box>
      <Box width={layout.count} flexShrink={0}>
        <Text {...(lens.sources >= lens.minimum ? { bold: true as const } : { dimColor: true as const })}>
          {`${lens.sources}/${lens.minimum}`.padStart(layout.count)}
        </Text>
      </Box>
      <Box flexShrink={1}>
        <Text {...LENS_TONE[status]} wrap="truncate-end">{`${glyph} ${word}`}</Text>
      </Box>
      {found !== '' ? (
        <Box flexShrink={1}>
          <Text dimColor wrap="truncate-end">{found}</Text>
        </Box>
      ) : null}
    </Box>
  )
}

/**
 * One finding as a compact card: its kind's glyph and word, the title, the lens
 * tag, then one line of detail. A source is one line (its site after the
 * title), so the facts, words and processes carry the eye.
 */
function findingCard(kit: Kit, finding: DemoFinding, width: number): RenderElement {
  const { Box, Text } = kit
  const spec = lensOf(finding.lens)
  const glyph = KIND_GLYPH[finding.kind] ?? '•'
  const word = KIND_WORD[finding.kind] ?? `${finding.kind.charAt(0).toUpperCase()}${finding.kind.slice(1)}`
  // A colour is shown as a chip of itself with ink that reads on it, so near black and near white show on any theme.
  const hex = finding.kind === 'colour' ? hexIn(`${finding.title} ${finding.detail}`) : null
  const isSource = finding.kind === 'source'
  const doubt = finding.confidence === 'low' ? 'unconfirmed' : ''
  const second = isSource ? doubt : [finding.detail, doubt].filter(part => part !== '').join('  ·  ')
  const site = isSource && finding.detail !== '' ? hostOf(finding.detail) : ''

  return (
    <Box flexDirection="column">
      <Box flexDirection="row" justifyContent="space-between" columnGap={2}>
        <Box flexShrink={1}>
          <Text wrap="truncate-end">
            <Text color={spec.color}>{`${glyph} `}</Text>
            <Text dimColor>{`${word}  `}</Text>
            {hex !== null ? (
              <Text backgroundColor={hex} color={inkOn(hex)} {...(finding.isNew ? { bold: true as const } : {})}>{` ${finding.title} `}</Text>
            ) : (
              <Text {...(finding.isNew ? { bold: true as const } : {})}>{finding.title}</Text>
            )}
            {site !== '' ? <Text dimColor>{`  ·  ${site}`}</Text> : null}
          </Text>
        </Box>
        {width >= 44 ? (
          <Box flexShrink={0}>
            <Text color={spec.color}>{spec.tag}</Text>
          </Box>
        ) : null}
      </Box>
      {second !== '' ? (
        <Box paddingLeft={2}>
          <Text dimColor wrap="truncate-end">{second}</Text>
        </Box>
      ) : null}
    </Box>
  )
}

function themeView(kit: Kit, theme: DemoTheme): RenderElement {
  const { Box, Text } = kit
  const lenses = theme.lenses.map(lensOf)
  const backing = [lenses.map(lens => lens.tag).join(', '), theme.sources > 0 ? plural(theme.sources, 'source') : '']
    .filter(part => part !== '')
    .join('  ·  ')

  return (
    <Box flexDirection="column">
      <Box>
        <Text wrap="truncate-end">
          <Text color="suggestion">{`${INSIGHT_GLYPH} `}</Text>
          <Text bold>{theme.title}</Text>
        </Text>
      </Box>
      {theme.detail !== '' ? (
        <Box paddingLeft={2}>
          <Text wrap="wrap">{theme.detail}</Text>
        </Box>
      ) : null}
      {backing !== '' ? (
        <Box paddingLeft={2}>
          <Text wrap="truncate-end">
            {lenses.map(lens => (
              <Text color={lens.color}>●</Text>
            ))}
            <Text dimColor>{` ${backing}`}</Text>
          </Text>
        </Box>
      ) : null}
    </Box>
  )
}

/** The lenses to draw before any research: the contract's nine, none started. */
const PLANNED_LENSES: readonly DemoLens[] = LENSES.map(spec => ({
  id: spec.id,
  label: spec.label,
  sources: 0,
  minimum: spec.minimum,
  facts: 0,
  status: 'waiting',
}))

/** The Research board: the state, live counters, per-lens progress, the newest findings, themes and colours. */
export function researchPane(kit: Kit, swatches: SwatchDraw, project: DemoProject | null, research: DemoResearch | null, columns: number): RenderElement {
  const { Box, Text } = kit
  const width = Math.max(30, columns)
  const state = boardState(project, research)
  const isSettled = statusOf(project, 'research') === 'done'
  const layout = lensLayout(width)
  const counts = research?.counts ?? EMPTY_COUNTS
  const updated = /T(\d{2}:\d{2})/.exec(research?.updatedAt ?? '')?.[1]
  const latest = (research?.latest ?? []).slice(0, width >= 60 ? 8 : 6)
  const themes = (research?.themes ?? []).slice(0, width >= 60 ? 5 : 3)
  const palette = research?.palette ?? []
  const footer =
    research === null
      ? state.look === 'running'
        ? 'Each lens adds what it finds here as it goes: sources, facts, words and processes.'
        : 'When research starts, each lens reports here as it goes: sources, facts, words and processes.'
      : isSettled
        ? 'All of this feeds the Instant Expert, the plan and the prototype. /demo-builder research brings this board back.'
        : 'Updates as each lens reports. Close it any time; /demo-builder research brings it back.'

  return (
    <Box flexDirection="column" width={width}>
      <Box flexDirection="row" justifyContent="space-between" columnGap={2}>
        <Box flexShrink={0}>
          <Text>
            <Text color={BRAND}>◆ </Text>
            <Text bold>{RESEARCH_TITLE}</Text>
          </Text>
        </Box>
        {project !== null && width >= 48 ? (
          <Box flexShrink={1}>
            <Text dimColor wrap="truncate-end">{project.customer}</Text>
          </Box>
        ) : null}
      </Box>
      <Box>
        <Text wrap="truncate-end">
          <Text {...LOOK_TONE[state.look]}>{`${LOOK_GLYPH[state.look]} ${state.text}`}</Text>
          {state.aside !== '' ? <Text dimColor>{`  ·  ${state.aside}`}</Text> : null}
          {updated !== undefined && width >= 64 ? <Text dimColor>{`  ·  updated ${updated}`}</Text> : null}
        </Text>
      </Box>

      <Box flexDirection="row" flexWrap="wrap" columnGap={3} marginTop={1}>
        {COUNTERS.map(counter => {
          const n = counts[counter.key]

          return (
            <Text>
              <Text bold {...(n === 0 ? { dimColor: true as const } : {})}>{String(n)}</Text>
              <Text dimColor>{` ${n === 1 ? counter.one : counter.many}`}</Text>
            </Text>
          )
        })}
      </Box>

      {boardHead(kit, 'Lenses', 'sources found against the minimum for each', width)}
      {(research?.lenses ?? PLANNED_LENSES).map(lens => lensRow(kit, lens, layout, isSettled))}

      {latest.length > 0 ? boardHead(kit, 'Newest findings', 'newest first; just arrived in bold', width) : null}
      {latest.length > 0 ? (
        <Box flexDirection="column">
          {latest.map(finding => findingCard(kit, finding, width))}
        </Box>
      ) : null}

      {themes.length > 0 ? boardHead(kit, 'Emerging themes', 'what the lenses agree on', width) : null}
      {themes.length > 0 ? (
        <Box flexDirection="column" rowGap={1}>
          {themes.map(theme => themeView(kit, theme))}
        </Box>
      ) : null}

      {palette.length > 0 ? boardHead(kit, 'Colours seen', 'from their public brand; contrast is checked next', width) : null}
      {palette.length > 0 ? swatches(palette, width) : null}

      <Box marginTop={1}>
        <Text dimColor wrap="wrap">{footer}</Text>
      </Box>
    </Box>
  )
}

/** Terminal swatches: one Raster per row of chips, each chip its hex on the colour. */
function rasterSwatches(Raster: Elements['terminal']['Raster'], kit: Kit): SwatchDraw {
  const { Box } = kit

  return (colours, width) => {
    const perRow = Math.max(1, Math.floor((width + 1) / (SWATCH_COLUMNS + 1)))
    const rows: RenderElement[] = []

    for (let at = 0; at < colours.length; at += perRow) {
      const grid = swatchCells(colours.slice(at, at + perRow))

      rows.push(<Raster key={`palette-${at / perRow}`} columns={grid.columns} rows={grid.rows} cells={grid.cells} />)
    }

    return <Box flexDirection="column">{rows}</Box>
  }
}

/** Desktop (and every surface with vectors) swatches: one SVG of rounded chips. */
function svgSwatches(Svg: Elements['desktop']['Svg'], kit: Kit): SwatchDraw {
  const { Box } = kit

  return (colours, width) => {
    const perRow = Math.max(2, Math.min(PALETTE_MAX, Math.floor((width * 7.5) / 100)))
    const svg = paletteSvg(colours, perRow)

    return (
      <Box>
        <Svg source={svg.source} alt={`Colours seen: ${colours.join(', ')}`} />
      </Box>
    )
  }
}

/** Swatches as coloured text, where a surface draws neither. */
function textSwatches(kit: Kit): SwatchDraw {
  const { Box, Text } = kit

  return colours => (
    <Box flexDirection="row" flexWrap="wrap" columnGap={1}>
      {colours.map(hex => (
        <Text backgroundColor={hex} color={inkOn(hex)}>{` ${hex} `}</Text>
      ))}
    </Box>
  )
}

/**
 * The swatch drawer for the surface: a Raster on the terminal, an SVG on the
 * remote surfaces. Chosen by the surface, not by the table, because a table
 * completes the elements a surface lacks as empty fragments.
 */
export function swatchesFor(table: Elements[keyof Elements], surface: string): SwatchDraw {
  const kit: Kit = { Box: table.Box, Text: table.Text, Button: table.Button }

  if (surface === 'terminal' && 'Raster' in table) {
    return rasterSwatches(table.Raster, kit)
  }

  return surface !== 'terminal' && 'Svg' in table ? svgSwatches(table.Svg, kit) : textSwatches(kit)
}

// ------------------------------------------------------------ engine work
//
// Every function handed `$` is declared here at the top of the file, so the
// engine reads what the module calls off its source. The module's own
// variables below start over on a hot reload; session.start sets them again.

let sessionCwd = ''
let onboarding = 'auto'
let refreshing: Promise<void> = Promise.resolve()
/** The insight clock, running only while the band has insights to turn; a reload drops it and the next read starts another. */
let insightClock: Timer | null = null

/** When a refresh looks at the board files: always, or (`auto`) only while research runs or the board is open. */
type BoardCheck = 'always' | 'auto'

async function cwdOf($: Dollar): Promise<string> {
  if (sessionCwd === '') {
    sessionCwd = await $.session.cwd()
  }

  return sessionCwd
}

/** Today's local date for the countdown and the date field. */
async function todayNow($: Dollar): Promise<string> {
  const now = await $.clock.now().catch(() => Date.now())

  return todayOf(now, -new Date(now).getTimezoneOffset())
}

/** Whether the Demo Studio page exists; the band offers Open studio only then. */
async function noteStudio($: Dollar, cwd: string, isProject: boolean): Promise<void> {
  const exists = isProject && (await $.fs.exists(studioPathOf(cwd)).catch(() => false))

  if ((await read($, studioAtom)) !== exists) {
    await update($, studioAtom, () => exists)
  }
}

/**
 * Reads 01_Research/board.json, and board.jsonl when it is newer or alone,
 * whenever either file changed; keeps what the board last showed while a file
 * is unreadable (a line or a collation half written).
 */
async function refreshBoard($: Dollar, cwd: string): Promise<void> {
  const [boardStat, linesStat] = await Promise.all([
    $.fs.stat(boardPathOf(cwd)).catch(() => null),
    $.fs.stat(linesPathOf(cwd)).catch(() => null),
  ])
  const board = boardStat !== null && boardStat.kind === 'file' ? boardStat : null
  const lines = linesStat !== null && linesStat.kind === 'file' ? linesStat : null
  const before = await read($, researchAtom)

  if (board === null && lines === null) {
    if (before !== null) {
      await update($, researchAtom, () => null)
    }

    return
  }

  const stamp = `${board?.mtimeMs ?? 0}:${board?.size ?? 0}:${lines?.mtimeMs ?? 0}:${lines?.size ?? 0}`

  if (before !== null && before.stamp === stamp) {
    return
  }

  let collated: unknown = null

  if (board !== null) {
    try {
      collated = JSON.parse(await $.fs.read(boardPathOf(cwd)))
    } catch {
      collated = null // read again at the next change; the lines stand in meanwhile
    }
  }

  const wantsLines = lines !== null && (collated === null || board === null || lines.mtimeMs > board.mtimeMs)
  const text = wantsLines ? await $.fs.read(linesPathOf(cwd)).catch(() => null) : null
  const found = text === null ? null : parseBoardLines(text)

  if (collated === null && (found === null || found.length === 0)) {
    return
  }

  const next = collateBoard(collated, found, before?.latest[0]?.ts ?? '', stamp)

  await update($, researchAtom, () => next)
}

/** The insight clock's tick: the band's line moves on, unless nothing is in hand or the person is typing. */
async function turnInsight($: Dollar): Promise<void> {
  if ((await read($, modeAtom)) !== 'project') {
    return
  }

  const research = await read($, researchAtom)

  if (insightFor(await read($, projectAtom), research, 0) === null || (research?.insights.length ?? 0) < 2) {
    return
  }

  const box = await $.prompt.read().catch(() => ({ text: '', cursor: 0 }))

  if (box.text.trim() !== '') {
    return // the person is typing: the line holds still under their eyes
  }

  await update($, insightAtAtom, at => at + 1)
}

/**
 * Runs the insight clock only while the band has insights to turn (a stage in
 * hand, two or more insights) and stops it otherwise, so a quiet session or a
 * folder that is not a demo pays nothing. Each tick checks again for itself.
 */
async function syncInsightClock($: Dollar): Promise<void> {
  const research = await read($, researchAtom)
  const wants = insightFor(await read($, projectAtom), research, 0) !== null && (research?.insights.length ?? 0) > 1

  if (wants && insightClock === null) {
    try {
      insightClock = $.clock.every(INSIGHT_MS, () => void turnInsight($).catch(() => undefined))
    } catch {
      insightClock = null // no clock in this session: the line shows its first insight and stays
    }
  } else if (!wants && insightClock !== null) {
    insightClock.cancel()
    insightClock = null
  }
}

async function openResearchPane($: Dollar): Promise<{ isPlaced: boolean; reason: string }> {
  // Docked, 78 columns gives every lens a long bar and room for what it found; inline, 26 rows shows the lenses whole.
  const result = await $.ui.open({ id: RESEARCH_PANE_ID, title: RESEARCH_TITLE, rows: 26, columns: 78 })
  const isPlaced = result === undefined || result.isPlaced
  await update($, researchOpenAtom, () => isPlaced)

  return { isPlaced, reason: result !== undefined && !result.isPlaced ? result.reason : '' }
}

/** The board, asked for (the band's button, /demo-builder research): read the files first, then open at any width. */
async function showResearch($: Dollar): Promise<{ isPlaced: boolean; reason: string }> {
  await refreshBoard($, await cwdOf($)).catch(() => undefined)

  return openResearchPane($)
}

/**
 * Once per session, when research starts (or is found running), the board is
 * offered unasked. The engine seats an unasked pane only on a wide terminal;
 * where it would wait undrawn it is closed again, so it never springs up later
 * by itself. The band's button and /demo-builder research always work.
 */
async function offerResearch($: Dollar, project: DemoProject): Promise<void> {
  if (!isResearching(project) || (await read($, researchOfferedAtom)) || (await read($, researchOpenAtom))) {
    return
  }

  await update($, researchOfferedAtom, () => true)
  const opened = await openResearchPane($)

  if (!opened.isPlaced) {
    await $.ui.close({ id: RESEARCH_PANE_ID }).catch(() => undefined)
    await update($, researchOpenAtom, () => false)
  }
}

/**
 * Reads .demo-builder/refine.jsonl whenever it changed (one stat otherwise);
 * keeps what the band last showed while the file is unreadable. Returns the
 * refine state before and after, so a loop being approved can be toasted.
 */
async function refreshRefine($: Dollar, cwd: string): Promise<{ before: DemoRefine | null; after: DemoRefine | null }> {
  const path = refinePathOf(cwd)
  const stat = await $.fs.stat(path).catch(() => null)
  const before = await read($, refineAtom)

  if (stat === null || stat.kind !== 'file') {
    if (before !== null) {
      await update($, refineAtom, () => null)
    }

    return { before, after: null }
  }

  const stamp = `${stat.mtimeMs}:${stat.size}`

  if (before !== null && before.stamp === stamp) {
    return { before, after: before }
  }

  const text = await $.fs.read(path).catch(() => null)

  if (text === null) {
    return { before, after: before }
  }

  const after = readRefine(text, stamp)
  await update($, refineAtom, () => after)

  return { before, after }
}

/** Reads project.json when it changed; switches the band to progress and toasts finished stages. */
async function refreshNow($: Dollar, canToast: boolean, boardCheck: BoardCheck): Promise<void> {
  const cwd = await cwdOf($)
  const path = projectPathOf(cwd)
  const stat = await $.fs.stat(path).catch(() => null)
  const isProject = stat !== null && stat.kind === 'file'

  await noteStudio($, cwd, isProject)

  if (!isProject) {
    if ((await read($, modeAtom)) === 'project') {
      await update($, projectAtom, () => null)
      await update($, modeAtom, () => 'none')
      $.ui.status(undefined)
      await syncInsightClock($)
    }

    return
  }

  const before = await read($, projectAtom)

  // The board first, so a toast for research finishing can quote what it found.
  const checksBoard = boardCheck === 'always' || isResearching(before) || (await read($, researchOpenAtom))

  if (checksBoard) {
    await refreshBoard($, cwd).catch(() => undefined)
  }

  // The refine log: one stat, read only when it changed. A loop opening or moving on retitles the status line.
  const refine = await refreshRefine($, cwd).catch(() => null)
  const loopChanged = refine !== null && refine.before?.stamp !== refine.after?.stamp

  if (before !== null && before.mtimeMs === stat.mtimeMs) {
    if (loopChanged) {
      $.ui.status(statusLine(before, refine.after?.open ?? null))
      const passed = canToast ? approvalToast(refine.before, refine.after, before) : null

      if (passed !== null) {
        $.ui.toast(passed, { timeoutMs: 7000 })
      }
    }

    await syncInsightClock($)
    await offerResearch($, before)

    return
  }

  let raw: unknown

  try {
    raw = JSON.parse(await $.fs.read(path))
  } catch {
    return // dcstate writes atomically; an unreadable file keeps what the band last showed
  }

  const after = summarise(raw, stat.mtimeMs)

  if (after === null) {
    return
  }

  await update($, projectAtom, () => after)

  if ((await read($, modeAtom)) !== 'project') {
    await update($, modeAtom, () => 'project')

    if (await read($, paneOpenAtom)) {
      await closePane($)
    }
  }

  $.ui.status(statusLine(after, refine?.after?.open ?? null))

  if (!checksBoard && isResearching(after)) {
    await refreshBoard($, cwd).catch(() => undefined) // research has just started: look for its first findings
  }

  // Research finishing quotes what the board found; any other stage quotes its note; a checkpoint passing says where it carries on.
  const toast = canToast
    ? (researchDoneToast(before, after, await read($, researchAtom)) ??
      doneToast(before, after) ??
      (refine === null || !loopChanged ? null : approvalToast(refine.before, refine.after, after)))
    : null

  if (toast !== null) {
    $.ui.toast(toast, { timeoutMs: 7000 })
  }

  await syncInsightClock($)
  await offerResearch($, after)
}

/** One read at a time, in order: a call while one runs goes next, so no change (or its toast) is missed. */
function refresh($: Dollar, canToast: boolean, boardCheck: BoardCheck = 'auto'): Promise<void> {
  refreshing = refreshing.then(() => refreshNow($, canToast, boardCheck)).catch(() => undefined)

  return refreshing
}

async function openPane($: Dollar): Promise<{ isPlaced: boolean; reason: string }> {
  const result = await $.ui.open({ id: PANE_ID, title: 'New demo', focus: true, rows: 34, columns: 62 })
  const isPlaced = result === undefined || result.isPlaced
  await update($, paneOpenAtom, () => isPlaced)

  return { isPlaced, reason: result !== undefined && !result.isPlaced ? result.reason : '' }
}

async function closePane($: Dollar): Promise<void> {
  await $.ui.close({ id: PANE_ID }).catch(() => undefined)
}

/** Submits one of the mod's prompts as the person's words, what to do in a note only the model reads. */
async function submit($: Dollar, text: string): Promise<void> {
  // The engine runs no plugin's hooks for its own prompt, so the mod's buttons end a pause here.
  await notePrompt($, text)

  const found = noteFor(text, (await read($, refineAtom))?.open ?? null)
  let said = text

  if (found !== null) {
    const appended = await $.session
      .append({ message: { type: 'user', content: [{ type: 'text', text: found.note }] } })
      .catch(() => ({ deny: 'the note could not be added' }))

    if (appended.deny !== undefined) {
      said = `${text} (${found.fallback})`
    }
  }

  await $.prompt.submit({ text: said, asUser: true }).catch(() => {
    $.ui.toast(`I could not start that. Type "${text.charAt(0).toLowerCase()}${text.slice(1)}" instead.`, { timeoutMs: 8000 })
  })
}

/** Merges what was typed (draft) into the drawn form, applies `change`, and returns the result. */
async function settleForm($: Dollar, change: (form: DemoForm) => DemoForm): Promise<DemoForm> {
  const draft = await read($, draftAtom)

  return update($, formAtom, form => change({ ...form, ...draft }))
}

async function typeInto($: Dollar, field: TextField, value: string): Promise<void> {
  await update($, draftAtom, draft => ({ ...draft, [field]: value }))
}

/** Enter in a field: keep it, tidy a date into DD Month YYYY, and move on (a date that does not read stays put). */
async function enterInto($: Dollar, field: TextField, value: string): Promise<void> {
  await typeInto($, field, value)

  if (field === 'inputsFrom') {
    await settleForm($, form => ({ ...form, inputsFrom: value, error: null }))
    await lookAtInputs($)
    await $.ui.focus({ requestId: PANE_ID, key: 'check' }).catch(() => undefined)

    return
  }

  if (field === 'demoDate') {
    const date = parseDemoDate(value)

    if (date === null) {
      await settleForm($, form => ({ ...form, demoDate: value }))

      return
    }

    const shown = date === '' ? '' : longDate(date)
    await typeInto($, field, shown)
    await settleForm($, form => ({ ...form, demoDate: shown, error: null }))
  } else {
    await settleForm($, form => ({ ...form, [field]: value, error: null }))
  }

  // Enter moves down the section's text fields in the order they are drawn; the last one lands on its main button.
  const wizard = await read($, wizardAtom)
  const section = SECTIONS[wizard.step]
  const after = PANE_ORDER.slice(PANE_ORDER.indexOf(field) + 1).find(key => section?.fields.includes(key) === true)
  const phase = section === undefined ? 'editing' : wizard.sections[section.id].phase
  const next = after ?? (section === undefined ? 'create' : phase === 'checked' || phase === 'approved' ? 'approve' : 'check')
  await $.ui.focus({ requestId: PANE_ID, key: next }).catch(() => undefined)
}

async function pick($: Dollar, field: PickField, value: string): Promise<void> {
  if (field === 'projectType' && isProjectChoice(value)) {
    await settleForm($, form => ({ ...form, projectType: value, error: null }))

    if (value === 'extension') {
      // The field appears with this pick: the cursor goes straight to it.
      await $.ui.focus({ requestId: PANE_ID, key: 'existingSystem' }).catch(() => undefined)
    }
  } else if (field === 'engagement' && isEngagementChoice(value)) {
    await settleForm($, form => ({ ...form, engagement: value, error: null }))
  } else if (field === 'driver' && isOption(DRIVERS, value)) {
    await settleForm($, form => ({ ...form, driver: value, error: null }))
  } else if (field === 'companySize' && isOption(COMPANY_SIZES, value)) {
    await settleForm($, form => ({ ...form, companySize: value, error: null }))
  } else if (field === 'users' && isOption(USER_GROUPS, value)) {
    await settleForm($, form => ({ ...form, users: value, error: null }))
  } else if (field === 'releaseModel' && (value === 'single' || value === 'phased')) {
    await settleForm($, form => ({ ...form, releaseModel: value as DemoReleaseModel, error: null }))
  }
}

async function flip($: Dollar, field: Toggle): Promise<void> {
  await settleForm($, form => ({ ...form, [field]: !form[field] }))
}


// ------------------------------------------------ the step-by-step form at work

/** The ISO time now, local, for the files the pane writes. */
async function stampNow($: Dollar): Promise<string> {
  const now = await $.clock.now().catch(() => Date.now())

  return isoLocal(now, -new Date(now).getTimezoneOffset())
}

/** Saves every answer for Claude: at each Check (with the section asked) and each Approve. */
async function saveAnswers($: Dollar, form: DemoForm, wizard: DemoWizard, asked: DemoSectionId | null, request: string | null): Promise<boolean> {
  const data = answersFile(form, wizard, asked, request, await stampNow($))

  try {
    await $.fs.write(answersPathOf(await cwdOf($)), `${JSON.stringify(data, null, 2)}\n`)

    return true
  } catch {
    return false
  }
}

/** Looks at the folder or file in Their files and notes what it holds ("2 zip files, 3 documents"). */
async function lookAtInputs($: Dollar): Promise<void> {
  const path = cleanPath((await settleForm($, current => current)).inputsFrom)
  let seen = ''

  if (path !== '') {
    const stat = await $.fs.stat(path).catch(() => null)

    if (stat === null) {
      seen = 'not found'
    } else if (stat.kind === 'file') {
      seen = describeInputs([{ name: path.split(/[\\/]/).pop() ?? path, kind: 'file' }])
    } else {
      seen = describeInputs((await $.fs.list(path).catch(() => [])) as ReadonlyArray<{ name: string; kind: string }>)
    }
  }

  await update($, formAtom, current => ({ ...current, inputsSeen: seen }))
}

/** Check this section: a quick look at what only the pane can tell, then save and ask Claude. */
async function checkSection($: Dollar): Promise<void> {
  const form = await settleForm($, current => ({ ...current, error: null }))
  const wizard = await read($, wizardAtom)
  const section = SECTIONS[wizard.step]

  if (section === undefined) {
    return
  }

  const problem = sectionProblem(form, section.id, await todayNow($))

  if (problem !== null) {
    await update($, formAtom, current => ({ ...current, error: problem }))

    return
  }

  if (section.id === 'need') {
    await lookAtInputs($) // what their files are goes to Claude with the answers
  }

  const request = `${section.id}-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 6)}`
  const next = await update($, wizardAtom, current => ({
    ...current,
    sections: { ...current.sections, [section.id]: { phase: 'checking', request, status: null, say: [], found: [] } },
  }))

  if (!(await saveAnswers($, form, next, section.id, request))) {
    await update($, wizardAtom, () => wizard)
    await update($, formAtom, current => ({ ...current, error: 'I could not save your answers in this folder. Check it is not read-only, then try again.' }))

    return
  }

  await submit($, checkPrompt(section.id))
}

/** Approve: the section is done and the next one shows (after the fourth, the review and Build). */
async function approveSection($: Dollar): Promise<void> {
  const form = await settleForm($, current => ({ ...current, error: null }))
  const wizard = await read($, wizardAtom)
  const section = SECTIONS[wizard.step]

  if (section === undefined) {
    return
  }

  const state = wizard.sections[section.id]

  if (section.id !== 'files' && state.phase !== 'checked' && state.phase !== 'approved') {
    return // nothing to approve until the check is back (notes need none)
  }

  const next = await update($, wizardAtom, current => {
    const sections = { ...current.sections, [section.id]: { ...current.sections[section.id], phase: 'approved' as const } }

    return { ...current, step: nextStep(sections, current.step), sections }
  })

  await saveAnswers($, form, next, null, null)
  await $.ui.focus({ requestId: PANE_ID, key: firstKeyOf(next.step) }).catch(() => undefined)
}

/** Back: the section before shows again, as it was left; approving it again carries on. */
async function backSection($: Dollar): Promise<void> {
  await settleForm($, current => ({ ...current, error: null }))
  const next = await update($, wizardAtom, current => ({ ...current, step: Math.max(0, current.step - 1) }))
  await $.ui.focus({ requestId: PANE_ID, key: firstKeyOf(next.step) }).catch(() => undefined)
}

/** Edit from the review: that section shows again. */
async function gotoSection($: Dollar, step: number): Promise<void> {
  await settleForm($, current => ({ ...current, error: null }))
  const next = await update($, wizardAtom, current => ({ ...current, step: Math.min(Math.max(0, step), REVIEW_STEP) }))
  await $.ui.focus({ requestId: PANE_ID, key: firstKeyOf(next.step) }).catch(() => undefined)
}

/**
 * Reads .demo-builder/onboarding/review.json when it changed: a check for the
 * newest press shows under its section and fills the blank fields with what
 * research found; an approval made in the chat moves the pane on.
 */
async function refreshOnboarding($: Dollar): Promise<void> {
  const path = reviewPathOf(await cwdOf($))
  const stat = await $.fs.stat(path).catch(() => null)

  if (stat === null || stat.kind !== 'file') {
    return
  }

  const stamp = `${stat.mtimeMs}:${stat.size}`
  const wizard = await read($, wizardAtom)

  if (wizard.reviewStamp === stamp) {
    return
  }

  let raw: unknown

  try {
    raw = JSON.parse(await $.fs.read(path))
  } catch {
    return // onboard.py writes atomically; read again at the next change
  }

  const merged = mergeReview(wizard, readReview(raw), stamp)
  await update($, wizardAtom, () => merged.wizard)

  if (merged.found.length > 0) {
    const form = await settleForm($, current => current)
    const filled = applyFound(form, merged.found)

    if (filled.filled.length > 0) {
      await update($, formAtom, () => filled.form)
      // The typed copy follows, so the next redraw keeps what research filled in.
      await update($, draftAtom, draft => {
        const out: Record<string, unknown> = { ...draft }

        for (const key of filled.filled) {
          if (key in out) {
            out[key] = (filled.form as unknown as Record<string, unknown>)[key]
          }
        }

        return out as typeof draft
      })
    }
  }

  if (merged.advanced) {
    await saveAnswers($, await settleForm($, current => current), merged.wizard, null, null)
    await $.ui.focus({ requestId: PANE_ID, key: firstKeyOf(merged.wizard.step) }).catch(() => undefined)
  }
}

/**
 * A new session in a folder where the pane was part filled: the answers and
 * the approved sections come back from answers.json, so nothing is asked twice.
 */
async function restoreOnboarding($: Dollar): Promise<void> {
  if (JSON.stringify(await read($, formAtom)) !== JSON.stringify(EMPTY_FORM)) {
    return // this session already has answers (a hot reload): keep them
  }

  const raw = await $.fs
    .read(answersPathOf(await cwdOf($)))
    .then(text => JSON.parse(text) as unknown)
    .catch(() => null)

  if (!isRecord(raw) || !isRecord(raw.answers)) {
    return
  }

  const answers = raw.answers
  const form: Record<string, unknown> = { ...EMPTY_FORM }

  for (const spec of SECTIONS) {
    for (const key of spec.fields) {
      const value = answers[key]

      if (typeof value !== 'string') {
        continue
      }

      if (key === 'projectType') {
        form[key] = isProjectChoice(value) ? value : 'unsure'
      } else if (key === 'engagement') {
        form[key] = isEngagementChoice(value) ? value : 'unsure'
      } else {
        form[key] = value
      }
    }
  }

  if (isRecord(raw.researched)) {
    form.researched = Object.fromEntries(Object.entries(raw.researched).filter(([, why]) => typeof why === 'string'))
  }

  const approved = Array.isArray(raw.approved) ? raw.approved.filter(isSectionId) : []
  const sections = { ...EMPTY_WIZARD.sections }

  for (const id of approved) {
    sections[id] = { ...EMPTY_CHECK, phase: 'approved' }
  }

  const step = SECTIONS.findIndex(spec => !approved.includes(spec.id))

  await update($, formAtom, () => form as unknown as DemoForm)
  await update($, wizardAtom, () => ({ step: step === -1 ? REVIEW_STEP : step, sections, reviewStamp: '' }))
}

/** Create: validate, claim once, write project.json, close, toast, then start the build. */
async function create($: Dollar): Promise<void> {
  const form = await settleForm($, current => current)
  const problem = problemWith(form, await todayNow($))

  if (problem !== null) {
    await update($, formAtom, () => ({ ...form, error: problem }))

    return
  }

  // One create per session: a second press, a double click or a reloaded copy finds the claim taken.
  const token = `${Date.now()}-${Math.random().toString(36).slice(2)}`
  const won = await update($, claimAtom, claim => claim ?? token)

  if (won !== token) {
    $.ui.toast('Your demo project is already being set up.')

    return
  }

  const path = projectPathOf(await cwdOf($))

  if (await $.fs.exists(path)) {
    await refresh($, false)
    await closePane($)
    $.ui.toast('This folder already has a demo project. Press Continue to carry on with it.', { timeoutMs: 8000 })

    return
  }

  const now = await $.clock.now()
  const data = buildProject(form, now, -new Date(now).getTimezoneOffset())

  try {
    await $.fs.write(path, `${JSON.stringify(data, null, 2)}\n`)
  } catch {
    await update($, claimAtom, () => null)
    await update($, formAtom, () => ({ ...form, error: 'I could not save the project in this folder. Check it is not read-only, then try again.' }))

    return
  }

  await update($, formAtom, () => ({ ...form, error: null }))
  await refresh($, false)
  await closePane($)
  $.ui.toast(`Building the ${String(data.customer)} demo now.`, { timeoutMs: 6000 })
  await submit($, createPrompt(String(data.customer), String(data.project)))
}

async function createSafely($: Dollar): Promise<void> {
  try {
    await create($)
  } catch {
    await update($, claimAtom, () => null)
    $.ui.toast('Something went wrong creating the project. Please try again.', { timeoutMs: 8000 })
  }
}

async function startFromBand($: Dollar): Promise<void> {
  const opened = await openPane($)

  if (!opened.isPlaced) {
    $.ui.toast(`The panel could not be shown: ${opened.reason}`, { timeoutMs: 8000 })
  }
}

function paneActionsOf($: Dollar): PaneActions {
  return {
    text: field => value => void typeInto($, field, value),
    enter: field => value => void enterInto($, field, value),
    pick: field => value => void pick($, field, value),
    toggle: field => () => void flip($, field),
    check: () => void checkSection($).catch(() => undefined),
    approve: () => void approveSection($).catch(() => undefined),
    back: () => void backSection($).catch(() => undefined),
    goto: step => void gotoSection($, step).catch(() => undefined),
    create: () => void createSafely($),
    close: () => void closePane($),
  }
}

function bandActionsOf($: Dollar): BandActions {
  return {
    go: () => void submit($, CONTINUE_PROMPT),
    status: () => void submit($, STATUS_PROMPT),
    studio: () => void submit($, STUDIO_PROMPT),
    research: () => void researchFromBand($).catch(() => undefined),
    start: () => void startFromBand($).catch(() => undefined),
    hide: () => void update($, bandHiddenAtom, () => true),
    notes: () => void submit($, NOTES_PROMPT),
    perfect: () => void submit($, PERFECT_PROMPT),
    undo: () => void submit($, UNDO_PROMPT),
    pause: () => void pauseFromBand($).catch(() => undefined),
  }
}

/**
 * Pause: pressed once. The band says it is pausing (the button gives way to
 * the words, so there is nothing to press twice), then the prompt goes with a
 * note for build-demo. The note reaches the running turn; the visible words
 * run once it is idle.
 */
async function pauseFromBand($: Dollar): Promise<void> {
  const project = await read($, projectAtom)
  const stage = project?.current ?? null

  if (stage === null || (await read($, pauseAtom)) === stage) {
    return
  }

  await update($, pauseAtom, () => stage)
  await submit($, PAUSE_PROMPT)
}

/** Any prompt but the pause itself (Continue, say, or the person's own words) ends the pause. */
async function notePrompt($: Dollar, text: string): Promise<void> {
  if (!text.startsWith(PAUSE_PROMPT) && (await read($, pauseAtom)) !== null) {
    await update($, pauseAtom, () => null)
  }
}

async function researchFromBand($: Dollar): Promise<void> {
  const opened = await showResearch($)

  if (!opened.isPlaced) {
    $.ui.toast(`The research board could not be shown: ${opened.reason}`, { timeoutMs: 8000 })
  }
}

/** What session.start decides for the folder: progress, the onboarding offer, or nothing. */
async function startSession($: Dollar, cwd: string): Promise<void> {
  sessionCwd = cwd

  // Immediate, so /demo-builder research opens the board while the research turn is still running.
  await $.command
    .register({
      name: 'demo-builder',
      description: 'Open the Demo Builder: fill in what you know, press Build, get the whole presales pack',
      argumentHint: '[research]',
      immediate: true,
    })
    .catch(() => undefined)
  // The short name people type: /demo opens the same panel.
  await $.command
    .register({ name: 'demo', description: 'New demo: four quick sections, checked as you go', argumentHint: '[research]', immediate: true })
    .catch(() => undefined)

  if (await $.fs.exists(projectPathOf(cwd)).catch(() => false)) {
    await update($, folderAtom, () => 'project')
    await refresh($, false, 'always')

    // A reload finds the same file and skips the read; the status line is set again either way.
    const project = await read($, projectAtom)
    $.ui.status(project === null ? undefined : statusLine(project, (await read($, refineAtom))?.open ?? null))

    return
  }

  const entries = await $.fs.list(cwd).catch(() => null)
  const folder: DemoFolderKind = entries === null ? 'other' : classifyFolder(entries)
  const mode: DemoMode = (folder === 'empty' || folder === 'inputs') && onboarding !== 'off' ? 'onboarding' : 'none'

  await update($, folderAtom, () => folder)
  await update($, modeAtom, () => mode)
  $.ui.status(undefined)

  // A pane part filled in an earlier session comes back where it was left.
  if (mode === 'onboarding') {
    await restoreOnboarding($).catch(() => undefined)
    await refreshOnboarding($).catch(() => undefined)
  }

  // Offered unasked once per session: a hot reload, or a pane the person closed, never brings it back.
  if (mode === 'onboarding' && onboarding === 'auto' && !(await read($, paneOfferedAtom))) {
    await update($, paneOfferedAtom, () => true)
    await openPane($).catch(() => undefined)
  }
}

/** /demo-builder research: the Research board, opened at any width because the person asked. */
async function runResearchCommand($: Dollar): Promise<string> {
  await refresh($, false, 'always')

  const project = await read($, projectAtom)

  if ((await read($, modeAtom)) !== 'project' || project === null) {
    return 'There is no demo project in this folder yet, so there is no research to show. Type /demo-builder to start one.'
  }

  const opened = await showResearch($)

  if (!opened.isPlaced) {
    return `The research board could not be shown: ${opened.reason}`
  }

  const research = await read($, researchAtom)
  const stage = stageOf(project, 'research')?.status

  if (research === null) {
    return stage === 'doing'
      ? 'The research board is open. The first findings appear as each lens reports.'
      : 'The research board is open. Research has not started yet; the board fills in once it does.'
  }

  const { sources, facts, terms } = research.counts
  const found = `${plural(sources, 'source')}, ${plural(facts, 'fact')} and ${plural(terms, 'term')}`

  return stage === 'done' ? `The research board is open: ${found} in all.` : `The research board is open: ${found} so far, updating as each lens reports.`
}

/** /demo-builder: where the demo is up to, or the onboarding pane in a folder with no project; /demo-builder research opens the board. */
async function runDemoCommand($: Dollar, args = ''): Promise<string> {
  if (/^research\b/i.test(args.trim())) {
    return runResearchCommand($)
  }

  await refresh($, false)
  await update($, bandHiddenAtom, () => false)

  const project = await read($, projectAtom)

  if ((await read($, modeAtom)) === 'project' && project !== null) {
    const current = stageOf(project, project.current)
    const where =
      current === undefined
        ? 'Every stage is done and the demo is ready to hand over.'
        : `Now at ${current.label}, stage ${project.position} of ${project.total}, with ${project.done} done.`
    const left = countdown(project.demoDate, await todayNow($), true)
    const when = left === null ? '' : ` ${left.text}.`
    const studio = (await read($, studioAtom)) ? ' Open studio shows everything made so far.' : ''
    const board = hasResearchStage(project) ? ' /demo-builder research shows the research board.' : ''
    const loop = (await read($, refineAtom))?.open ?? null

    if (loop !== null) {
      const undo = loop.canUndo ? `, or ${UNDO_LABEL} to put round ${loop.round} back` : ''

      return (
        `${project.customer}, ${project.project}. ${where}${when} The ${loop.label} review is open, round ${loop.round}. ` +
        `Press ${NOTES_LABEL} above the prompt once your notes are in, ${PERFECT_LABEL} when it is right${undo}.${studio}${board}`
      )
    }

    return `${project.customer}, ${project.project}. ${where}${when} Press Continue above the prompt, or say "continue building my demo".${studio}${board}`
  }

  if ((await read($, modeAtom)) === 'none') {
    await update($, modeAtom, () => 'onboarding')
  }

  const opened = await openPane($)

  return opened.isPlaced
    ? 'New demo is open beside the chat: four short sections, each checked before the next.'
    : `The new demo panel could not be shown: ${opened.reason}`
}

async function afterTurn($: Dollar): Promise<void> {
  if ((await read($, modeAtom)) === 'onboarding') {
    await refreshOnboarding($).catch(() => undefined) // a section check written this turn
  }

  if ((await read($, modeAtom)) !== 'none' || (await read($, folderAtom)) !== 'other') {
    await refresh($, true, 'always')

    return
  }

  // A code folder: one cheap look, in case the new-demo skill made a project here this turn.
  const stat = await $.fs.stat(projectPathOf(await cwdOf($))).catch(() => null)

  if (stat !== null) {
    await refresh($, true, 'always')
  }
}

/** After a call that may have written: the board is read when the call touched 01_Research, or while research runs. */
async function afterTool($: Dollar, touchesBoard: boolean): Promise<void> {
  if ((await read($, modeAtom)) === 'onboarding') {
    await refreshOnboarding($).catch(() => undefined) // onboard.py has just recorded a check or an approval
  }

  if ((await read($, modeAtom)) !== 'none') {
    await refresh($, true, touchesBoard ? 'always' : 'auto')
  }
}

async function markPaneClosed($: Dollar, id: string): Promise<void> {
  if (id === RESEARCH_PANE_ID) {
    await update($, researchOpenAtom, () => false)
  } else {
    await update($, paneOpenAtom, () => false)
  }
}

async function drawBand($: Dollar, kit: Kit, input: Pick<BandInput, 'columns' | 'maxRows' | 'isWorking'>): Promise<RenderElement | null> {
  const mode = await read($, modeAtom)

  if (mode === 'project') {
    const project = await read($, projectAtom)

    if (project === null) {
      return null
    }

    const refine = await read($, refineAtom)

    // A refine loop open: the Refine band, with its verdicts, in place of the progress band.
    if (refine !== null && refine.open !== null) {
      const looking: BandInput = { ...input, hasStudio: false, today: await todayNow($) }

      return refineBand(kit, project, refine.open, looking, bandActionsOf($))
    }

    const research = await read($, researchAtom)
    // After a checkpoint passed, the pipeline carries on by itself while the turn works (DESIGN.md 17.3).
    const carryOn = input.isWorking ? carryingOnTo(project, refine?.approved ?? null) : null
    const full: BandInput = {
      ...input,
      hasStudio: await read($, studioAtom),
      today: await todayNow($),
      hasResearch: hasResearchStage(project) && !(await read($, researchOpenAtom)),
      insight: insightFor(project, research, await read($, insightAtAtom)),
      pause: pauseLook(project, input.isWorking, await read($, pauseAtom)),
      carryOn,
    }

    return projectBand(kit, project, full, bandActionsOf($), carryOn === null ? '' : (refine?.approved?.label ?? ''))
  }

  if (mode === 'onboarding') {
    const isQuiet = (await read($, bandHiddenAtom)) || (await read($, paneOpenAtom)) || onboarding === 'off'

    return isQuiet ? null : onboardingBand(kit, await read($, folderAtom), input.columns, bandActionsOf($))
  }

  return null
}

async function drawPane($: Dollar, table: Elements[keyof Elements], surface: string, columns: number): Promise<RenderElement> {
  const form = await read($, formAtom)
  const actions = paneActionsOf($)

  // The mobile app draws no fields yet (its table completes Input and Select as empty fragments).
  if (surface === 'mobile' || !('Input' in table) || !('Select' in table)) {
    return noFormPane({ Box: table.Box, Text: table.Text, Button: table.Button }, actions.close)
  }

  const kit: FormKit = { Box: table.Box, Text: table.Text, Button: table.Button, Input: table.Input, Select: table.Select }

  return onboardingPane(kit, form, await read($, wizardAtom), columns, await todayNow($), actions)
}

async function drawResearch($: Dollar, table: Elements[keyof Elements], surface: string, columns: number): Promise<RenderElement> {
  const kit: Kit = { Box: table.Box, Text: table.Text, Button: table.Button }

  return researchPane(kit, swatchesFor(table, surface), await read($, projectAtom), await read($, researchAtom), columns)
}

// ---------------------------------------------------------------- register

export const register: Register = (on, options) => {
  onboarding = String(options.onboarding ?? 'auto')

  on('session.start', async ($, e, next) => {
    await startSession($, e.cwd)

    return next(e)
  })

  on('command.run', { command: 'demo-builder' }, async ($, e) => ({ text: await runDemoCommand($, e.args) }))
  on('command.run', { command: 'demo' }, async ($, e) => ({ text: await runDemoCommand($, e.args) }))

  on('ui.close', async ($, e, next) => {
    const result = await next(e)

    if ((e.id === PANE_ID || e.id === RESEARCH_PANE_ID) && result.deny === undefined) {
      await markPaneClosed($, e.id)
    }

    return result
  }).catch(($, e, next) => next(e))

  on('turn.complete', async ($, e, next) => {
    const result = await next(e)
    await afterTurn($).catch(() => undefined)

    return result
  })

  // A prompt other than the pause itself (Continue, a refine verdict, the person's own words) ends a pause.
  on('prompt.submit', async ($, e, next) => {
    await notePrompt($, e.text).catch(() => undefined)

    return next(e)
  }).catch(($, e, next) => next(e))

  // After a call that may have written (Bash running dc.py or build_studio.py, a Write or Edit
  // under .demo-builder, a finding appended to 01_Research/board.jsonl, board.py collating,
  // refine_log.py moving a refine loop on), compare the files' times with the last read:
  // cheap, and silent when nothing changed.
  on('tool.call', async ($, e, next) => {
    const result = await next(e)

    if (result.isReadOnly !== true && result.deny === undefined) {
      await afterTool($, touchesResearch(e as unknown as Record<string, unknown>)).catch(() => undefined)
    }

    return result
  }).catch(($, e, next) => next(e))

  on('ui.render', { component: 'AbovePrompt' }, async ($, e, next) => {
    if (e.props.hasSurvey) {
      return next(e)
    }

    const { Box, Text, Button } = $.ui.resolve(e)
    const tree = await drawBand($, { Box, Text, Button }, {
      columns: Math.max(20, Math.floor(e.props.bodyColumns)),
      maxRows: Math.floor(e.props.maxRows),
      isWorking: e.props.isWorking,
    })

    return tree ?? next(e)
  })

  on('ui.render', { component: 'Pane', requestId: PANE_ID }, async ($, e) =>
    drawPane($, $.ui.resolve(e), e.surface, Math.floor(e.props.bodyColumns) - 1),
  )

  on('ui.render', { component: 'Pane', requestId: RESEARCH_PANE_ID }, async ($, e) =>
    drawResearch($, $.ui.resolve(e), e.surface, Math.floor(e.props.bodyColumns) - 1),
  )
}
