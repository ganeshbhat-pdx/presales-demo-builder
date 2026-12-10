/**
 * claude plugin test: the mod against the engine, on the terminal and desktop
 * surfaces. The world beneath the plugin (files, panes, toasts, prompts) is
 * answered from memory by the test's own hooks.
 */
import { describe, expect, mock, test } from 'claude-code/testing'
import type { FsEntry, On } from 'claude-code'

import {
  CONTINUE_PROMPT,
  EMPTY_FORM,
  PANE_ID,
  STAGES,
  STATUS_PROMPT,
  STUDIO_PROMPT,
  bandLayout,
  buildProject,
  classifyFolder,
  cleanText,
  countdown,
  daysUntil,
  describeDemoDate,
  doneToast,
  isoLocal,
  joinPath,
  longDate,
  nextHint,
  normaliseWebsite,
  noteFor,
  parseDemoDate,
  problemWith,
  railTier,
  shortNote,
  statusLine,
  summarise,
  todayOf,
} from './register.tsx'

const PLUGIN = 'demo-builder'
const CWD = 'C:/demos/northwind'
const PROJECT_PATH = `${CWD}/.demo-builder/project.json`
const STUDIO_PATH = `${CWD}/.demo-builder/studio/index.html`
const SURFACES = ['terminal', 'desktop'] as const
const NOW = Date.UTC(2026, 9, 8, 7, 0, 0)
const TODAY = '2026-10-08'
const EM = String.fromCharCode(0x2014)
const EN = String.fromCharCode(0x2013)

/** DESIGN-v2.md section A, the one order every part of the plugin uses. */
const STAGE_ORDER = ['setup', 'intake', 'research', 'expert', 'plan', 'prototype', 'verify', 'script', 'briefing', 'brd', 'sizing', 'handover']

/** The keys of project.json, in order, as DESIGN.md section 3 lists them, with section 18's engagement after the consents. */
const PROJECT_KEYS = [
  'schema', 'customer', 'project', 'appName', 'website', 'projectType', 'releaseModel', 'demoDate',
  'audience', 'notes', 'artefacts', 'consents', 'engagement', 'createdAt', 'updatedAt', 'createdBy', 'stages',
  'prototype', 'toolchain', 'preview',
]

type World = {
  files: Map<string, { text: string; mtimeMs: number }>
  opened: string[]
  closed: string[]
  toasts: string[]
  status: Array<string | undefined>
  submitted: string[]
  /** The notes the mod appended for the model, as text. */
  notes: () => string[]
  tick: () => number
}

const dir = (name: string): FsEntry => ({ name, kind: 'dir', size: 0, mtimeMs: 0, isLink: false })
const file = (name: string): FsEntry => ({ name, kind: 'file', size: 10, mtimeMs: 1, isLink: false })
const norm = (path: string): string => path.replace(/\\/g, '/')

/** Answers every call the mod makes beneath it, from memory. */
function world(on: On, entries: FsEntry[], files: Record<string, string> = {}, placed: boolean[] = [], keepsNotes = true): World {
  let clock = 1000
  const session = keepsNotes ? mock.session(on) : null
  const w: World = {
    files: new Map(Object.entries(files).map(([path, text]) => [norm(path), { text, mtimeMs: clock }])),
    opened: [],
    closed: [],
    toasts: [],
    status: [],
    submitted: [],
    notes: () => (session === null ? [] : session.appended().map(row => JSON.stringify(row.message.content))),
    tick: () => (clock += 10),
  }

  mock.clock(on, { now: NOW })
  on('session.start', (_$, e) => ({ cwd: e.cwd }))
  on('session.cwd', () => ({ value: CWD }))
  on('command.register', (_$, e) => ({ value: { command: e.name } }))
  on('fs.exists', (_$, e) => ({ value: w.files.has(norm(e.path)) }))
  on('fs.list', () => ({ value: entries }))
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
    const isPlaced = placed.length > 0 ? (placed.shift() ?? true) : true

    return { value: isPlaced ? { isPlaced: true as const } : { isPlaced: false as const, reason: 'the terminal is 100 columns wide' } }
  })
  on('ui.close', (_$, e) => {
    w.closed.push(e.id)

    return { value: undefined }
  })
  on('ui.toast', (_$, e) => {
    w.toasts.push(e.text)

    return { value: undefined }
  })
  on('ui.status', (_$, e) => {
    w.status.push(e.text)

    return { value: undefined }
  })
  on('ui.focus', () => ({}))
  on('prompt.submit', (_$, e) => {
    w.submitted.push(e.text)

    return { text: e.text }
  })
  on('turn.complete', (_$, e) => ({ text: e.answer }))
  // The engine's own band: what shows when the mod draws nothing.
  on('ui.render', { component: 'AbovePrompt' }, ($, e) => {
    const { Box } = $.ui.resolve(e)

    return <Box key="engine-own" />
  })

  return w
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
  props: { title: 'New demo', isFocused: true, bodyColumns: columns, placement: 'dock' as const, scroll: { offset: 0, bodyRows: 40 }, view: {} },
})

type StageValue = string | { status: string; note?: string }

function projectJson(stages: Record<string, StageValue>, artefacts: Record<string, boolean> = {}, demoDate: string | null = null): string {
  return JSON.stringify({
    schema: 1,
    customer: 'Harbourline Freight',
    project: 'Dispatch Modernisation',
    appName: 'Dispatch Hub',
    demoDate,
    artefacts: { sizingWorkbook: false, ...artefacts },
    stages: Object.fromEntries(Object.entries(stages).map(([id, value]) => [id, typeof value === 'string' ? { status: value } : value])),
  })
}

/** Twelve stages, mid build: five done (two with notes), the prototype in hand, sizing on. */
const MID_BUILD: Record<string, StageValue> = {
  setup: 'done',
  intake: 'done',
  research: { status: 'done', note: 'palette passes AA' },
  expert: { status: 'done', note: 'readiness quiz and 42 jargon cards' },
  plan: 'done',
  prototype: { status: 'doing', note: 'Version 2 with the dispatcher board' },
  verify: 'todo', script: 'todo', briefing: 'todo', brd: 'todo', sizing: 'todo', handover: 'todo',
}

const BAR_TEXT = /^[━─┄]+$/

// ------------------------------------------------------- surfaces, end to end

for (const surface of SURFACES) {
  describe(`on the ${surface} surface`, () => {
    test('an empty folder draws the onboarding band and offers the pane once', async ($, on) => {
      const w = world(on, [dir('.claude')], {}, [false])

      await $.session.start({ cwd: CWD, surface, isInteractive: true })
      expect(w.opened).toEqual([PANE_ID])

      // Unplaced (a narrow terminal), so the band carries the way in.
      const ui = await $.ui.mount({ ...band(140), surface })
      expect(await ui.find({ type: 'Button', key: 'start' })).toBeDefined()
      expect(await ui.find({ type: 'Text', text: /This folder is empty/ })).toBeDefined()
      expect(await ui.find({ key: 'engine-own' })).toBeUndefined()

      // A hot reload runs session.start again: the pane is not offered twice, nothing is written.
      await $.session.start({ cwd: CWD, surface, isInteractive: true })
      expect(w.opened).toEqual([PANE_ID])
      expect(w.files.size).toBe(0)

      // The band's button is the person asking: the pane opens and the band steps aside.
      await ui.press({ key: 'start' })
      expect(w.opened).toEqual([PANE_ID, PANE_ID])
      expect(await ui.find({ type: 'Button', key: 'start' })).toBeUndefined()
      expect(w.submitted).toHaveLength(0)
    })

    test('a folder of customer files is offered too, with its own words', async ($, on) => {
      world(on, [dir('00_Inputs'), file('Discovery notes.docx'), file('~$scovery notes.docx')], {}, [false])

      await $.session.start({ cwd: CWD, surface, isInteractive: true })
      const ui = await $.ui.mount({ ...band(140), surface })
      expect(await ui.find({ type: 'Text', text: /customer's files/ })).toBeDefined()
    })

    test('the pane groups its questions, and the title card follows the toggles', async ($, on) => {
      world(on, [])

      await $.session.start({ cwd: CWD, surface, isInteractive: true })
      const ui = await $.ui.mount({ ...pane(100), surface })

      expect(await ui.find({ type: 'Text', text: 'Start a new demo' })).toBeDefined()
      for (const head of ['About the customer', 'Their files', 'What to build', 'Permissions', 'How to run']) {
        expect(await ui.find({ type: 'Text', text: head })).toBeDefined()
      }

      // Instant Expert is on by default, with its consequence beside it.
      expect((await ui.find({ type: 'Button', key: 'toggle-instantExpert' }))?.text).toBe('◉ Instant Expert pack')
      expect(await ui.find({ type: 'Text', text: 'Adds a briefing that makes the presenter sound like an industry insider.' })).toBeDefined()
      expect(await ui.find({ type: 'Text', text: 'Instant Expert' })).toBeDefined()
      expect(await ui.find({ type: 'Text', text: '○ Sizing' })).toBeDefined()

      await ui.press({ key: 'toggle-instantExpert' })
      await ui.press({ key: 'toggle-sizingWorkbook' })
      expect((await ui.find({ type: 'Button', key: 'toggle-instantExpert' }))?.text).toBe('○ Instant Expert pack')
      expect(await ui.find({ type: 'Text', text: '○ Instant Expert' })).toBeDefined()
      expect(await ui.find({ type: 'Text', text: 'Sizing' })).toBeDefined()
      expect(await ui.find({ type: 'Text', text: '○ Sizing' })).toBeUndefined()

      // Web research off: the pack says it works from the files alone.
      await ui.press({ key: 'toggle-instantExpert' })
      await ui.press({ key: 'toggle-webResearch' })
      expect(await ui.find({ type: 'Text', text: /built from your files only while web research is off/ })).toBeDefined()
    })

    test('the demo date reads as a real day, tidies itself and stops Create when it cannot be read', async ($, on) => {
      const w = world(on, [])

      await $.session.start({ cwd: CWD, surface, isInteractive: true })
      const ui = await $.ui.mount({ ...pane(100), surface })

      await ui.input({ key: 'customer', text: 'Northwind Logistics' })
      await ui.input({ key: 'project', text: 'Dispatch Modernisation' })

      // Not a date: a plain warning under the field, and what was typed stays there to fix.
      await ui.input({ key: 'demoDate', text: '31 February 2027' })
      expect(await ui.find({ type: 'Text', text: 'I could not read that date. Try 20 October 2026 or 2026-10-20.' })).toBeDefined()
      expect((await ui.find({ type: 'Input', key: 'demoDate' }))?.props.value).toBe('31 February 2027')

      await ui.press({ key: 'create' })
      expect(await ui.find({ type: 'Text', text: /I could not read the demo date/ })).toBeDefined()
      expect(w.files.size).toBe(0)

      // A date in the past is caught too.
      await ui.input({ key: 'demoDate', text: '2026-09-30' })
      expect(await ui.find({ type: 'Text', text: /has passed\. Check the year/ })).toBeDefined()
      await ui.press({ key: 'create' })
      expect(await ui.find({ type: 'Text', text: 'The demo date has already passed. Check the year, or leave it empty.' })).toBeDefined()
      expect(w.files.size).toBe(0)

      // YYYY-MM-DD becomes DD Month YYYY in the field, with the day it falls on.
      await ui.input({ key: 'demoDate', text: '2026-10-20' })
      expect((await ui.find({ type: 'Input', key: 'demoDate' }))?.props.value).toBe('20 October 2026')
      expect(await ui.find({ type: 'Text', text: 'Tuesday 20 October 2026, in 12 days' })).toBeDefined()
      expect(await ui.find({ type: 'Text', text: /could not read|has passed/ })).toBeUndefined()

      // Emptied, the date is optional again.
      await ui.input({ key: 'demoDate', text: '' })
      expect(await ui.find({ type: 'Text', text: /Tuesday 20 October/ })).toBeUndefined()
    })

    test('filling the pane and pressing Create writes project.json once and submits once', async ($, on) => {
      const w = world(on, [])

      await $.session.start({ cwd: CWD, surface, isInteractive: true })
      const ui = await $.ui.mount({ ...pane(90), surface })

      // Required fields first: a plain sentence, and nothing written.
      await ui.press({ key: 'create' })
      expect(await ui.find({ type: 'Text', text: "Add the customer's name to continue." })).toBeDefined()
      expect(w.files.size).toBe(0)

      await ui.input({ key: 'customer', text: 'Northwind Logistics', kind: 'change' })
      await ui.input({ key: 'project', text: 'Dispatch Modernisation' })
      await ui.input({ key: 'appName', text: 'Dispatch Hub', kind: 'change' })
      await ui.input({ key: 'website', text: 'northwind.example' })
      await ui.input({ key: 'audience', text: 'Head of Operations, dispatch leads', kind: 'change' })
      await ui.input({ key: 'demoDate', text: 'Tue 20 Oct 2026' })
      await ui.select({ key: 'projectType', value: 'modernisation' })
      await ui.select({ key: 'releaseModel', value: 'phased' })
      await ui.press({ key: 'toggle-instantExpert' })
      await ui.press({ key: 'toggle-sizingWorkbook' })
      await ui.press({ key: 'toggle-webResearch' })
      await ui.press({ key: 'toggle-neuralVoice' })

      // Typed text survives the redraws the toggles caused.
      expect((await ui.find({ type: 'Input', key: 'customer' }))?.props.value).toBe('Northwind Logistics')
      expect((await ui.find({ type: 'Input', key: 'demoDate' }))?.props.value).toBe('20 October 2026')
      expect((await ui.find({ type: 'Button', key: 'toggle-sizingWorkbook' }))?.text).toContain('◉')
      expect((await ui.find({ type: 'Button', key: 'toggle-webResearch' }))?.text).toContain('○')

      await ui.press({ key: 'create' })
      await ui.press({ key: 'create' }) // a double press

      const written = w.files.get(PROJECT_PATH)
      expect(written).toBeDefined()
      const data = JSON.parse(written?.text ?? '{}') as Record<string, unknown>

      expect(Object.keys(data)).toEqual(PROJECT_KEYS)
      expect(data).toMatchObject({
        schema: 1,
        customer: 'Northwind Logistics',
        project: 'Dispatch Modernisation',
        appName: 'Dispatch Hub',
        website: 'https://northwind.example',
        projectType: 'modernisation',
        releaseModel: 'phased',
        demoDate: '2026-10-20',
        audience: 'Head of Operations, dispatch leads',
        notes: '',
        consents: { webResearch: false, neuralVoice: true },
        createdBy: 'onboarding-panel',
        prototype: { file: null, version: 0, frozenAt: null },
        toolchain: {},
      })
      // The engagement type left to the documents (the default): DESIGN.md 18's shape, type null, not confirmed.
      expect(data.engagement).toEqual({ type: null, label: null, stack: [], confidence: null, evidence: [], confirmed: false, confirmedAt: null })
      // Artefacts in dcstate.DEFAULT_ARTEFACTS order, Instant Expert switched off here.
      expect(data.artefacts).toEqual({
        prototype: true, demoScript: true, runSheet: true, forPdxBriefing: true, instantExpert: false, brd: true, sizingWorkbook: true,
      })
      expect(Object.keys(data.artefacts as object)).toEqual(['prototype', 'demoScript', 'runSheet', 'forPdxBriefing', 'instantExpert', 'brd', 'sizingWorkbook'])
      expect(String(data.createdAt)).toMatch(/^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}[+-]\d{2}:\d{2}$/)
      expect(data.updatedAt).toBe(data.createdAt)
      expect(Object.keys(data.stages as object)).toEqual(STAGE_ORDER)
      expect(Object.values(data.stages as object).every(stage => (stage as { status: string }).status === 'todo')).toBe(true)
      expect(data.preview).toEqual({ port: null }) // the scaffold picks a free port at setup

      // Closed, toasted, then exactly one prompt, carrying the skill to run.
      expect(w.closed).toContain(PANE_ID)
      expect(w.toasts.some(text => text.startsWith('Demo project created for Northwind Logistics'))).toBe(true)
      expect(w.toasts).toContain('Your demo project is already being set up.')
      expect(w.submitted).toEqual(['Set up my new demo for Northwind Logistics (Dispatch Modernisation) and start building it.'])
      expect(w.notes()).toHaveLength(1)
      expect(w.notes()[0]).toContain('Run /demo-builder:build-demo now')

      // The band is now the progress strip: Expert skipped (switched off), so eleven stages count.
      const rail = await $.ui.mount({ ...band(140), surface })
      expect((await rail.find({ type: 'Text', text: /^Set up$/ }))?.props).toMatchObject({ color: 'claude', bold: true })
      expect((await rail.find({ type: 'Text', text: /^Expert$/ }))?.props.dimColor).toBe(true)
      expect(await rail.find({ type: 'Text', text: '0/11 done' })).toBeDefined()
      expect(await rail.find({ type: 'Text', text: 'Demo 20 October, in 12 days' })).toBeDefined()
      expect(await rail.find({ type: 'Button', key: 'continue' })).toBeDefined()
      expect(await rail.find({ type: 'Button', key: 'studio' })).toBeUndefined() // no studio page yet
      expect(w.status.at(-1)).toBe('Demo: Set up (1/11)')

      // A hot reload after Create neither writes nor submits again.
      const mtime = w.files.get(PROJECT_PATH)?.mtimeMs
      await $.session.start({ cwd: CWD, surface, isInteractive: true })
      expect(w.files.get(PROJECT_PATH)?.mtimeMs).toBe(mtime)
      expect(w.submitted).toHaveLength(1)
      expect(w.opened).toEqual([PANE_ID])
    })

    test('a twelve-stage project draws the progress strip, the note, the hint and the countdown', async ($, on) => {
      const w = world(on, [dir('00_Inputs'), dir('.demo-builder')], {
        [PROJECT_PATH]: projectJson(MID_BUILD, { sizingWorkbook: true }, '2026-10-20'),
        [STUDIO_PATH]: '<!doctype html>',
      })

      await $.session.start({ cwd: CWD, surface, isInteractive: true })
      expect(w.opened).toHaveLength(0)
      expect(w.status.at(-1)).toBe('Demo: Prototype (6/12)')

      const wide = await $.ui.mount({ ...band(140), surface })

      // One segment per stage, in pipeline order: done green, the stage in hand bright, the rest dim.
      const bars = await wide.findAll({ type: 'Text', text: BAR_TEXT })
      expect(bars).toHaveLength(12)
      expect(bars.slice(0, 5).every(bar => bar.props.color === 'success' && bar.text.startsWith('━'))).toBe(true)
      expect(bars[5]?.props).toMatchObject({ color: 'claude', bold: true })
      expect(bars[5]?.text).toBe('━'.repeat('Prototype'.length))
      expect(bars.slice(6).every(bar => bar.props.dimColor === true && bar.text.startsWith('─'))).toBe(true)

      // Labels under the segments, the current one highlighted.
      for (const stage of STAGES) {
        expect(await wide.find({ type: 'Text', text: new RegExp(`^${stage.label}$`) })).toBeDefined()
      }
      expect((await wide.find({ type: 'Text', text: /^Prototype$/ }))?.props).toMatchObject({ color: 'claude', bold: true })
      expect((await wide.find({ type: 'Text', text: /^Research$/ }))?.props).toMatchObject({ color: 'success', dimColor: true })

      // Done count, countdown, the current stage's note, then the calm next-step line.
      expect(await wide.find({ type: 'Text', text: '5/12 done' })).toBeDefined()
      expect(await wide.find({ type: 'Text', text: 'Demo 20 October, in 12 days' })).toBeDefined()
      expect(await wide.find({ type: 'Text', text: '◉ Prototype' })).toBeDefined()
      expect(await wide.find({ type: 'Text', text: '  Version 2 with the dispatcher board' })).toBeDefined()
      expect(await wide.find({ type: 'Text', text: /^In progress: building the clickable prototype/ })).toBeDefined()
      expect(await wide.find({ type: 'Text', text: /Harbourline Freight/ })).toBeDefined()

      // Continue is the main action; Open studio sits beside it because the studio page exists,
      // and research is done, so the Research board stays one press away (DESIGN.md 16.1).
      expect((await wide.find({ type: 'Button', key: 'continue' }))?.props.variant).toBe('primary')
      expect((await wide.find({ type: 'Button', key: 'studio' }))?.props.variant).toBeUndefined()
      expect((await wide.findAll({ type: 'Button' })).map(button => button.key)).toEqual(['continue', 'studio', 'research', 'status'])
      expect((await wide.find({ type: 'Button', key: 'research' }))?.props.label).toBe('Open research board')

      // Narrower: a bar per stage with no labels, the countdown shortened.
      const narrow = await $.ui.mount({ ...band(80), surface })
      const narrowBars = await narrow.findAll({ type: 'Text', text: BAR_TEXT })
      expect(narrowBars.map(bar => bar.text.length)).toEqual(Array(12).fill(3))
      expect(await narrow.find({ type: 'Text', text: /^Set up$/ })).toBeUndefined()
      expect(await narrow.find({ type: 'Text', text: 'Demo in 12 days' })).toBeDefined()
      expect(await narrow.find({ type: 'Text', text: '◉ Prototype' })).toBeDefined()

      // Very narrow: one compact bar, one cell a stage.
      const tiny = await $.ui.mount({ ...band(40), surface })
      expect((await tiny.findAll({ type: 'Text', text: BAR_TEXT })).map(bar => bar.text)).toEqual([
        '━', '━', '━', '━', '━', '━', '─', '─', '─', '─', '─', '─',
      ])

      // A short band: the hint goes first, then the labels, and the title row keeps its buttons.
      const short = await $.ui.mount({ ...band(140, false, 3), surface })
      expect(await short.find({ type: 'Text', text: /^In progress:/ })).toBeUndefined()
      expect(await short.find({ type: 'Text', text: /^Set up$/ })).toBeUndefined()
      expect(await short.find({ type: 'Text', text: '◉ Prototype' })).toBeDefined()
      expect(await short.find({ type: 'Button', key: 'continue' })).toBeDefined()

      // Working: no button that submits a prompt but Pause (DESIGN.md 17.3: pressed once, then it gives
      // way to words, so nothing can be pressed twice), and the hint says what is happening. Open
      // research board stays too: it opens a pane and submits nothing.
      const working = await $.ui.mount({ ...band(140, true), surface })
      expect((await working.findAll({ type: 'Button' })).map(button => button.key)).toEqual(['pause', 'research'])
      expect(await working.find({ type: 'Text', text: /^Working on it: building the clickable prototype/ })).toBeDefined()

      // /demo-builder answers with the stage, the count and the countdown.
      const ran = await $.command.run({ command: 'demo-builder', args: '', origin: { kind: 'composer' }, presentation: { isFullscreen: true, columns: 160 } })
      expect(ran.text).toContain('Now at Prototype, stage 6 of 12, with 5 done.')
      expect(ran.text).toContain('Demo 20 October, in 12 days.')
      expect(ran.text).toContain('Open studio')
    })

    test('Continue, Open studio and Status submit plain prompts with their notes', async ($, on) => {
      const w = world(on, [], { [PROJECT_PATH]: projectJson(MID_BUILD), [STUDIO_PATH]: '<!doctype html>' })

      await $.session.start({ cwd: CWD, surface, isInteractive: true })
      const ui = await $.ui.mount({ ...band(140), surface })

      await ui.press({ key: 'continue' })
      expect(w.submitted.at(-1)).toBe(CONTINUE_PROMPT)
      expect(w.notes().at(-1)).toContain('pressed Continue')
      expect(w.notes().at(-1)).toContain('/demo-builder:build-demo')

      await ui.press({ key: 'studio' })
      expect(w.submitted.at(-1)).toBe('Open my demo studio')
      const studioNote = w.notes().at(-1) ?? ''
      expect(studioNote).toContain('pressed Open studio')
      expect(studioNote).toContain('python _tools/studio/build_studio.py')
      expect(studioNote).toContain('preview_start')
      expect(studioNote).toContain('\\"studio\\"')
      expect(studioNote).toContain('/.demo-builder/studio/index.html')
      expect(studioNote).toContain('default browser')

      await ui.press({ key: 'status' })
      expect(w.submitted.at(-1)).toBe(STATUS_PROMPT)
      expect(w.notes().at(-1)).toContain('/demo-builder:status')
      expect(w.submitted).toHaveLength(3)
    })

    test('Open studio appears once the studio page is written, with no change to project.json', async ($, on) => {
      const w = world(on, [], { [PROJECT_PATH]: projectJson(MID_BUILD) })

      on('tool.call', () => {
        // python _tools/studio/build_studio.py writes the page and nothing else
        w.files.set(STUDIO_PATH, { text: '<!doctype html>', mtimeMs: w.tick() })

        return { result: { stdout: 'ok', stderr: '', interrupted: false } as never }
      })

      await $.session.start({ cwd: CWD, surface, isInteractive: true })
      const ui = await $.ui.mount({ ...band(140), surface })
      expect(await ui.find({ type: 'Button', key: 'studio' })).toBeUndefined()

      await $.tool.call({ tool: 'Bash', command: 'python _tools/studio/build_studio.py' })
      expect(await ui.find({ type: 'Button', key: 'studio' })).toBeDefined()
      expect(w.toasts).toHaveLength(0)
    })

    test('a stage turning done moves the strip and toasts its note', async ($, on) => {
      const w = world(on, [], { [PROJECT_PATH]: projectJson(MID_BUILD, { sizingWorkbook: true }) })

      on('tool.call', () => {
        // dc.py stage prototype done --note "...": dcstate rewrites project.json
        w.files.set(PROJECT_PATH, {
          text: projectJson(
            { ...MID_BUILD, prototype: { status: 'done', note: 'three roles, eleven screens.' }, verify: 'doing' },
            { sizingWorkbook: true },
          ),
          mtimeMs: w.tick(),
        })

        return { result: { stdout: 'ok', stderr: '', interrupted: false } as never }
      })

      await $.session.start({ cwd: CWD, surface, isInteractive: true })
      const ui = await $.ui.mount({ ...band(140), surface })

      await $.tool.call({ tool: 'Bash', command: 'python _tools/scaffold/dc.py stage prototype done --note "three roles, eleven screens."' })
      expect(w.toasts).toEqual(['Prototype done: three roles, eleven screens'])
      expect(w.status.at(-1)).toBe('Demo: Test (7/12)')
      expect(await ui.find({ type: 'Text', text: '6/12 done' })).toBeDefined()
      expect((await ui.find({ type: 'Text', text: /^Test$/ }))?.props).toMatchObject({ color: 'claude', bold: true })
      expect(await ui.find({ type: 'Text', text: '◉ Test' })).toBeDefined()
      expect(await ui.find({ type: 'Text', text: /^\s*In progress: testing the prototype at every screen size/ })).toBeDefined()

      // The end of a turn with nothing changed is silent.
      await $.turn.complete({ answer: '', durationMs: 5, isAborted: false, turnId: 't1', reason: 'answer' })
      expect(w.toasts).toHaveLength(1)
    })

    test('a stage waiting on the person says so in the strip, the status line and the hint', async ($, on) => {
      const w = world(on, [], {
        [PROJECT_PATH]: projectJson({ setup: 'done', intake: 'done', research: 'done', expert: 'done', plan: { status: 'blocked', note: 'Approve the direction' } }),
      })

      await $.session.start({ cwd: CWD, surface, isInteractive: true })
      expect(w.status.at(-1)).toBe('Demo: Plan, waiting on you (5/11)')

      const ui = await $.ui.mount({ ...band(140), surface })
      const bars = await ui.findAll({ type: 'Text', text: BAR_TEXT })
      expect(bars[4]?.props).toMatchObject({ color: 'warning', bold: true })
      expect(bars[10]?.text).toBe('┄'.repeat('Sizing'.length)) // switched off
      expect(await ui.find({ type: 'Text', text: '▲ Plan' })).toBeDefined()
      expect(await ui.find({ type: 'Text', text: '  Approve the direction' })).toBeDefined()
      expect(await ui.find({ type: 'Text', text: 'Plan is waiting on you. Press Continue and I will ask what it needs.' })).toBeDefined()
    })

    test('a finished project offers the studio and a summary, not Continue', async ($, on) => {
      world(on, [], {
        [PROJECT_PATH]: projectJson(Object.fromEntries(STAGE_ORDER.map(id => [id, 'done'])), { sizingWorkbook: true }, TODAY),
        [STUDIO_PATH]: '<!doctype html>',
      })

      await $.session.start({ cwd: CWD, surface, isInteractive: true })
      const ui = await $.ui.mount({ ...band(140), surface })
      expect(await ui.find({ type: 'Button', key: 'continue' })).toBeUndefined()
      expect(await ui.find({ type: 'Button', key: 'studio' })).toBeDefined()
      expect(await ui.find({ type: 'Text', text: '12/12 done' })).toBeDefined()
      expect((await ui.find({ type: 'Text', text: /^Demo today$/ }))?.props).toMatchObject({ color: 'warning', bold: true })
      expect(await ui.find({ type: 'Text', text: '● Every stage done' })).toBeDefined()
      expect(await ui.find({ type: 'Text', text: /Open studio to see it all in one place/ })).toBeDefined()
    })

    test('a folder that is not a demo draws nothing and offers nothing', async ($, on) => {
      const w = world(on, [dir('.git'), file('package.json'), dir('src'), file('README.md')])

      await $.session.start({ cwd: CWD, surface, isInteractive: true })
      expect(w.opened).toHaveLength(0)
      expect(w.status.every(text => text === undefined)).toBe(true)

      const ui = await $.ui.mount({ ...band(140), surface })
      expect(await ui.find({ key: 'engine-own' })).toBeDefined()
      expect(await ui.find({ type: 'Button' })).toBeUndefined()

      // /demo-builder still works there: the person asked, so the pane opens.
      const ran = await $.command.run({ command: 'demo-builder', args: '', origin: { kind: 'composer' }, presentation: { isFullscreen: true, columns: 160 } })
      expect(ran.text).toContain('new demo panel is open')
      expect(w.opened).toEqual([PANE_ID])
    })
  })
}

// ---------------------------------------------------------------- options

test('when the session refuses the hidden note, a pointer rides in the visible prompt', async ($, on) => {
  const w = world(on, [], { [PROJECT_PATH]: projectJson(MID_BUILD), [STUDIO_PATH]: '<!doctype html>' }, [], false)
  on('session.append', () => ({ deny: 'not in this session' }))

  await $.session.start({ cwd: CWD, surface: 'terminal', isInteractive: true })
  const ui = await $.ui.mount({ ...band(140), surface: 'terminal' })
  await ui.press({ key: 'continue' })
  await ui.press({ key: 'studio' })
  expect(w.submitted).toEqual([
    `${CONTINUE_PROMPT} (/demo-builder:build-demo)`,
    `${STUDIO_PROMPT} (rebuild it with python _tools/studio/build_studio.py and open it)`,
  ])
})

test('onboarding "command" draws the band but never opens the pane unasked', { options: { onboarding: 'command' } }, async ($, on) => {
  const w = world(on, [])

  await $.session.start({ cwd: CWD, surface: 'terminal', isInteractive: true })
  expect(w.opened).toHaveLength(0)
  const ui = await $.ui.mount({ ...band(120), surface: 'terminal' })
  expect(await ui.find({ type: 'Button', key: 'start' })).toBeDefined()
})

test('onboarding "off" offers nothing in an empty folder', { options: { onboarding: 'off' } }, async ($, on) => {
  const w = world(on, [])

  await $.session.start({ cwd: CWD, surface: 'terminal', isInteractive: true })
  expect(w.opened).toHaveLength(0)
  const ui = await $.ui.mount({ ...band(120), surface: 'terminal' })
  expect(await ui.find({ key: 'engine-own' })).toBeDefined()
})

test('the pane on a surface with no fields says what to do instead', async ($, on) => {
  world(on, [])

  await $.session.start({ cwd: CWD, surface: 'terminal', isInteractive: true })
  const ui = await $.ui.mount({ ...pane(40), surface: 'mobile' })
  expect(await ui.find({ type: 'Text', text: /tell me the customer and the project/ })).toBeDefined()
})

// ------------------------------------------------------------ pure helpers

test('the stage list is the twelve of DESIGN-v2, Expert after Research', () => {
  expect(STAGES.map(stage => stage.id)).toEqual(STAGE_ORDER)
  expect(STAGES[3]).toEqual({ id: 'expert', label: 'Expert', optional: 'instantExpert' })
})

test('classifyFolder tells empty, inputs and other apart', () => {
  expect(classifyFolder([])).toBe('empty')
  expect(classifyFolder([dir('.claude'), file('.DS_Store'), dir('.demo-builder')])).toBe('empty')
  expect(classifyFolder([dir('00_Inputs'), file('brief.pdf'), file('screens.png')])).toBe('inputs')
  expect(classifyFolder([dir('Customer documents')])).toBe('inputs')
  expect(classifyFolder([dir('.git')])).toBe('other')
  expect(classifyFolder([file('package.json')])).toBe('other')
  expect(classifyFolder([file('app.py')])).toBe('other')
  expect(classifyFolder([file('.gitconfig'), file('notes.md')])).toBe('other')
  expect(classifyFolder([dir('Pictures')])).toBe('other')
})

test('text and paths are cleaned the way the contract wants', () => {
  expect(cleanText(`  Acme ${EM} Freight ${EN} Ops  `)).toBe('Acme - Freight - Ops')
  expect(joinPath('C:\\demos\\acme', '.demo-builder', 'project.json')).toBe('C:\\demos\\acme\\.demo-builder\\project.json')
  expect(joinPath('/Users/sam/acme/', '.demo-builder', 'project.json')).toBe('/Users/sam/acme/.demo-builder/project.json')
  expect(normaliseWebsite('northwind.com.au')).toBe('https://northwind.com.au')
  expect(normaliseWebsite('http://northwind.example/about')).toBe('http://northwind.example/about')
  expect(normaliseWebsite('')).toBe('')
  expect(normaliseWebsite('not a site')).toBeNull()
  expect(normaliseWebsite('localhost')).toBeNull()
  expect(isoLocal(NOW, 600)).toBe('2026-10-08T17:00:00+10:00')
  expect(isoLocal(NOW, -90)).toBe('2026-10-08T05:30:00-01:30')
  expect(todayOf(Date.UTC(2026, 9, 8, 15, 0, 0), 600)).toBe('2026-10-09')
  expect(problemWith({ ...EMPTY_FORM, customer: 'A' })).toBe('Add a project name to continue.')
  expect(problemWith({ ...EMPTY_FORM, customer: 'A', project: 'B', website: 'bad site' })).toContain('website')
})

test('demo dates read the way people write them, and only real days pass', () => {
  const reads: Array<[string, string | null]> = [
    ['20 October 2026', '2026-10-20'],
    ['20 Oct 2026', '2026-10-20'],
    ['20th October 2026', '2026-10-20'],
    ['Tuesday 20 October 2026', '2026-10-20'],
    ['Tue, 20 Oct 2026', '2026-10-20'],
    ['October 20 2026', '2026-10-20'],
    ['  2026-10-20 ', '2026-10-20'],
    ['2026-1-5', '2026-01-05'],
    ['20/10/2026', '2026-10-20'],
    ['5.9.2026', '2026-09-05'],
    ['5 Sept 2026', '2026-09-05'],
    ['29 February 2028', '2028-02-29'],
    ['', ''],
    ['29 February 2027', null],
    ['31 April 2026', null],
    ['2026-13-01', null],
    ['20 Octember 2026', null],
    ['next Tuesday', null],
    ['10/20/2026', null],
    ['20 October 1999', null],
  ]

  for (const [typed, wanted] of reads) {
    expect([typed, parseDemoDate(typed)]).toEqual([typed, wanted])
  }

  expect(longDate('2026-10-20')).toBe('20 October 2026')
  expect(longDate('2026-10-20', true)).toBe('Tuesday 20 October 2026')
  expect(longDate('2026-10-20', false, TODAY)).toBe('20 October')
  expect(longDate('2027-01-04', false, TODAY)).toBe('4 January 2027')
  expect(daysUntil('2026-10-20', TODAY)).toBe(12)
  expect(daysUntil('2027-10-08', TODAY)).toBe(365)
  expect(daysUntil('2026-10-01', TODAY)).toBe(-7)

  expect(countdown(null, TODAY, true)).toBeNull()
  expect(countdown('2026-10-20', TODAY, true)).toEqual({ text: 'Demo 20 October, in 12 days', isNear: false })
  expect(countdown('2026-10-20', TODAY, false)).toEqual({ text: 'Demo in 12 days', isNear: false })
  expect(countdown('2026-10-11', TODAY, false)).toEqual({ text: 'Demo in 3 days', isNear: true })
  expect(countdown('2026-10-09', TODAY, true)).toEqual({ text: 'Demo tomorrow, 9 October', isNear: true })
  expect(countdown(TODAY, TODAY, true)).toEqual({ text: 'Demo today', isNear: true })
  expect(countdown('2026-10-01', TODAY, true)).toEqual({ text: 'Demo was 1 October', isNear: false })
  expect(countdown('2026-10-01', TODAY, false)).toEqual({ text: 'Demo date passed', isNear: false })

  expect(describeDemoDate('', TODAY)).toBeNull()
  expect(describeDemoDate('20 October 2026', TODAY)).toEqual({ text: 'Tuesday 20 October 2026, in 12 days', isProblem: false })
  expect(describeDemoDate('9 October 2026', TODAY)).toEqual({ text: 'Friday 9 October 2026, tomorrow', isProblem: false })
  expect(describeDemoDate('soon', TODAY)?.isProblem).toBe(true)

  const ready = { ...EMPTY_FORM, customer: 'A', project: 'B' }
  expect(problemWith({ ...ready, demoDate: '20 October 2026' }, TODAY)).toBeNull()
  expect(problemWith({ ...ready, demoDate: '32 October 2026' }, TODAY)).toContain('could not read the demo date')
  expect(problemWith({ ...ready, demoDate: '1 October 2026' }, TODAY)).toContain('already passed')
  expect(problemWith({ ...ready, demoDate: '1 October 2026' })).toBeNull() // no today known: format only
})

test('buildProject stores the date as YYYY-MM-DD, the Instant Expert toggle, and never a banned dash', () => {
  const data = buildProject({ ...EMPTY_FORM, customer: `Acme ${EM} Freight`, project: `Ops ${EN} Hub`, demoDate: '20 Oct 2026' }, NOW, 600)
  const text = JSON.stringify(data)

  expect(text.includes(EM) || text.includes(EN)).toBe(false)
  expect(data.customer).toBe('Acme - Freight')
  expect(data.demoDate).toBe('2026-10-20')
  expect(data.artefacts).toMatchObject({ instantExpert: true })
  expect(buildProject({ ...EMPTY_FORM, customer: 'A', project: 'B' }, NOW, 600).demoDate).toBeNull()
  expect(Object.keys(buildProject(EMPTY_FORM, NOW, 600).stages as object)).toEqual(STAGE_ORDER)
})

test('buildProject writes autopilot by default, guided when it is off, and the files folder only when given', () => {
  const ready = { ...EMPTY_FORM, customer: 'A', project: 'B' }

  expect(buildProject(ready, NOW, 600).mode).toBe('autopilot')
  expect(buildProject({ ...ready, autopilot: false }, NOW, 600).mode).toBe('guided')
  expect(buildProject(ready, NOW, 600)).not.toHaveProperty('inputsFrom')
  expect(buildProject({ ...ready, inputsFrom: '  "C:\\Users\\me\\Downloads\\Acme"  ' }, NOW, 600).inputsFrom).toBe('C:\\Users\\me\\Downloads\\Acme')
})

test('summarise mirrors dcstate.normalise over twelve stages, and the lines read plainly', () => {
  const project = summarise(JSON.parse(projectJson(MID_BUILD, { forPdxBriefing: false }, '2026-10-20')), 1)

  expect(project?.stages).toHaveLength(12)
  expect(project?.stages.find(stage => stage.id === 'sizing')?.status).toBe('skipped')
  expect(project?.stages.find(stage => stage.id === 'briefing')?.status).toBe('skipped')
  expect(project?.stages.find(stage => stage.id === 'research')?.note).toBe('palette passes AA')
  expect(project?.demoDate).toBe('2026-10-20')
  expect(project?.done).toBe(5)
  expect(project === null || project === undefined ? '' : statusLine(project)).toBe('Demo: Prototype (6/10)')

  // No expert entry in an older file: it is still to do, and comes before Plan, as dcstate.next_stage says.
  const older = summarise(JSON.parse(projectJson({ setup: 'done', intake: 'done', research: 'done', plan: 'done', prototype: 'doing' })), 1)
  expect(older === null ? '' : statusLine(older)).toBe('Demo: Expert (4/11)')

  // Switched off, Expert is skipped and Plan is next.
  const noExpert = summarise(JSON.parse(projectJson({ setup: 'done', intake: 'done', research: 'done' }, { instantExpert: false })), 1)
  expect(noExpert?.stages.find(stage => stage.id === 'expert')?.status).toBe('skipped')
  expect(noExpert === null ? '' : statusLine(noExpert)).toBe('Demo: Plan (4/10)')

  // An explicit status stands even when its toggle is off; only "todo" turns into "skipped".
  const blocked = summarise(JSON.parse(projectJson({ setup: 'done', intake: 'blocked' })), 1)
  expect(blocked === null ? '' : statusLine(blocked)).toBe('Demo: Read inputs, waiting on you (2/11)')

  const finished = summarise(JSON.parse(projectJson(Object.fromEntries(STAGE_ORDER.map(id => [id, 'done'])))), 2)
  expect(finished === null ? '' : statusLine(finished)).toBe('Demo: every stage done (12/12)')

  // A demo date in another shape still reads; nonsense reads as none.
  expect(summarise({ demoDate: '20 October 2026' }, 1)?.demoDate).toBe('2026-10-20')
  expect(summarise({ demoDate: 'soon' }, 1)?.demoDate).toBeNull()
  expect(summarise('nope', 1)).toBeNull()
})

test('stage-done toasts quote the note', () => {
  const read = (stages: Record<string, StageValue>, artefacts: Record<string, boolean> = {}) => {
    const project = summarise(JSON.parse(projectJson(stages, artefacts)), 1)

    if (project === null) {
      throw new Error('summarise returned null')
    }

    return project
  }

  const before = read({ setup: 'done', intake: 'done', research: 'doing' })
  expect(doneToast(before, read({ setup: 'done', intake: 'done', research: { status: 'done', note: 'palette passes AA' } }))).toBe(
    'Research done: palette passes AA',
  )
  expect(doneToast(before, read({ setup: 'done', intake: 'done', research: 'done' }))).toBe('Research done. Next: Expert.')
  expect(doneToast(read({ setup: 'doing' }), read({ setup: 'done', intake: 'done', research: 'doing' }))).toBe(
    'Done: Set up and Read inputs. Next: Research.',
  )
  expect(doneToast(null, before)).toBeNull()
  expect(doneToast(before, before)).toBeNull()

  const allButLast = Object.fromEntries(STAGE_ORDER.map(id => [id, id === 'handover' ? 'doing' : 'done']))
  const all = { ...allButLast, handover: { status: 'done', note: 'Everything delivered.' } }
  expect(doneToast(read(allButLast), read(all))).toBe('Handover done: Everything delivered. Every stage is finished.')

  expect(shortNote('palette passes AA.')).toBe('palette passes AA')
  const long = shortNote('one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen')
  expect(long.length).toBeLessThanOrEqual(93)
  expect(long.endsWith('...')).toBe(true)
})

test('the next-step hint is calm and plain for every state', () => {
  const read = (stages: Record<string, StageValue>) => {
    const project = summarise(JSON.parse(projectJson(stages)), 1)

    if (project === null) {
      throw new Error('summarise returned null')
    }

    return project
  }

  const fresh = read({})
  expect(nextHint(fresh, false, false)).toBe('Next up: setting up the folder and checking the helpers.')
  expect(nextHint(read({ setup: 'done', intake: 'done', research: 'done' }), false, false)).toBe(
    'Next up: building the Instant Expert pack, so you sound like an industry insider.',
  )
  expect(nextHint(read({ setup: 'doing' }), false, false)).toBe(
    'In progress: setting up the folder and checking the helpers. Press Continue to carry on.',
  )
  expect(nextHint(read({ setup: 'doing' }), true, false)).toBe('Working on it: setting up the folder and checking the helpers.')
  expect(nextHint(read({ setup: 'blocked' }), false, false)).toBe('Set up is waiting on you. Press Continue and I will ask what it needs.')

  const done = read(Object.fromEntries(STAGE_ORDER.map(id => [id, 'done'])))
  expect(nextHint(done, false, true)).toBe('Everything is ready to hand over. Open studio to see it all in one place.')
  expect(nextHint(done, false, false)).toBe('Everything is ready to hand over. Press Status for a summary.')

  for (const stage of STAGE_ORDER) {
    const hint = nextHint(read(Object.fromEntries(STAGE_ORDER.slice(0, STAGE_ORDER.indexOf(stage)).map(id => [id, 'done']))), false, true)
    expect(hint.includes(EM) || hint.includes(EN)).toBe(false)
    expect(hint.length).toBeLessThan(100)
  }
})

test('the strip tiers and the countdown placement follow the width and height', () => {
  const project = summarise(JSON.parse(projectJson(MID_BUILD, { sizingWorkbook: true }, '2026-10-20')), 1)

  if (project === null) {
    throw new Error('summarise returned null')
  }

  expect(railTier(project, 140)).toBe('full')
  expect(railTier(project, 105)).toBe('full')
  expect(railTier(project, 104)).toBe('focus')
  expect(railTier(project, 58)).toBe('focus')
  expect(railTier(project, 57)).toBe('brief')

  expect(bandLayout(project, 140, 12, TODAY)).toMatchObject({
    tier: 'full', tail: '5/12 done', countdown: { text: 'Demo 20 October, in 12 days' }, titleCountdown: null, showCurrent: true, showHint: true,
  })
  // The strip is full at 120: the countdown moves beside the buttons.
  expect(bandLayout(project, 120, 12, TODAY, 41)).toMatchObject({ tier: 'full', countdown: null, titleCountdown: { text: 'Demo in 12 days' } })
  expect(bandLayout(project, 80, 12, TODAY)).toMatchObject({ tier: 'focus', countdown: { text: 'Demo in 12 days' } })
  expect(bandLayout(project, 140, 4, TODAY)).toMatchObject({ tier: 'full', showHint: false, showCurrent: true })
  expect(bandLayout(project, 140, 3, TODAY)).toMatchObject({ tier: 'focus', showHint: false, showCurrent: true })
  expect(bandLayout(project, 140, 2, TODAY)).toMatchObject({ tier: 'focus', showCurrent: false })
  expect(bandLayout(project, 30, 12, TODAY)).toMatchObject({ tier: 'brief', tail: '5/12 done', countdown: null })
  expect(bandLayout(project, 20, 12, TODAY)).toMatchObject({ tier: 'brief', tail: '5/12' })
})

test('the studio note names the rebuild, the browser pane and the fallback', () => {
  const note = noteFor(STUDIO_PROMPT)

  expect(note?.note).toContain('python _tools/studio/build_studio.py')
  expect(note?.note).toContain('preview_start')
  expect(note?.note).toContain('"studio"')
  expect(note?.note).toContain('default browser')
  expect(noteFor('something the person typed')).toBeNull()

  for (const prompt of [CONTINUE_PROMPT, STATUS_PROMPT, STUDIO_PROMPT, 'Set up my new demo for A (B) and start building it.']) {
    const text = JSON.stringify(noteFor(prompt))
    expect(text.includes(EM) || text.includes(EN)).toBe(false)
  }
})
