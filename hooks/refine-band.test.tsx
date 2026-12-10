/**
 * claude plugin test: round 6 on the terminal and desktop surfaces. The Refine
 * band while a refine loop is open (DESIGN.md 17.2), read from
 * .demo-builder/refine.jsonl by refine_log.py's own rule; the band's Pause and
 * "Carrying on to <next stage>" for the self-driving pipeline (17.3); the
 * onboarding pane's third project type and the engagement type (18), with its
 * chip on the band. The world beneath the plugin is answered from memory by the
 * test's own hooks; every name in it is fictional.
 */
import { describe, expect, mock, test } from 'claude-code/testing'
import type { On } from 'claude-code'

import {
  ENGAGEMENTS,
  NOTES_PROMPT,
  PANE_ID,
  PAUSE_PROMPT,
  PERFECT_PROMPT,
  PROJECT_TYPES,
  STAGES,
  UNDO_PROMPT,
  approvalToast,
  bandLayout,
  buildProject,
  carryingOnTo,
  engagementChip,
  engagementOf,
  noteFor,
  parseRefineLog,
  pauseLook,
  problemWith,
  readRefine,
  refineButtons,
  refineHint,
  refineLayout,
  refineLoops,
  refineStatus,
  statusLine,
  summarise,
  titleParts,
  EMPTY_FORM,
} from './register.tsx'

const PLUGIN = 'demo-builder'
const CWD = 'C:/demos/harbourline'
const PROJECT_PATH = `${CWD}/.demo-builder/project.json`
const REFINE_PATH = `${CWD}/.demo-builder/refine.jsonl`
const SURFACES = ['terminal', 'desktop'] as const
const NOW = Date.UTC(2026, 9, 12, 2, 0, 0)
const EM = String.fromCharCode(0x2014)
const EN = String.fromCharCode(0x2013)
const STAGE_ORDER = STAGES.map(stage => stage.id)

/** A query's `text` matches within a Text and its children; this pins one Text's own words exactly. */
const exact = (text: string): RegExp => new RegExp(`^${text.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}$`)

// ------------------------------------------------------------- the refine log

/**
 * .demo-builder/refine.jsonl exactly as templates/refine/refine_log.py wrote it
 * through one real loop (open, pins, snapshot, round, next, pins, snapshot,
 * round, undo, approve on the prototype; open and close on the blueprint; open
 * on the plan and on the research, then approve the research). The tool only
 * appends, so each step's log is the first n lines.
 */
const LOG_LINES = [
  '{"ts": "2026-10-09T10:29:52+10:00", "event": "open", "stage": "prototype", "round": 1, "notes": [], "changes": [], "pins": {"open": 0, "done": 0}, "approved": false, "artefact": "Harbourline Freight Dispatch Hub - Prototype.html", "loop": "loop20261009T102952"}',
  '{"ts": "2026-10-09T10:29:52+10:00", "event": "pins", "stage": "prototype", "round": 1, "notes": [], "changes": [], "pins": {"open": 3, "done": 0}, "approved": false}',
  '{"ts": "2026-10-09T10:29:53+10:00", "event": "snapshot", "stage": "prototype", "round": 1, "notes": [], "changes": [], "pins": {"open": 0, "done": 0}, "approved": false, "files": []}',
  '{"ts": "2026-10-09T10:29:54+10:00", "event": "round", "stage": "prototype", "round": 1, "notes": ["Make the board title bigger"], "changes": ["Board title is larger", "Driver chips show the depot", "Job cards wrap long addresses"], "pins": {"open": 0, "done": 3}, "approved": false}',
  '{"ts": "2026-10-09T10:29:54+10:00", "event": "next", "stage": "prototype", "round": 2, "notes": [], "changes": [], "pins": {"open": 0, "done": 3}, "approved": false}',
  '{"ts": "2026-10-09T10:29:55+10:00", "event": "pins", "stage": "prototype", "round": 2, "notes": [], "changes": [], "pins": {"open": 2, "done": 3}, "approved": false}',
  '{"ts": "2026-10-09T10:29:56+10:00", "event": "snapshot", "stage": "prototype", "round": 2, "notes": [], "changes": [], "pins": {"open": 0, "done": 0}, "approved": false, "files": []}',
  '{"ts": "2026-10-09T10:29:56+10:00", "event": "round", "stage": "prototype", "round": 2, "notes": ["Amber for late jobs"], "changes": ["Late jobs are amber"], "pins": {"open": 2, "done": 3}, "approved": false}',
  '{"ts": "2026-10-09T10:29:57+10:00", "event": "undo", "stage": "prototype", "round": 2, "notes": [], "changes": [], "pins": {"open": 2, "done": 3}, "approved": false}',
  '{"ts": "2026-10-09T10:29:57+10:00", "event": "approved", "stage": "prototype", "round": 3, "notes": [], "changes": [], "pins": {"open": 2, "done": 3}, "approved": true}',
  '{"ts": "2026-10-09T10:29:58+10:00", "event": "open", "stage": "blueprint", "round": 1, "notes": [], "changes": [], "pins": {"open": 0, "done": 0}, "approved": false, "loop": "loop20261009T102958"}',
  '{"ts": "2026-10-09T10:29:59+10:00", "event": "closed", "stage": "blueprint", "round": 1, "notes": [], "changes": [], "pins": {"open": 0, "done": 0}, "approved": false}',
  '{"ts": "2026-10-09T10:30:00+10:00", "event": "open", "stage": "plan", "round": 1, "notes": [], "changes": [], "pins": {"open": 0, "done": 0}, "approved": false, "loop": "loop20261009T103000"}',
  '{"ts": "2026-10-09T10:30:00+10:00", "event": "open", "stage": "research", "round": 1, "notes": [], "changes": [], "pins": {"open": 0, "done": 0}, "approved": false, "loop": "loop20261009T103000"}',
  '{"ts": "2026-10-09T10:30:01+10:00", "event": "approved", "stage": "research", "round": 1, "notes": [], "changes": [], "pins": {"open": 0, "done": 0}, "approved": true}',
]

const logOf = (lines: number): string => LOG_LINES.slice(0, lines).map(line => `${line}\n`).join('')

type Expected = Record<string, unknown>

const fresh = (stage: string, label: string): Expected => ({
  open: true, stage, label, round: 1, phase: 'collecting', roundsLogged: 0, undone: [], pins: { open: 0, done: 0 },
  changes: [], notes: [], canUndo: false, approved: false, ended: null,
})

/** What `refine_log.py status --json` printed after each step of that loop. */
const STATUS_AFTER: Array<[number, Expected]> = [
  [1, fresh('prototype', 'Prototype')],
  [2, { ...fresh('prototype', 'Prototype'), pins: { open: 3, done: 0 } }],
  [3, { ...fresh('prototype', 'Prototype'), phase: 'applying', pins: { open: 3, done: 0 }, canUndo: true }],
  [4, {
    ...fresh('prototype', 'Prototype'), phase: 'applied', roundsLogged: 1, pins: { open: 0, done: 3 }, canUndo: true,
    changes: ['Board title is larger', 'Driver chips show the depot', 'Job cards wrap long addresses'], notes: ['Make the board title bigger'],
  }],
  [5, { ...fresh('prototype', 'Prototype'), round: 2, roundsLogged: 1, pins: { open: 0, done: 3 }, canUndo: true }],
  [6, { ...fresh('prototype', 'Prototype'), round: 2, roundsLogged: 1, pins: { open: 2, done: 3 }, canUndo: true }],
  [7, { ...fresh('prototype', 'Prototype'), round: 2, phase: 'applying', roundsLogged: 1, pins: { open: 2, done: 3 }, canUndo: true }],
  [8, {
    ...fresh('prototype', 'Prototype'), round: 2, phase: 'applied', roundsLogged: 2, pins: { open: 2, done: 3 }, canUndo: true,
    changes: ['Late jobs are amber'], notes: ['Amber for late jobs'],
  }],
  [9, { ...fresh('prototype', 'Prototype'), round: 3, roundsLogged: 1, undone: [2], pins: { open: 2, done: 3 }, canUndo: true }],
  [10, { open: false }],
  [11, fresh('blueprint', 'Solution Blueprint')],
  [12, { open: false }],
  [13, fresh('plan', 'Plan')],
  [14, fresh('research', 'Research')],
  [15, fresh('plan', 'Plan')],
]

// ---------------------------------------------------------------- projects

type StageValue = string | { status: string; note?: string }

function projectJson(stages: Record<string, StageValue>, extra: Record<string, unknown> = {}): string {
  return JSON.stringify({
    schema: 1,
    customer: 'Harbourline Freight',
    project: 'Dispatch Modernisation',
    appName: 'Dispatch Hub',
    demoDate: null,
    artefacts: { sizingWorkbook: false },
    stages: Object.fromEntries(Object.entries(stages).map(([id, value]) => [id, typeof value === 'string' ? { status: value } : value])),
    ...extra,
  })
}

const PLANNED: Record<string, StageValue> = { setup: 'done', intake: 'done', research: 'done', expert: 'done', plan: 'done' }
const BUILDING: Record<string, StageValue> = { ...PLANNED, prototype: { status: 'doing', note: 'Version 2 with the dispatch board' } }
const TESTING: Record<string, StageValue> = { ...PLANNED, prototype: { status: 'done', note: 'Approved after one round' }, verify: 'doing' }

const read = (stages: Record<string, StageValue>, extra: Record<string, unknown> = {}) => {
  const project = summarise(JSON.parse(projectJson(stages, extra)), 1)

  if (project === null) {
    throw new Error('summarise returned null')
  }

  return project
}

// ------------------------------------------------------------------ world

type World = {
  files: Map<string, { text: string; mtimeMs: number }>
  opened: string[]
  toasts: string[]
  status: Array<string | undefined>
  submitted: string[]
  notes: () => string[]
  tick: () => number
}

const norm = (path: string): string => path.replace(/\\/g, '/')

function world(on: On, files: Record<string, string>): World {
  let stamp = 1000
  const session = mock.session(on)
  const w: World = {
    files: new Map(Object.entries(files).map(([path, text]) => [norm(path), { text, mtimeMs: stamp }])),
    opened: [],
    toasts: [],
    status: [],
    submitted: [],
    notes: () => session.appended().map(row => JSON.stringify(row.message.content)),
    tick: () => (stamp += 10_000),
  }

  mock.clock(on, { now: NOW })
  on('session.start', (_$, e) => ({ cwd: e.cwd }))
  on('session.cwd', () => ({ value: CWD }))
  on('command.register', (_$, e) => ({ value: { command: e.name } }))
  on('fs.exists', (_$, e) => ({ value: w.files.has(norm(e.path)) }))
  on('fs.list', () => ({ value: [] }))
  on('fs.stat', (_$, e) => {
    const found = w.files.get(norm(e.path))

    return found === undefined
      ? { deny: `ENOENT: ${e.path}` }
      : { value: { kind: 'file' as const, size: found.text.length, mtimeMs: found.mtimeMs, isLink: false } }
  })
  on('fs.read', (_$, e) => {
    const found = w.files.get(norm(e.path))

    return found === undefined ? { deny: `ENOENT: ${e.path}` } : { value: found.text }
  })
  on('fs.write', (_$, e) => {
    w.files.set(norm(e.path), { text: e.text, mtimeMs: w.tick() })

    return { value: undefined }
  })
  on('ui.open', (_$, e) => {
    w.opened.push(e.id)

    return { value: { isPlaced: true as const } }
  })
  on('ui.close', () => ({ value: undefined }))
  on('ui.toast', (_$, e) => {
    w.toasts.push(e.text)

    return { value: undefined }
  })
  on('ui.status', (_$, e) => {
    w.status.push(e.text)

    return { value: undefined }
  })
  on('ui.focus', () => ({}))
  on('prompt.read', () => ({ value: { text: '', cursor: 0 } }))
  on('prompt.submit', (_$, e) => {
    w.submitted.push(e.text)

    return { text: e.text }
  })
  on('turn.complete', (_$, e) => ({ text: e.answer }))

  return w
}

/** What refine_log.py and dc.py write, by the command Claude runs. */
function tools(on: On, w: World, answers: ReadonlyArray<[RegExp, Record<string, string>]>): void {
  on('tool.call', (_$, e) => {
    const command = String((e as { command?: unknown }).command ?? '')

    for (const [pattern, writes] of answers) {
      if (pattern.test(command)) {
        for (const [path, text] of Object.entries(writes)) {
          w.files.set(norm(path), { text, mtimeMs: w.tick() })
        }
      }
    }

    return { result: { stdout: 'ok', stderr: '', interrupted: false } as never }
  })
}

const band = (columns: number, isWorking = false, maxRows = 12) => ({
  plugin: PLUGIN,
  component: 'AbovePrompt' as const,
  props: { hasSurvey: false, isWorking, maxRows, bodyColumns: columns, scroll: { offset: 0, bodyRows: maxRows }, view: {} },
})

const pane = (columns: number) => ({
  plugin: PLUGIN,
  component: 'Pane' as const,
  requestId: PANE_ID,
  props: { title: 'New demo', isFocused: true, bodyColumns: columns, placement: 'dock' as const, scroll: { offset: 0, bodyRows: 46 }, view: {} },
})

const keysOf = async (ui: { findAll: (query: { type: 'Button' }) => Promise<Array<{ key?: string }>> }): Promise<Array<string | undefined>> =>
  (await ui.findAll({ type: 'Button' })).map(button => button.key)

// ------------------------------------------------------- surfaces, end to end

for (const surface of SURFACES) {
  describe(`round 6 on the ${surface} surface`, () => {
    test('an open refine loop draws the Refine band: the piece, the round, open pins and the three verdicts', async ($, on) => {
      const w = world(on, { [PROJECT_PATH]: projectJson(BUILDING), [REFINE_PATH]: logOf(6) })

      await $.session.start({ cwd: CWD, surface, isInteractive: true })
      expect(w.status.at(-1)).toBe('Demo: Prototype review, round 2 (6/11)')

      const ui = await $.ui.mount({ ...band(140), surface })
      expect(await ui.find({ type: 'Text', text: 'Prototype review' })).toBeDefined()
      expect((await ui.find({ type: 'Text', text: exact('Round 2') }))?.props).toMatchObject({ color: 'claude', bold: true })
      expect(await ui.find({ type: 'Text', text: '○ Waiting for your notes' })).toBeDefined()
      expect((await ui.find({ type: 'Text', text: exact('2 open pins') }))?.props).toMatchObject({ color: 'claude', bold: true })
      expect(await ui.find({ type: 'Text', text: ', 3 done' })).toBeDefined()
      expect(await ui.find({ type: 'Text', text: /changes this round/ })).toBeUndefined() // only once a round is applied
      expect(await ui.find({ type: 'Text', text: 'Click Feedback on the page to pin a note, or type it here. Then press Send my notes.' })).toBeDefined()

      // The verdicts, Send my notes first and primary; the progress band's own buttons and Pause step aside.
      expect(await keysOf(ui)).toEqual(['refine-notes', 'refine-perfect', 'refine-undo'])
      expect((await ui.find({ type: 'Button', key: 'refine-notes' }))?.props).toMatchObject({ label: 'Send my notes', variant: 'primary' })
      expect((await ui.find({ type: 'Button', key: 'refine-perfect' }))?.props.label).toBe('Perfect, carry on')
      expect((await ui.find({ type: 'Button', key: 'refine-undo' }))?.props.label).toBe('Undo last round')

      // The demo's strip stays, on one row: a bar per stage and the done count.
      expect((await ui.findAll({ type: 'Text', text: /^[━─┄]+$/ })).map(bar => bar.text.length)).toEqual(Array(12).fill(3))
      expect(await ui.find({ type: 'Text', text: '5/11 done' })).toBeDefined()

      // Each verdict is a plain prompt with a note naming the refine skill and the checkpoint.
      await ui.press({ key: 'refine-notes' })
      expect(w.submitted.at(-1)).toBe(NOTES_PROMPT)
      expect(w.notes().at(-1)).toContain('pressed Send my notes')
      expect(w.notes().at(-1)).toContain('demo-builder:refine')
      expect(w.notes().at(-1)).toContain('args \\"prototype\\"')
      await ui.press({ key: 'refine-perfect' })
      expect(w.submitted.at(-1)).toBe(PERFECT_PROMPT)
      expect(w.notes().at(-1)).toContain('carry straight on to the next stage')
      await ui.press({ key: 'refine-undo' })
      expect(w.submitted.at(-1)).toBe(UNDO_PROMPT)
      expect(w.notes().at(-1)).toContain('round 2')
      expect(w.submitted).toEqual([NOTES_PROMPT, PERFECT_PROMPT, UNDO_PROMPT])

      // While a turn works on the notes there is nothing to press, and the line says what is happening.
      const working = await $.ui.mount({ ...band(140, true), surface })
      expect(await keysOf(working)).toEqual([])
      expect(await working.find({ type: 'Text', text: 'working' })).toBeDefined()
      expect(await working.find({ type: 'Text', text: /^Working on your notes\./ })).toBeDefined()

      // /demo-builder says the review is open and which buttons carry it on.
      const ran = await $.command.run({ command: 'demo-builder', args: '', origin: { kind: 'composer' }, presentation: { isFullscreen: true, columns: 160 } })
      expect(ran.text).toContain('The Prototype review is open, round 2.')
      expect(ran.text).toContain('Send my notes')
      expect(ran.text).toContain('Undo last round')
    })

    test('a round applied shows its changes, and a loop with nothing to undo offers no Undo', async ($, on) => {
      const w = world(on, { [PROJECT_PATH]: projectJson(BUILDING), [REFINE_PATH]: logOf(4) })

      await $.session.start({ cwd: CWD, surface, isInteractive: true })
      const ui = await $.ui.mount({ ...band(140), surface })
      expect((await ui.find({ type: 'Text', text: exact('● Changes made') }))?.props.color).toBe('success')
      expect((await ui.find({ type: 'Text', text: exact('3 changes this round') }))?.props.bold).toBe(true)
      expect((await ui.find({ type: 'Text', text: exact('no open pins') }))?.props.dimColor).toBe(true)
      expect(await ui.find({ type: 'Text', text: /^Look at the before and after\./ })).toBeDefined()

      // A loop just opened has no round to put back: Undo is not offered.
      w.files.set(REFINE_PATH, { text: logOf(2), mtimeMs: w.tick() })
      await $.turn.complete({ answer: '', durationMs: 5, isAborted: false, turnId: 't1', reason: 'answer' })
      expect(await keysOf(ui)).toEqual(['refine-notes', 'refine-perfect'])
      expect(await ui.find({ type: 'Text', text: '3 open pins' })).toBeDefined()

      // Narrow: Undo goes first, then the labels shorten; Send my notes stays the main action.
      w.files.set(REFINE_PATH, { text: logOf(6), mtimeMs: w.tick() })
      await $.turn.complete({ answer: '', durationMs: 5, isAborted: false, turnId: 't2', reason: 'answer' })
      const mid = await $.ui.mount({ ...band(80), surface })
      expect(await keysOf(mid)).toEqual(['refine-notes', 'refine-perfect'])
      const tight = await $.ui.mount({ ...band(60), surface })
      expect((await tight.findAll({ type: 'Button' })).map(button => button.props.label)).toEqual(['Send notes', 'Perfect'])

      // A short band keeps the title and the counts first.
      const short = await $.ui.mount({ ...band(140, false, 2), surface })
      expect(await short.find({ type: 'Text', text: '2 open pins' })).toBeDefined()
      expect(await short.find({ type: 'Text', text: /^[━─┄]+$/ })).toBeUndefined()
      expect(await short.find({ type: 'Text', text: /^Click Feedback/ })).toBeUndefined()
    })

    test('"Perfect, carry on" passes the checkpoint: the band says where it carries on, then steps aside', async ($, on) => {
      const w = world(on, { [PROJECT_PATH]: projectJson(BUILDING), [REFINE_PATH]: logOf(9) })
      tools(on, w, [
        [/refine_log\.py approve/, { [REFINE_PATH]: logOf(10) }],
        [/dc\.py stage prototype done/, { [PROJECT_PATH]: projectJson(TESTING) }],
      ])

      await $.session.start({ cwd: CWD, surface, isInteractive: true })
      const ui = await $.ui.mount({ ...band(140, true), surface })
      expect(await ui.find({ type: 'Text', text: 'Prototype review' })).toBeDefined()

      await $.tool.call({ tool: 'Bash', command: 'python _tools/refine/refine_log.py approve --stage prototype' })
      expect(w.toasts).toEqual(['Prototype locked in. Carrying on to testing.'])
      expect(w.status.at(-1)).toBe('Demo: Prototype (6/11)')

      // Back to the progress band, saying where the pipeline goes by itself, with Pause beside "working".
      expect(await ui.find({ type: 'Text', text: 'Prototype review' })).toBeUndefined()
      expect((await ui.find({ type: 'Text', text: exact('Carrying on to testing') }))?.props.color).toBe('claude')
      expect(await ui.find({ type: 'Text', text: '  ·  Prototype locked in' })).toBeDefined()
      expect(await keysOf(ui)).toEqual(['pause', 'research'])

      // Idle, nothing is carrying on: the line goes and Continue is back.
      const idle = await $.ui.mount({ ...band(140), surface })
      expect(await idle.find({ type: 'Text', text: /^Carrying on/ })).toBeUndefined()
      expect(await idle.find({ type: 'Button', key: 'continue' })).toBeDefined()

      // Once the next stage is in hand the band's own line shows it, so the carry-on line steps aside.
      await $.tool.call({ tool: 'Bash', command: 'python _tools/scaffold/dc.py stage prototype done --note "Approved after one round"' })
      expect(w.toasts.at(-1)).toBe('Prototype done: Approved after one round')
      expect(await ui.find({ type: 'Text', text: /^Carrying on/ })).toBeUndefined()
      expect(await ui.find({ type: 'Text', text: '◉ Test' })).toBeDefined()
    })

    test('a paused loop is not a pass, and the plan carries on to the Solution Blueprint', async ($, on) => {
      const w = world(on, { [PROJECT_PATH]: projectJson({ ...PLANNED, plan: 'doing' }), [REFINE_PATH]: logOf(12) })

      await $.session.start({ cwd: CWD, surface, isInteractive: true })
      const paused = await $.ui.mount({ ...band(140, true), surface })
      expect(await paused.find({ type: 'Text', text: /^Carrying on/ })).toBeUndefined()
      expect(await paused.find({ type: 'Text', text: /review$/ })).toBeUndefined()

      w.files.set(REFINE_PATH, {
        text: `${logOf(12)}${LOG_LINES[12]}\n{"ts": "2026-10-09T10:31:00+10:00", "event": "approved", "stage": "plan", "round": 1, "notes": [], "changes": [], "pins": {"open": 0, "done": 0}, "approved": true}\n`,
        mtimeMs: w.tick(),
      })
      await $.turn.complete({ answer: '', durationMs: 5, isAborted: false, turnId: 't1', reason: 'answer' })
      const working = await $.ui.mount({ ...band(140, true), surface })
      expect(await working.find({ type: 'Text', text: 'Carrying on to the Solution Blueprint' })).toBeDefined()
    })

    test('Pause is offered while a stage is in hand, pressed once, and the next prompt ends it', async ($, on) => {
      const w = world(on, { [PROJECT_PATH]: projectJson(BUILDING) })

      await $.session.start({ cwd: CWD, surface, isInteractive: true })
      const ui = await $.ui.mount({ ...band(140, true), surface })
      expect(await keysOf(ui)).toEqual(['pause', 'research'])
      expect((await ui.find({ type: 'Button', key: 'pause' }))?.props).toMatchObject({ label: 'Pause', dimColor: true })
      expect(await ui.find({ type: 'Text', text: 'working' })).toBeDefined()

      await ui.press({ key: 'pause' })
      expect(w.submitted).toEqual([PAUSE_PROMPT])
      expect(w.notes().at(-1)).toContain('pressed Pause')
      expect(w.notes().at(-1)).toContain('demo-builder:build-demo')
      expect(w.notes().at(-1)).toContain('Start no new stage')

      // The button gives way to the words: nothing to press twice.
      expect(await ui.find({ type: 'Button', key: 'pause' })).toBeUndefined()
      expect((await ui.find({ type: 'Text', text: exact('pausing after this step') }))?.props.color).toBe('warning')
      expect(await ui.find({ type: 'Text', text: 'working' })).toBeUndefined()

      // Idle: no Pause at all, Continue as ever; pressing it ends the pause, so the next run offers Pause again.
      const idle = await $.ui.mount({ ...band(140), surface })
      expect(await idle.find({ type: 'Button', key: 'pause' })).toBeUndefined()
      expect(await idle.find({ type: 'Text', text: 'pausing after this step' })).toBeUndefined()
      await idle.press({ key: 'continue' })
      expect(w.submitted).toEqual([PAUSE_PROMPT, 'Continue building my demo'])
      expect(await ui.find({ type: 'Button', key: 'pause' })).toBeDefined()

      // The person's own words end a pause too.
      await ui.press({ key: 'pause' })
      expect(await ui.find({ type: 'Text', text: exact('pausing after this step') })).toBeDefined()
      await $.prompt.submit({ text: 'Actually, keep going with the next screen', wait: false, origin: { kind: 'composer' } })
      expect(w.submitted.at(-1)).toBe('Actually, keep going with the next screen')
      expect(await ui.find({ type: 'Button', key: 'pause' })).toBeDefined()
      expect(w.submitted.filter(text => text === PAUSE_PROMPT)).toHaveLength(2)

      // A stage waiting on the person, or no stage in hand, offers no Pause.
      w.files.set(PROJECT_PATH, { text: projectJson({ ...PLANNED, prototype: { status: 'blocked', note: 'Pick the hero journey' } }), mtimeMs: w.tick() })
      await $.turn.complete({ answer: '', durationMs: 5, isAborted: false, turnId: 't1', reason: 'answer' })
      expect(await ui.find({ type: 'Button', key: 'pause' })).toBeUndefined()
    })

    test('the pane offers a third project type and the engagement type, each with its consequence', async ($, on) => {
      const w = world(on, {})

      await $.session.start({ cwd: CWD, surface, isInteractive: true })
      const ui = await $.ui.mount({ ...pane(100), surface })

      const types = await ui.find({ type: 'Select', key: 'projectType' })
      expect(types?.props.options).toEqual([
        { value: 'new-build', label: 'A new build' },
        { value: 'modernisation', label: 'Modernising an existing system' },
        { value: 'extension', label: 'Adds to what they already have' },
      ])
      expect(await ui.find({ type: 'Text', text: /^Something they do not have yet\./ })).toBeDefined()
      expect(await ui.find({ type: 'Input', key: 'existingSystem' })).toBeUndefined()

      const engagement = await ui.find({ type: 'Select', key: 'engagement' })
      expect(engagement?.props.value).toBe('unsure')
      expect((engagement?.props.options as Array<{ label: string }>).map(option => option.label)).toEqual([
        'Not sure, work it out from the documents',
        'OutSystems Developer Cloud',
        'OutSystems 11',
        'Agentic OutSystems (AI agents on ODC)',
        'AI-first agentic solution',
        'Another platform',
      ])
      expect(await ui.find({ type: 'Text', text: /^I work it out from their files and the research/ })).toBeDefined()

      // The third type: its consequence, and a short field for what they already have, only now.
      await ui.select({ key: 'projectType', value: 'extension' })
      expect(await ui.find({ type: 'Text', text: /^A new app beside a product they keep\./ })).toBeDefined()
      expect((await ui.find({ type: 'Input', key: 'existingSystem' }))?.props.placeholder).toBe('what they already have, e.g. their client portal')

      await ui.input({ key: 'customer', text: 'Harbourline Freight' })
      await ui.input({ key: 'project', text: 'Customer Portal' })
      await ui.press({ key: 'create' })
      expect(await ui.find({ type: 'Text', text: /^Say in a few words what they already have/ })).toBeDefined()
      expect(w.files.size).toBe(0)

      await ui.input({ key: 'existingSystem', text: 'their booking portal' })
      await ui.select({ key: 'engagement', value: 'outsystems-agentic' })
      expect(await ui.find({ type: 'Text', text: /^AI agents on OutSystems Developer Cloud/ })).toBeDefined()
      await ui.press({ key: 'create' })

      const data = JSON.parse(w.files.get(PROJECT_PATH)?.text ?? '{}') as Record<string, unknown>
      expect(data.projectType).toBe('new-build')
      expect(data.existingSystem).toBe('their booking portal')
      expect(Object.keys(data).slice(9, 14)).toEqual(['notes', 'existingSystem', 'artefacts', 'consents', 'engagement'])
      expect(data.engagement).toEqual({
        type: 'outsystems-agentic', label: 'Agentic OutSystems (AI agents on ODC)', stack: [], confidence: null, evidence: [], confirmed: false, confirmedAt: null,
      })
      expect(w.submitted).toHaveLength(1)

      // The band shows the engagement as a chip, to confirm until the plan confirms it.
      const rail = await $.ui.mount({ ...band(140), surface })
      expect((await rail.find({ type: 'Text', text: exact('Agentic OutSystems') }))?.props.color).toBe('suggestion')
      expect((await rail.find({ type: 'Text', text: exact(' (to confirm)') }))?.props.dimColor).toBe(true)
    })

    test('the engagement chip shows once set, whole or not at all', async ($, on) => {
      const engagement = { type: 'outsystems-odc', label: 'OutSystems Developer Cloud (ODC)', stack: [], confidence: 'high', evidence: [], confirmed: false, confirmedAt: null }
      const w = world(on, { [PROJECT_PATH]: projectJson(BUILDING, { engagement }) })

      await $.session.start({ cwd: CWD, surface, isInteractive: true })
      const wide = await $.ui.mount({ ...band(160), surface })
      expect(await wide.find({ type: 'Text', text: 'ODC' })).toBeDefined()
      expect(await wide.find({ type: 'Text', text: ' (to confirm)' })).toBeDefined()
      expect(await wide.find({ type: 'Text', text: 'Dispatch Modernisation, Dispatch Hub' })).toBeDefined()

      // Less room: the app name goes before the chip; less again, the chip goes whole.
      const mid = await $.ui.mount({ ...band(124), surface })
      expect(await mid.find({ type: 'Text', text: 'Dispatch Modernisation' })).toBeDefined()
      expect(await mid.find({ type: 'Text', text: 'ODC' })).toBeDefined()
      const narrow = await $.ui.mount({ ...band(80), surface })
      expect(await narrow.find({ type: 'Text', text: 'ODC' })).toBeUndefined()
      expect(await narrow.find({ type: 'Text', text: ' (to confirm)' })).toBeUndefined()

      // Confirmed in the plan: the chip drops "(to confirm)".
      w.files.set(PROJECT_PATH, { text: projectJson(BUILDING, { engagement: { ...engagement, confirmed: true, confirmedAt: '2026-10-12T10:00:00+10:00' } }), mtimeMs: w.tick() })
      await $.turn.complete({ answer: '', durationMs: 5, isAborted: false, turnId: 't1', reason: 'answer' })
      expect(await wide.find({ type: 'Text', text: 'ODC' })).toBeDefined()
      expect(await wide.find({ type: 'Text', text: ' (to confirm)' })).toBeUndefined()
    })
  })
}

// ------------------------------------------------------------ pure helpers

test('the refine log reads exactly as refine_log.py status --json does, step by step', () => {
  for (const [lines, expected] of STATUS_AFTER) {
    const status = refineStatus(parseRefineLog(logOf(lines)))

    expect([lines, status]).toMatchObject([lines, expected])
  }

  // One checkpoint asked for, as `status --stage research --json` does.
  expect(refineStatus(parseRefineLog(logOf(14)), 'prototype')).toEqual({ open: false })
  expect(refineStatus(parseRefineLog(logOf(14)), 'research')).toMatchObject({ open: true, stage: 'research' })
  expect(refineStatus(parseRefineLog(logOf(1)))).toMatchObject({
    artefact: 'Harbourline Freight Dispatch Hub - Prototype.html', loop: 'loop20261009T102952',
    startedAt: '2026-10-09T10:29:52+10:00', updatedAt: '2026-10-09T10:29:52+10:00',
  })
})

test('the refine log reads tolerantly: a line cut mid-write and junk are skipped, a second open supersedes', () => {
  const cut = `${logOf(5)}${(LOG_LINES[5] ?? '').slice(0, 40)}`
  expect(refineStatus(parseRefineLog(cut))).toMatchObject({ round: 2, pins: { open: 0, done: 3 } })
  expect(parseRefineLog(`not json\n[1, 2]\n\n${LOG_LINES[0]}\r\n`)).toHaveLength(1)
  expect(refineStatus(parseRefineLog(''))).toEqual({ open: false })

  const twice = parseRefineLog(`${LOG_LINES[0]}\n${LOG_LINES[1]}\n${LOG_LINES[0]}\n`)
  expect(refineLoops(twice).map(loop => loop.ended)).toEqual(['superseded', null])
  expect(refineStatus(twice)).toMatchObject({ round: 1, pins: { open: 0, done: 0 } })

  // An unknown checkpoint is labelled the way refine_log.py capitalises it.
  expect(refineStatus(parseRefineLog('{"event": "open", "stage": "studio wall"}\n'))).toMatchObject({ label: 'Studio wall', round: 1 })
})

test('readRefine keeps the open loop for the band and notices a pass, never a pause', () => {
  expect(readRefine(logOf(6), 's').open).toMatchObject({ stage: 'prototype', round: 2, canUndo: true })
  expect(readRefine(logOf(6), 's').approved).toBeNull()
  expect(readRefine(logOf(10), 's')).toEqual({
    stamp: 's',
    open: null,
    approved: { stage: 'prototype', label: 'Prototype', at: '2026-10-09T10:29:57+10:00', rounds: 1 },
  })
  expect(readRefine(logOf(12), 's').approved).toBeNull() // the blueprint was paused, not passed
  expect(readRefine(logOf(15), 's')).toMatchObject({ open: { stage: 'plan' }, approved: null })
  expect(Object.keys(readRefine(logOf(4), 's').open ?? {})).not.toContain('ended')
})

test('carrying on names the step after each checkpoint, and steps aside once it is in hand', () => {
  const pass = (stage: string) => ({ stage, label: stage, at: '', rounds: 1 })

  expect(carryingOnTo(read(BUILDING), pass('prototype'))).toBe('testing')
  expect(carryingOnTo(read(TESTING), pass('prototype'))).toBeNull()
  expect(carryingOnTo(read({ setup: 'done', intake: 'done', research: 'doing' }), pass('research'))).toBe('the Instant Expert')
  expect(carryingOnTo(read({ setup: 'done', intake: 'done', research: 'doing' }, { artefacts: { instantExpert: false } }), pass('research'))).toBe('the plan')
  expect(carryingOnTo(read({ ...PLANNED, plan: 'doing' }), pass('plan'))).toBe('the Solution Blueprint')
  expect(carryingOnTo(read({ ...PLANNED, plan: 'doing' }), pass('blueprint'))).toBe('the prototype')
  expect(carryingOnTo(read(PLANNED), pass('plan'))).toBeNull()
  expect(carryingOnTo(read({ ...PLANNED, prototype: 'done', verify: 'done', script: 'done', briefing: 'done', brd: 'doing' }), pass('brd'))).toBe('the handover')
  expect(carryingOnTo(read(Object.fromEntries(STAGE_ORDER.map(id => [id, 'done']))), pass('brd'))).toBeNull()
  expect(carryingOnTo(read(BUILDING), null)).toBeNull()

  const before = readRefine(logOf(9), 'a')
  const after = readRefine(logOf(10), 'b')
  expect(approvalToast(before, after, read(BUILDING))).toBe('Prototype locked in. Carrying on to testing.')
  expect(approvalToast(before, after, null)).toBe('Prototype locked in.')
  expect(approvalToast(before, readRefine(logOf(9), 'c'), read(BUILDING))).toBeNull()
  expect(approvalToast(readRefine(logOf(11), 'd'), readRefine(logOf(12), 'e'), read(BUILDING))).toBeNull() // closed: paused
})

test('the Refine band fits its verdicts and rows to the room it has', () => {
  const loop = { canUndo: true }

  expect(refineButtons(loop, 140, false, 30)).toEqual({ notes: 'Send my notes', perfect: 'Perfect, carry on', undo: 'Undo last round' })
  expect(refineButtons(loop, 88, false, 30).undo).toBe('Undo last round')
  expect(refineButtons(loop, 87, false, 30)).toEqual({ notes: 'Send my notes', perfect: 'Perfect, carry on', undo: null })
  expect(refineButtons(loop, 68, false, 30).notes).toBe('Send my notes')
  expect(refineButtons(loop, 67, false, 30)).toEqual({ notes: 'Send notes', perfect: 'Perfect', undo: null })
  expect(refineButtons(loop, 30, false, 30)).toEqual({ notes: 'Send notes', perfect: 'Perfect', undo: null })
  expect(refineButtons({ canUndo: false }, 140, false, 30).undo).toBeNull()
  expect(refineButtons(loop, 140, true, 30)).toEqual({ notes: null, perfect: null, undo: null })

  expect(refineLayout(12)).toEqual({ showStatus: true, showStrip: true, showHint: true })
  expect(refineLayout(3)).toEqual({ showStatus: true, showStrip: true, showHint: false })
  expect(refineLayout(2)).toEqual({ showStatus: true, showStrip: false, showHint: false })
  expect(refineLayout(1)).toEqual({ showStatus: false, showStrip: false, showHint: false })

  for (const phase of ['collecting', 'applying', 'applied'] as const) {
    for (const isWorking of [false, true]) {
      const hint = refineHint({ phase }, isWorking)

      expect(hint.includes(EM) || hint.includes(EN)).toBe(false)
      expect(hint.length).toBeLessThan(100)
    }
  }

  const project = read(BUILDING)
  expect(statusLine(project, { label: 'Solution Blueprint', round: 3 })).toBe('Demo: Solution Blueprint review, round 3 (6/11)')
  expect(statusLine(project)).toBe('Demo: Prototype (6/11)')
})

test('Pause shows only while a turn works on a stage in hand, and the carry-on line yields to the hint first', () => {
  expect(pauseLook(read(BUILDING), true, null)).toBe('offer')
  expect(pauseLook(read(BUILDING), false, null)).toBe('none')
  expect(pauseLook(read(BUILDING), true, 'prototype')).toBe('asked')
  expect(pauseLook(read(BUILDING), true, 'plan')).toBe('offer') // a pause on an earlier stage has had its turn
  expect(pauseLook(read({ ...PLANNED, prototype: 'blocked' }), true, null)).toBe('none')
  expect(pauseLook(read(PLANNED), true, null)).toBe('none') // the prototype is still to do
  expect(pauseLook(read(Object.fromEntries(STAGE_ORDER.map(id => [id, 'done']))), true, null)).toBe('none')

  const project = read(BUILDING)
  expect(bandLayout(project, 140, 12, '2026-10-12', 0, true, true)).toMatchObject({ showHint: true, showCarryOn: true, showInsight: true })
  expect(bandLayout(project, 140, 6, '2026-10-12', 0, true, true)).toMatchObject({ showHint: false, showCarryOn: true, showInsight: true })
  expect(bandLayout(project, 140, 5, '2026-10-12', 0, true, true)).toMatchObject({ showHint: false, showCarryOn: true, showInsight: false })
  expect(bandLayout(project, 140, 4, '2026-10-12', 0, true, true)).toMatchObject({ tier: 'full', showCarryOn: false })
  expect(bandLayout(project, 140, 12, '2026-10-12')).toMatchObject({ showCarryOn: false })
})

test('the refine and pause notes name their skill and never carry a banned dash', () => {
  const loop = { stage: 'blueprint', label: 'Solution Blueprint', round: 2 }

  for (const prompt of [NOTES_PROMPT, PERFECT_PROMPT, UNDO_PROMPT]) {
    const named = noteFor(prompt, loop)
    const plain = noteFor(prompt)

    expect(named?.note).toContain('demo-builder:refine and args "blueprint"')
    expect(named?.note).toContain('Solution Blueprint (checkpoint blueprint, round 2)')
    expect(named?.fallback).toBe('/demo-builder:refine blueprint')
    expect(plain?.note).toContain('refine_log.py status --json')
    expect(plain?.fallback).toBe('/demo-builder:refine')

    for (const text of [JSON.stringify(named), JSON.stringify(plain)]) {
      expect(text.includes(EM) || text.includes(EN)).toBe(false)
    }
  }

  const pause = noteFor(PAUSE_PROMPT)
  expect(pause?.note).toContain('demo-builder:build-demo')
  expect(pause?.note).toContain('Continue picks it up')
  expect(JSON.stringify(pause).includes(EM) || JSON.stringify(pause).includes(EN)).toBe(false)
  expect(noteFor('Perfect, carry on please')).toBeNull()
})

test('the third project type and the engagement are written the way scaffold.py and DESIGN.md 18 write them', () => {
  const ready = { ...EMPTY_FORM, customer: 'Coastal Community Health', project: 'Outreach Bookings' }

  // Adds to what they already have: a new build with existingSystem after notes, and only then.
  const extension = buildProject({ ...ready, projectType: 'extension', existingSystem: `  their ${EM} client portal ` }, NOW, 600)
  expect(extension.projectType).toBe('new-build')
  expect(extension.existingSystem).toBe('their - client portal')
  expect(Object.keys(extension).indexOf('existingSystem')).toBe(Object.keys(extension).indexOf('notes') + 1)
  expect(buildProject({ ...ready, projectType: 'modernisation', existingSystem: 'left over from a pick' }, NOW, 600)).not.toHaveProperty('existingSystem')
  expect(buildProject({ ...ready, projectType: 'new-build' }, NOW, 600)).not.toHaveProperty('existingSystem')
  expect(problemWith({ ...ready, projectType: 'extension' })).toContain('what they already have')
  expect(problemWith({ ...ready, projectType: 'extension', existingSystem: 'their app' })).toBeNull()

  // The engagement: DESIGN.md 18's shape, never confirmed at onboarding; "Not sure" writes type null.
  expect(engagementOf('unsure')).toEqual({ type: null, label: null, stack: [], confidence: null, evidence: [], confirmed: false, confirmedAt: null })
  expect(engagementOf('outsystems-odc')).toMatchObject({ type: 'outsystems-odc', label: 'OutSystems Developer Cloud (ODC)', confirmed: false })
  expect(engagementOf('outsystems-o11')).toMatchObject({ type: 'outsystems-o11', label: 'OutSystems 11' })
  expect(engagementOf('ai-first')).toMatchObject({ type: 'ai-first', label: 'AI-first agentic solution' })
  expect(engagementOf('other')).toMatchObject({ type: 'other', label: 'Another platform' })
  expect(buildProject({ ...ready, engagement: 'ai-first' }, NOW, 600).engagement).toMatchObject({ type: 'ai-first' })

  // Every option says its consequence, in plain words with no banned dash.
  for (const option of [...PROJECT_TYPES, ...ENGAGEMENTS]) {
    expect(option.says.length).toBeGreaterThan(20)
    expect(option.says.length).toBeLessThan(110)
    expect(`${option.label} ${option.says}`.includes(EM) || `${option.label} ${option.says}`.includes(EN)).toBe(false)
  }
})

test('the engagement chip reads its words from project.json and keeps the project name first', () => {
  expect(engagementChip(undefined)).toBeNull()
  expect(engagementChip({ type: null, label: null, confirmed: false })).toBeNull()
  expect(engagementChip({ type: 'outsystems-odc', label: 'OutSystems Developer Cloud (ODC)', confirmed: false })).toEqual({ type: 'outsystems-odc', short: 'ODC', confirmed: false })
  expect(engagementChip({ type: 'outsystems-o11', confirmed: true })).toEqual({ type: 'outsystems-o11', short: 'OutSystems 11', confirmed: true })
  expect(engagementChip({ type: 'outsystems-agentic' })?.short).toBe('Agentic OutSystems')
  expect(engagementChip({ type: 'ai-first' })?.short).toBe('AI-first')
  expect(engagementChip({ type: 'other', label: 'Another platform or not decided' })?.short).toBe('Another platform')
  expect(engagementChip({ type: 'other', label: 'Microsoft Power Apps' })?.short).toBe('Microsoft Power Apps')
  expect(engagementChip({ type: null, label: 'Salesforce' })?.short).toBe('Salesforce')

  const project = read(BUILDING, { engagement: { type: 'outsystems-odc', confirmed: false } })
  expect(project.engagement).toEqual({ type: 'outsystems-odc', short: 'ODC', confirmed: false })
  expect(titleParts(project, 160, 120)).toEqual({ title: 'Dispatch Modernisation, Dispatch Hub', chip: true })
  expect(titleParts(project, 160, 70)).toEqual({ title: 'Dispatch Modernisation', chip: true })
  expect(titleParts(project, 160, 60)).toEqual({ title: 'Dispatch Modernisation, Dispatch Hub', chip: false })
  expect(titleParts(read(BUILDING), 160, 10)).toEqual({ title: 'Dispatch Modernisation, Dispatch Hub', chip: false })
})
