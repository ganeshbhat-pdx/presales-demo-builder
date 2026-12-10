/**
 * claude plugin test: the Research board (DESIGN.md section 16.1) on the
 * terminal and desktop surfaces: the pane drawn from a sample board.json, the
 * lines of board.jsonl streaming in, the band's Open research board button in
 * the right stages only, the rotating insight line and /demo-builder research. The
 * world beneath the plugin is answered from memory by the test's own hooks.
 * Every name and address in the sample is fictional (.example domains).
 */
import { describe, expect, mock, test } from 'claude-code/testing'
import type { On } from 'claude-code'

import {
  INSIGHT_MS,
  LENSES,
  RESEARCH_LABEL,
  RESEARCH_PANE_ID,
  RESEARCH_SHORT,
  STAGES,
  bandButtons,
  bandLayout,
  base64,
  boardState,
  clip,
  collateBoard,
  hasResearchStage,
  hexIn,
  inkOn,
  insightFor,
  insightOf,
  insightsFrom,
  lensLayout,
  barFill,
  paletteSvg,
  parseBoardLines,
  plural,
  researchDoneToast,
  splitInsight,
  summarise,
  swatchCells,
  touchesResearch,
} from './register.tsx'

const PLUGIN = 'demo-builder'
const CWD = 'C:/demos/harbourline'
const PROJECT_PATH = `${CWD}/.demo-builder/project.json`
const BOARD_PATH = `${CWD}/01_Research/board.json`
const LINES_PATH = `${CWD}/01_Research/board.jsonl`
const SURFACES = ['terminal', 'desktop'] as const
const NOW = Date.UTC(2026, 9, 9, 4, 30, 0)
const EM = String.fromCharCode(0x2014)
const EN = String.fromCharCode(0x2013)
const STAGE_ORDER = STAGES.map(stage => stage.id)

/** A query's `text` matches within a Text and its children; this pins one Text's own words exactly. */
const exact = (text: string): RegExp => new RegExp(`^${text.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')}$`)

// ------------------------------------------------------------ sample board

const at = (minute: number, second = 0): string => `2026-10-09T14:${String(minute).padStart(2, '0')}:${String(second).padStart(2, '0')}+10:00`

type Line = { ts: string; lens: string; kind: string; title: string; detail: string; sourceId: string | null; confidence: string }

/** Findings as the research skill appends them, oldest first. */
const LINES: Line[] = [
  { ts: at(2), lens: 'inputs', kind: 'source', title: 'Discovery call notes', detail: '00_Inputs/Discovery notes.md', sourceId: 'S-in1', confidence: 'high' },
  { ts: at(3), lens: 'customer', kind: 'source', title: 'Harbourline Freight: about us', detail: 'https://www.harbourline.example/about', sourceId: 'S-c1', confidence: 'high' },
  { ts: at(4), lens: 'customer', kind: 'fact', title: 'Family-owned regional carrier, three depots', detail: 'General freight and some dangerous goods.', sourceId: 'S-c1', confidence: 'high' },
  { ts: at(5), lens: 'industry', kind: 'source', title: 'Road freight outlook 2026', detail: 'https://freight-council.example/outlook-2026', sourceId: 'S-i1', confidence: 'high' },
  { ts: at(6), lens: 'industry', kind: 'term', title: 'Consignment note', detail: 'The paperwork that travels with freight from pickup to delivery.', sourceId: 'S-i1', confidence: 'high' },
  { ts: at(7), lens: 'industry', kind: 'kpi', title: 'On-time in full (OTIF)', detail: 'Share of deliveries that arrive on time with nothing missing.', sourceId: 'S-i1', confidence: 'high' },
  { ts: at(8), lens: 'processes', kind: 'process', title: 'Proof of delivery', detail: 'Driver captures a signature or photo at drop-off.', sourceId: 'S-p1', confidence: 'high' },
  { ts: at(9), lens: 'users', kind: 'quote', title: 'Just tell me the next drop and let me tap done', detail: 'A driver on an industry forum.', sourceId: 'S-u2', confidence: 'low' },
  { ts: at(10), lens: 'brand', kind: 'colour', title: '#0B3D5C', detail: 'Deep harbour blue: logo and headings.', sourceId: 'S-b1', confidence: 'high' },
  { ts: at(11), lens: 'brand', kind: 'colour', title: '#F2A900', detail: 'Signal amber: calls to action.', sourceId: 'S-b1', confidence: 'high' },
  { ts: at(12), lens: 'customer', kind: 'question', title: 'Do team leads approve overtime in the app or by phone?', detail: 'Shapes the approval step.', sourceId: null, confidence: 'medium' },
]

const lens = (id: string, sources: number, facts: number, status: string, minimum = 5) => {
  const spec = LENSES.find(each => each.id === id)

  return { id, label: spec?.label ?? id, sources, minimum, facts, status }
}

/** board.json as templates/research/board.py collates it, mid research. */
const BOARD = {
  schema: 1,
  updatedAt: at(12),
  lenses: [
    lens('customer', 6, 5, 'done'),
    lens('users', 3, 2, 'running'),
    lens('industry', 5, 9, 'done'),
    lens('processes', 2, 3, 'running'),
    lens('peers', 0, 0, 'waiting'),
    lens('technology', 1, 1, 'running'),
    lens('ux', 0, 0, 'waiting'),
    lens('brand', 2, 3, 'running'),
    lens('inputs', 1, 4, 'done', 1),
  ],
  counts: { sources: 24, facts: 13, terms: 9, processes: 4, kpis: 3, personas: 3, questions: 2, themes: 2 },
  themes: [
    {
      title: 'Visibility is the pain customers feel first',
      detail: 'Customers phone to ask where freight is; peers send tracking links.',
      lenses: ['users', 'peers', 'customer'],
      sourceIds: ['S-u1', 'S-r1', 'S-c2'],
    },
    {
      title: 'One live board replaces the roster spreadsheet',
      detail: 'Double bookings come from two people editing one sheet.',
      lenses: ['inputs', 'ux'],
      sourceIds: ['S-in1', 'S-x1'],
    },
  ],
  latest: LINES,
  terms: [{ title: 'Consignment note', detail: 'The paperwork that travels with freight.' }],
  processes: [{ title: 'Proof of delivery', detail: 'Signature or photo at drop-off.' }],
  palette: ['#0B3D5C', '#F2A900', '#e8eef2'],
  questions: ['Do team leads approve overtime in the app or by phone?'],
  insights: [
    'Term: consignment note: the paperwork that travels with freight',
    'Measure: OTIF: deliveries on time with nothing missing',
    'Process: proof of delivery: a signature or photo at drop-off',
  ],
}

const jsonl = (lines: readonly Line[]): string => lines.map(line => `${JSON.stringify(line)}\n`).join('')

type StageValue = string | { status: string; note?: string }

function projectJson(stages: Record<string, StageValue>): string {
  return JSON.stringify({
    schema: 1,
    customer: 'Harbourline Freight',
    project: 'Dispatch Modernisation',
    appName: 'Dispatch Hub',
    demoDate: null,
    artefacts: { sizingWorkbook: false },
    stages: Object.fromEntries(Object.entries(stages).map(([id, value]) => [id, typeof value === 'string' ? { status: value } : value])),
  })
}

const RESEARCHING: Record<string, StageValue> = { setup: 'done', intake: 'done', research: { status: 'doing', note: 'Eight lenses running' } }
const RESEARCHED: Record<string, StageValue> = { setup: 'done', intake: 'done', research: 'done', expert: 'done', plan: 'done' }
const BUILDING: Record<string, StageValue> = { ...RESEARCHED, prototype: { status: 'doing', note: 'Version 1 with the dispatch board' } }

// ------------------------------------------------------------------ world

type FileValue = string | { text: string; mtimeMs: number }

type World = {
  files: Map<string, { text: string; mtimeMs: number }>
  opened: string[]
  closed: string[]
  toasts: string[]
  submitted: string[]
  /** What the person has typed in the prompt box. */
  draft: { text: string }
  clock: ReturnType<typeof mock.clock>
  tick: () => number
}

const norm = (path: string): string => path.replace(/\\/g, '/')

function world(on: On, files: Record<string, FileValue>, placed: boolean[] = []): World {
  let stamp = 1000
  const clock = mock.clock(on, { now: NOW })
  const w: World = {
    files: new Map(Object.entries(files).map(([path, value]) => [norm(path), typeof value === 'string' ? { text: value, mtimeMs: stamp } : value])),
    opened: [],
    closed: [],
    toasts: [],
    submitted: [],
    draft: { text: '' },
    clock,
    tick: () => (stamp += 10_000),
  }

  mock.session(on)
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
  on('ui.status', () => ({ value: undefined }))
  on('ui.focus', () => ({}))
  on('prompt.read', () => ({ value: { text: w.draft.text, cursor: w.draft.text.length } }))
  on('prompt.submit', (_$, e) => {
    w.submitted.push(e.text)

    return { text: e.text }
  })
  on('turn.complete', (_$, e) => ({ text: e.answer }))

  return w
}

const band = (columns: number, isWorking = false, maxRows = 12) => ({
  plugin: PLUGIN,
  component: 'AbovePrompt' as const,
  props: { hasSurvey: false, isWorking, maxRows, bodyColumns: columns, scroll: { offset: 0, bodyRows: maxRows }, view: {} },
})

const researchPane = (columns: number) => ({
  plugin: PLUGIN,
  component: 'Pane' as const,
  requestId: RESEARCH_PANE_ID,
  props: { title: 'Research board', isFocused: false, bodyColumns: columns + 1, placement: 'dock' as const, scroll: { offset: 0, bodyRows: 40 }, view: {} },
})

const demoCommand = (args: string) => ({ command: 'demo-builder', args, origin: { kind: 'composer' as const }, presentation: { isFullscreen: true, columns: 160 } })

/** Reads a Raster's cells back: [codePoint, foreground, background] per cell. */
function decodeCells(cells: string): Array<[number, number, number]> {
  const alphabet = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/'
  const bytes: number[] = []

  for (let at = 0; at < cells.length; at += 4) {
    const chunk = cells.slice(at, at + 4)
    const n = chunk.split('').reduce((sum, char) => sum * 64 + Math.max(0, alphabet.indexOf(char)), 0)

    bytes.push((n >> 16) & 255)
    if (chunk[2] !== '=') bytes.push((n >> 8) & 255)
    if (chunk[3] !== '=') bytes.push(n & 255)
  }

  const u32 = (offset: number): number =>
    ((bytes[offset] ?? 0) | ((bytes[offset + 1] ?? 0) << 8) | ((bytes[offset + 2] ?? 0) << 16) | ((bytes[offset + 3] ?? 0) << 24)) >>> 0
  const out: Array<[number, number, number]> = []

  for (let offset = 0; offset + 12 <= bytes.length; offset += 12) {
    out.push([u32(offset), u32(offset + 4), u32(offset + 8)])
  }

  return out
}

// ------------------------------------------------------- surfaces, end to end

for (const surface of SURFACES) {
  describe(`the research board on the ${surface} surface`, () => {
    test('the pane draws the board from a sample board.json', async ($, on) => {
      const w = world(on, { [PROJECT_PATH]: projectJson(RESEARCHING), [BOARD_PATH]: JSON.stringify(BOARD) })

      await $.session.start({ cwd: CWD, surface, isInteractive: true })
      // Research is running, so the board is offered once, unasked; the engine seats it where it fits.
      expect(w.opened).toEqual([RESEARCH_PANE_ID])

      const ui = await $.ui.mount({ ...researchPane(72), surface })

      // Header: the customer and the calm running state.
      expect(await ui.find({ type: 'Text', text: 'Research board' })).toBeDefined()
      expect(await ui.find({ type: 'Text', text: 'Harbourline Freight' })).toBeDefined()
      expect((await ui.find({ type: 'Text', text: exact('◉ Researching') }))?.props).toMatchObject({ color: 'claude', bold: true })
      expect(await ui.find({ type: 'Text', text: '  ·  3 of 9 lenses done' })).toBeDefined()
      expect(await ui.find({ type: 'Text', text: '  ·  updated 14:12' })).toBeDefined()

      // Live counters.
      for (const [n, word] of [['24', ' sources'], ['13', ' facts'], ['9', ' terms'], ['4', ' processes'], ['2', ' questions']] as const) {
        expect((await ui.find({ type: 'Text', text: exact(n) }))?.props.bold).toBe(true)
        expect(await ui.find({ type: 'Text', text: word })).toBeDefined()
      }

      // A row per lens: label, a bar in the lens colour (sources against the minimum), the count and the status.
      for (const spec of LENSES) {
        expect(await ui.find({ type: 'Text', text: spec.label })).toBeDefined()
      }
      const bar = async (cells: number): Promise<unknown[]> =>
        (await ui.findAll({ type: 'Text', text: exact('━'.repeat(cells)) })).map(found => found.props.color).filter(color => color !== undefined)
      expect(await bar(15)).toEqual(['#4C8BF5', '#D29922', '#57A55A']) // full bars: the customer (6 of 5), the industry (5 of 5), your files (1 of 1)
      expect(await bar(9)).toEqual(['#A371F7']) // users: 3 of 5
      expect(await ui.find({ type: 'Text', text: exact('· 9 found') })).toBeDefined() // what the industry lens found
      expect(await ui.find({ type: 'Text', text: '  6/5' })).toBeDefined()
      expect(await ui.find({ type: 'Text', text: '  1/1' })).toBeDefined()
      expect((await ui.findAll({ type: 'Text', text: exact('● done') })).length).toBe(3)
      expect((await ui.findAll({ type: 'Text', text: exact('◉ searching') })).length).toBe(4)
      expect((await ui.findAll({ type: 'Text', text: '○ waiting' })).every(found => found.props.dimColor === true)).toBe(true)

      // The newest findings as cards, newest first: glyph, kind, title, lens tag, one line of detail.
      const titles = (await ui.findAll({ type: 'Text' })).map(found => found.text)
      const question = titles.indexOf('Do team leads approve overtime in the app or by phone?')
      const term = titles.indexOf('Consignment note')
      expect(question).toBeGreaterThan(-1)
      expect(term).toBeGreaterThan(question)
      expect(await ui.find({ type: 'Text', text: 'Term  ' })).toBeDefined()
      expect(await ui.find({ type: 'Text', text: exact('  ·  freight-council.example') })).toBeDefined() // a source is one line, its site after the title
      expect(titles).not.toContain('Harbourline Freight: about us') // eight cards at this width, newest first
      expect(await ui.find({ type: 'Text', text: 'A driver on an industry forum.  ·  unconfirmed' })).toBeDefined()
      // A colour card shows the colour as a chip with ink that reads on it, so any shade shows on any theme.
      expect((await ui.find({ type: 'Text', text: exact(' #F2A900 ') }))?.props).toMatchObject({ backgroundColor: '#F2A900', color: '#161616' })
      expect((await ui.find({ type: 'Text', text: exact(' #0B3D5C ') }))?.props).toMatchObject({ backgroundColor: '#0B3D5C', color: '#FFFFFF' })
      const tags = await ui.findAll({ type: 'Text', text: exact('industry') })
      expect(tags.length).toBe(3) // the term, the measure and the outlook source
      expect(tags.every(found => found.props.color === '#D29922')).toBe(true)

      // Emerging themes, with the lenses that agree and how many sources back them.
      expect(await ui.find({ type: 'Text', text: 'Visibility is the pain customers feel first' })).toBeDefined()
      expect(await ui.find({ type: 'Text', text: ' users, peers, customer  ·  3 sources' })).toBeDefined()

      // Palette swatches: a Raster of colour chips on the terminal, an SVG on the desktop.
      if (surface === 'terminal') {
        const raster = await ui.find({ type: 'Raster', key: 'palette-0' })
        expect(raster?.props).toMatchObject({ columns: 29, rows: 3 })
        const cells = decodeCells(String(raster?.props.cells ?? ''))
        expect(cells).toHaveLength(29 * 3)
        expect(cells[0]).toEqual([0x2584, 0x0b3d5c, 0x01000000]) // the first chip's top rim
        expect(cells[29 + 1]).toEqual([0x23, 0xffffff, 0x0b3d5c]) // "#" in white on deep blue
        expect(await ui.find({ type: 'Svg' })).toBeUndefined()
      } else {
        const svg = await ui.find({ type: 'Svg' })
        expect(svg?.props.alt).toBe('Colours seen: #0B3D5C, #F2A900, #E8EEF2')
        expect(String(svg?.props.source)).toContain('fill="#0B3D5C"')
        expect(String(svg?.props.source)).toContain('fill="#161616"') // dark ink on the light chips
        expect(await ui.find({ type: 'Raster' })).toBeUndefined()
      }

      // Narrow, it still draws: shorter labels, no lens tags beside the cards.
      await ui.unmount()
      const narrow = await $.ui.mount({ ...researchPane(40), surface })
      expect(await narrow.find({ type: 'Text', text: '◉ Researching' })).toBeDefined()
      expect(await narrow.find({ type: 'Text', text: exact('industry') })).toBeUndefined()
      expect(w.submitted).toHaveLength(0)
    })

    test('findings appended to board.jsonl stream in before board.py collates them', async ($, on) => {
      const w = world(on, {
        [PROJECT_PATH]: projectJson(RESEARCHING),
        [BOARD_PATH]: { text: JSON.stringify(BOARD), mtimeMs: 1000 },
        [LINES_PATH]: {
          text: jsonl([...LINES, { ts: at(13), lens: 'ux', kind: 'source', title: 'Designing dispatch boards that scale', detail: 'https://ux-patterns.example/dispatch-boards', sourceId: 'S-x1', confidence: 'high' }]),
          mtimeMs: 2000,
        },
      })

      on('tool.call', (_$, e) => {
        // The research skill appends one more finding.
        const before = w.files.get(LINES_PATH)?.text ?? ''
        const line: Line = { ts: at(14), lens: 'ux', kind: 'fact', title: 'Best boards show jobs as cards dragged onto a driver', detail: 'Conflicts shown before the drop.', sourceId: 'S-x1', confidence: 'high' }
        w.files.set(LINES_PATH, { text: before + jsonl([line]), mtimeMs: w.tick() })

        return { result: { stdout: String(e.tool), stderr: '', interrupted: false } as never }
      })

      await $.session.start({ cwd: CWD, surface, isInteractive: true })
      const ui = await $.ui.mount({ ...researchPane(72), surface })

      // The lines are newer than board.json: the newest card is from them, and UX has started.
      const first = await ui.find({ type: 'Text', text: exact('Designing dispatch boards that scale') })
      expect(first).toBeDefined()
      expect(first?.props.bold).toBeUndefined() // the first read marks nothing new
      expect(await ui.find({ type: 'Text', text: 'ux-patterns.example' })).toBeDefined()
      expect((await ui.findAll({ type: 'Text', text: exact('◉ searching') })).length).toBe(5)
      // Counts never go backwards: board.json said 24 sources.
      expect(await ui.find({ type: 'Text', text: '24' })).toBeDefined()

      await $.tool.call({ tool: 'Bash', command: 'python -c "..." >> 01_Research/board.jsonl' })

      const arrived = await ui.find({ type: 'Text', text: exact('Best boards show jobs as cards dragged onto a driver') })
      expect(arrived?.props.bold).toBe(true) // new since the last read
      expect((await ui.find({ type: 'Text', text: exact('Designing dispatch boards that scale') }))?.props.bold).toBeUndefined()
      const titles = (await ui.findAll({ type: 'Text' })).map(found => found.text)
      expect(titles.indexOf('Best boards show jobs as cards dragged onto a driver')).toBeLessThan(titles.indexOf('Designing dispatch boards that scale'))
      expect(w.toasts).toHaveLength(0)
    })

    test('Open research board appears only while research or the Instant Expert is in hand or done', async ($, on) => {
      // The unasked offer lands on a narrow terminal (closed again); the person's press is placed.
      const w = world(on, { [PROJECT_PATH]: projectJson({ setup: 'done', intake: 'doing' }) }, [false, true])

      on('tool.call', (_$, e) => {
        // dc.py moves the stages on.
        const command = String((e as { command?: unknown }).command ?? '')
        const stages = command.includes('research doing') ? RESEARCHING : command.includes('research done') ? { ...RESEARCHED, expert: 'doing', plan: 'todo' } : BUILDING
        w.files.set(PROJECT_PATH, { text: projectJson(stages), mtimeMs: w.tick() })

        return { result: { stdout: 'ok', stderr: '', interrupted: false } as never }
      })

      await $.session.start({ cwd: CWD, surface, isInteractive: true })
      const ui = await $.ui.mount({ ...band(140), surface })

      // Reading inputs: no research yet, no button.
      expect(await ui.find({ type: 'Button', key: 'research' })).toBeUndefined()

      // Research starts: offered once, unasked; where it would wait undrawn it is closed again.
      await $.tool.call({ tool: 'Bash', command: 'python _tools/scaffold/dc.py stage research doing' })
      expect(w.opened).toEqual([RESEARCH_PANE_ID])
      expect(w.closed).toEqual([RESEARCH_PANE_ID])

      // The button appears, and stays while a turn runs (it opens a pane and submits nothing), beside
      // the band's Pause while research is in hand (DESIGN.md 17.3).
      expect((await ui.find({ type: 'Button', key: 'research' }))?.props.label).toBe(RESEARCH_LABEL)
      const working = await $.ui.mount({ ...band(140, true), surface })
      expect((await working.findAll({ type: 'Button' })).map(button => button.key)).toEqual(['pause', 'research'])

      // Research done with the Instant Expert in hand, then the prototype: it stays, never offered again.
      await $.tool.call({ tool: 'Bash', command: 'python _tools/scaffold/dc.py stage research done' })
      expect(await ui.find({ type: 'Button', key: 'research' })).toBeDefined()
      await $.tool.call({ tool: 'Bash', command: 'python _tools/scaffold/dc.py stage prototype doing' })
      expect(await ui.find({ type: 'Button', key: 'research' })).toBeDefined()
      expect(w.opened).toHaveLength(1)

      // Tight: the short label, then none (/demo-builder research still works there).
      const tight = await $.ui.mount({ ...band(60), surface })
      expect((await tight.find({ type: 'Button', key: 'research' }))?.props.label).toBe(RESEARCH_SHORT)
      const tiny = await $.ui.mount({ ...band(50), surface })
      expect(await tiny.find({ type: 'Button', key: 'research' })).toBeUndefined()

      // Pressed: the pane opens, nothing is submitted, and the band stops offering it while it is open.
      await ui.press({ key: 'research' })
      expect(w.opened).toEqual([RESEARCH_PANE_ID, RESEARCH_PANE_ID])
      expect(w.submitted).toHaveLength(0)
      expect(await ui.find({ type: 'Button', key: 'research' })).toBeUndefined()
      expect((await ui.findAll({ type: 'Button' })).map(button => button.key)).toEqual(['continue', 'status'])
    })

    test('the insight line rotates every 9 seconds, never faster, and holds while the person types', async ($, on) => {
      const w = world(on, { [PROJECT_PATH]: projectJson(BUILDING), [BOARD_PATH]: JSON.stringify(BOARD) })

      await $.session.start({ cwd: CWD, surface, isInteractive: true })
      const ui = await $.ui.mount({ ...band(140), surface })
      const shown = async (): Promise<string | undefined> => (await ui.find({ type: 'Text', text: /^(consignment note|OTIF|proof of delivery):/ }))?.text

      expect((await ui.find({ type: 'Text', text: exact('✦ ') }))?.props.color).toBe('suggestion')
      expect((await ui.find({ type: 'Text', text: exact('Term: ') }))?.props.color).toBe('suggestion')
      expect(await shown()).toBe('consignment note: the paperwork that travels with freight')

      await w.clock.advance(INSIGHT_MS - 1)
      expect(await shown()).toBe('consignment note: the paperwork that travels with freight')
      await w.clock.advance(1)
      expect(await shown()).toBe('OTIF: deliveries on time with nothing missing')
      expect(await ui.find({ type: 'Text', text: 'Measure: ' })).toBeDefined()

      // Typing: the line holds still.
      w.draft.text = 'make the dispatch board'
      await w.clock.advance(INSIGHT_MS)
      expect(await shown()).toBe('OTIF: deliveries on time with nothing missing')
      w.draft.text = ''
      await w.clock.advance(INSIGHT_MS)
      expect(await shown()).toBe('proof of delivery: a signature or photo at drop-off')
      await w.clock.advance(INSIGHT_MS)
      expect(await shown()).toBe('consignment note: the paperwork that travels with freight') // round again

      // A short band drops the hint first, then the insight; the strip and the stage stay.
      const short = await $.ui.mount({ ...band(140, false, 5), surface })
      expect(await short.find({ type: 'Text', text: /^In progress:/ })).toBeUndefined()
      expect(await short.find({ type: 'Text', text: '✦ ' })).toBeDefined()
      const shorter = await $.ui.mount({ ...band(140, false, 4), surface })
      expect(await shorter.find({ type: 'Text', text: '✦ ' })).toBeUndefined()
      expect(await shorter.find({ type: 'Text', text: '◉ Prototype' })).toBeDefined()
    })

    test('no stage in hand, or no insights, means no insight line', async ($, on) => {
      const w = world(on, { [PROJECT_PATH]: projectJson(RESEARCHED), [BOARD_PATH]: JSON.stringify(BOARD) })

      await $.session.start({ cwd: CWD, surface, isInteractive: true })
      const idle = await $.ui.mount({ ...band(140), surface })
      expect(await idle.find({ type: 'Text', text: '✦ ' })).toBeUndefined()

      w.files.set(PROJECT_PATH, { text: projectJson(BUILDING), mtimeMs: w.tick() })
      w.files.set(BOARD_PATH, { text: JSON.stringify({ ...BOARD, insights: [], latest: [], terms: [], processes: [] }), mtimeMs: w.tick() })
      await $.turn.complete({ answer: '', durationMs: 5, isAborted: false, turnId: 't1', reason: 'answer' })
      const quiet = await $.ui.mount({ ...band(140), surface })
      expect(await quiet.find({ type: 'Text', text: '◉ Prototype' })).toBeDefined()
      expect(await quiet.find({ type: 'Text', text: '✦ ' })).toBeUndefined()
    })

    test('/demo-builder research opens the board at any width and says what it found', async ($, on) => {
      const w = world(on, { [PROJECT_PATH]: projectJson(RESEARCHED), [BOARD_PATH]: JSON.stringify(BOARD) })

      await $.session.start({ cwd: CWD, surface, isInteractive: true })
      expect(w.opened).toHaveLength(0) // research is done: nothing is offered unasked

      const ran = await $.command.run(demoCommand('research'))
      expect(ran.text).toBe('The research board is open: 24 sources, 13 facts and 9 terms in all.')
      expect(w.opened).toEqual([RESEARCH_PANE_ID])

      const ui = await $.ui.mount({ ...researchPane(72), surface })
      expect((await ui.find({ type: 'Text', text: exact('● Research done') }))?.props).toMatchObject({ color: 'success', bold: true })
      // Lenses the board still called running are finished once the research stage is; ones never started were not covered.
      expect(await ui.find({ type: 'Text', text: '◉ searching' })).toBeUndefined()
      expect((await ui.findAll({ type: 'Text', text: exact('◌ not covered') })).length).toBe(2)
      expect(await ui.find({ type: 'Text', text: '○ waiting' })).toBeUndefined()

      // Plain /demo-builder still answers where the demo is up to.
      const plain = await $.command.run(demoCommand(''))
      expect(plain.text).toContain('Now at Prototype')
      expect(plain.text).toContain('/demo-builder research shows the research board.')
    })

    test('research finishing toasts what the board found', async ($, on) => {
      const w = world(on, { [PROJECT_PATH]: projectJson(RESEARCHING), [BOARD_PATH]: JSON.stringify(BOARD) })

      on('tool.call', () => {
        w.files.set(PROJECT_PATH, { text: projectJson({ ...RESEARCHING, research: { status: 'done', note: 'Nine lenses, 24 sources' } }), mtimeMs: w.tick() })

        return { result: { stdout: 'ok', stderr: '', interrupted: false } as never }
      })

      await $.session.start({ cwd: CWD, surface, isInteractive: true })
      await $.tool.call({ tool: 'Bash', command: 'python _tools/scaffold/dc.py stage research done --note "Nine lenses, 24 sources"' })
      expect(w.toasts).toEqual(['Research done: 24 sources, 13 facts, 9 terms'])
    })
  })
}

// ---------------------------------------------------------------- guards

test('unasked on a narrow terminal, the board is closed again and never offered twice', async ($, on) => {
  const w = world(on, { [PROJECT_PATH]: projectJson(RESEARCHING), [BOARD_PATH]: JSON.stringify(BOARD) }, [false])

  await $.session.start({ cwd: CWD, surface: 'terminal', isInteractive: true })
  expect(w.opened).toEqual([RESEARCH_PANE_ID])
  expect(w.closed).toEqual([RESEARCH_PANE_ID])

  // A hot reload runs session.start again: still once.
  await $.session.start({ cwd: CWD, surface: 'terminal', isInteractive: true })
  expect(w.opened).toEqual([RESEARCH_PANE_ID])

  // The band carries the way in.
  const ui = await $.ui.mount({ ...band(100, true), surface: 'terminal' })
  expect(await ui.find({ type: 'Button', key: 'research' })).toBeDefined()
})

test('/demo-builder research in a folder with no project says so and opens nothing', async ($, on) => {
  const w = world(on, {})

  await $.session.start({ cwd: CWD, surface: 'terminal', isInteractive: true })
  w.opened.length = 0 // the onboarding pane, offered for the empty folder
  const ran = await $.command.run(demoCommand('research'))
  expect(ran.text).toContain('There is no demo project in this folder yet')
  expect(w.opened).toHaveLength(0)
})

test('before any research the board shows the nine lenses waiting and says what will come', async ($, on) => {
  world(on, { [PROJECT_PATH]: projectJson({ setup: 'done', intake: 'done' }) })

  await $.session.start({ cwd: CWD, surface: 'desktop', isInteractive: true })
  const ui = await $.ui.mount({ ...researchPane(72), surface: 'desktop' })
  expect(await ui.find({ type: 'Text', text: '○ Research has not started yet' })).toBeDefined()
  expect((await ui.findAll({ type: 'Text', text: exact('○ waiting') })).length).toBe(9)
  expect(await ui.find({ type: 'Text', text: /each lens reports here as it goes/ })).toBeDefined()
  expect(await ui.find({ type: 'Svg' })).toBeUndefined()
})

test('a damaged board.json keeps the last good board, and the lines stand in when they can', async ($, on) => {
  const w = world(on, { [PROJECT_PATH]: projectJson(RESEARCHING), [BOARD_PATH]: JSON.stringify(BOARD) })

  await $.session.start({ cwd: CWD, surface: 'terminal', isInteractive: true })
  w.files.set(BOARD_PATH, { text: '{"schema": 1, "lenses": [', mtimeMs: w.tick() })
  await $.turn.complete({ answer: '', durationMs: 5, isAborted: false, turnId: 't1', reason: 'answer' })
  const ui = await $.ui.mount({ ...researchPane(72), surface: 'terminal' })
  expect(await ui.find({ type: 'Text', text: '24' })).toBeDefined()

  w.files.set(LINES_PATH, { text: `${jsonl(LINES.slice(0, 3))}{"ts": "2026-10-09T14:1`, mtimeMs: w.tick() })
  await $.turn.complete({ answer: '', durationMs: 5, isAborted: false, turnId: 't2', reason: 'answer' })
  expect(await ui.find({ type: 'Text', text: 'Family-owned regional carrier, three depots' })).toBeDefined()
  expect(await ui.find({ type: 'Text', text: exact('Consignment note') })).toBeUndefined()
})

// ------------------------------------------------------------ pure helpers

test('board.jsonl lines parse tolerantly: a line cut mid-write and junk are skipped', () => {
  const text = `${jsonl(LINES.slice(0, 2))}not json\n{"kind": "fact"}\n${JSON.stringify({ ...LINES[2], title: `Regional ${EM} carrier`, confidence: 'certain' })}\n{"ts": "2026`
  const lines = parseBoardLines(text)

  expect(lines).toHaveLength(3)
  expect(lines[2]?.title).toBe('Regional - carrier')
  expect(lines[2]?.confidence).toBe('medium')
  expect(lines[0]?.sourceId).toBe('S-in1')
})

test('collateBoard reads board.json, the lines, or nothing at all, and never shows a banned dash', () => {
  const empty = collateBoard(null, null, '', 's')
  expect(empty.lenses.map(each => each.id)).toEqual(LENSES.map(each => each.id))
  expect(empty.lenses.every(each => each.status === 'waiting')).toBe(true)
  expect(empty.counts.sources).toBe(0)
  expect(empty.insights).toEqual([])

  const junk = collateBoard({ lenses: 'x', counts: 5, themes: [1, null, { title: '' }], latest: [null], palette: [7, '#abc', '#ABC', 'red'], insights: [3] }, null, '', 's')
  expect(junk.themes).toEqual([])
  expect(junk.palette).toEqual(['#AABBCC'])
  expect(junk.insights).toEqual([])

  const board = collateBoard(BOARD, null, '', 's')
  expect(board.from).toBe('board')
  expect(board.lenses.find(each => each.id === 'inputs')).toEqual({ id: 'inputs', label: 'Your files', sources: 1, minimum: 1, facts: 4, status: 'done' })
  expect(board.latest[0]?.title).toBe('Do team leads approve overtime in the app or by phone?')
  expect(board.latest).toHaveLength(LINES.length)
  expect(board.themes[0]?.sources).toBe(3)
  expect(board.palette).toEqual(['#0B3D5C', '#F2A900', '#E8EEF2'])
  expect(board.insights).toEqual(BOARD.insights)

  // From the lines alone: counts, lens progress, newest first, insights made from the findings.
  const lines = collateBoard(null, parseBoardLines(jsonl(LINES)), at(9), 's')
  expect(lines.from).toBe('lines')
  expect(lines.counts).toMatchObject({ sources: 3, facts: 1, terms: 1, processes: 1, kpis: 1, questions: 1 })
  expect(lines.lenses.find(each => each.id === 'industry')).toMatchObject({ sources: 1, facts: 2, status: 'running' })
  expect(lines.lenses.find(each => each.id === 'peers')?.status).toBe('waiting')
  expect(lines.latest.filter(each => each.isNew).map(each => each.ts)).toEqual([at(12), at(11), at(10)])
  expect(lines.palette).toEqual(['#0B3D5C', '#F2A900'])
  expect(lines.insights).toEqual([
    'Term: Consignment note: the paperwork that travels with freight from pickup to delivery.',
    'Measure: On-time in full (OTIF): share of deliveries that arrive on time with nothing...',
    'Process: Proof of delivery: driver captures a signature or photo at drop-off.',
    'Fact: Family-owned regional carrier, three depots',
  ])
  expect(lines.insights.every(each => each.length <= 90)).toBe(true)

  // Both: the lines are newer, but counts never go backwards and board.json's finished lenses stay finished.
  const both = collateBoard(BOARD, parseBoardLines(jsonl(LINES)), '', 's')
  expect(both.counts.sources).toBe(24)
  expect(both.lenses.find(each => each.id === 'customer')).toMatchObject({ sources: 6, status: 'done' })
  expect(both.insights).toEqual(BOARD.insights)

  const dashed = collateBoard({ ...BOARD, insights: [`Term: linehaul ${EN} the long leg`], themes: [{ title: `A ${EM} B`, lenses: [] }] }, null, '', 's')
  const text = JSON.stringify(dashed)
  expect(text.includes(EM) || text.includes(EN)).toBe(false)
})

test('insights read the way DESIGN.md 16.1 writes them, and rotate through every kind', () => {
  expect(insightOf('term', 'consignment note', 'The paperwork that travels with freight')).toBe('Term: consignment note: the paperwork that travels with freight')
  expect(insightOf('kpi', 'OTIF', 'Share of deliveries on time')).toBe('Measure: OTIF: share of deliveries on time')
  expect(insightOf('fact', 'Three depots', 'ignored')).toBe('Fact: Three depots')
  expect(insightOf('source', 'A', 'B')).toBeNull()
  expect(insightOf('term', 'GPS', 'GPS fixes every minute')).toBe('Term: GPS: GPS fixes every minute')

  const mixed = insightsFrom([
    { kind: 'term', title: 'A', detail: 'x' },
    { kind: 'term', title: 'B', detail: 'x' },
    { kind: 'fact', title: 'C', detail: '' },
    { kind: 'kpi', title: 'D', detail: 'x' },
    { kind: 'quote', title: 'E', detail: '', confidence: 'low' },
  ])
  expect(mixed).toEqual(['Term: A: x', 'Measure: D: x', 'Fact: C', 'Term: B: x'])
  expect(clip('one two three four five six seven', 20)).toBe('one two three...')
  expect(clip('short', 20)).toBe('short')
  expect(splitInsight('Term: consignment note: paperwork')).toEqual({ lead: 'Term:', rest: 'consignment note: paperwork' })
  expect(splitInsight('no lead here')).toEqual({ lead: '', rest: 'no lead here' })
})

test('the insight line shows only while a stage is in hand, and wraps around', () => {
  const research = collateBoard(BOARD, null, '', 's')
  const building = summarise(JSON.parse(projectJson(BUILDING)), 1)
  const idle = summarise(JSON.parse(projectJson(RESEARCHED)), 1)

  expect(insightFor(building, research, 0)).toBe(BOARD.insights[0])
  expect(insightFor(building, research, 4)).toBe(BOARD.insights[1])
  expect(insightFor(building, research, -1)).toBe(BOARD.insights[2])
  expect(insightFor(idle, research, 0)).toBeNull()
  expect(insightFor(building, null, 0)).toBeNull()
  expect(INSIGHT_MS).toBe(9000)
})

test('the band button follows the stages and the room the title needs', () => {
  const read = (stages: Record<string, StageValue>) => {
    const project = summarise(JSON.parse(projectJson(stages)), 1)

    if (project === null) {
      throw new Error('summarise returned null')
    }

    return project
  }

  expect(hasResearchStage(read({ setup: 'done', intake: 'done' }))).toBe(false)
  expect(hasResearchStage(read(RESEARCHING))).toBe(true)
  expect(hasResearchStage(read({ setup: 'done', intake: 'done', research: 'skipped', expert: 'doing' }))).toBe(true)
  expect(hasResearchStage(read(BUILDING))).toBe(true)

  const project = read(BUILDING)
  expect(bandButtons(project, 140, false, true, true).research).toBe(RESEARCH_LABEL)
  expect(bandButtons(project, 140, false, true, false).research).toBeNull()
  expect(bandButtons(project, 100, false, true, true).research).toBe(RESEARCH_SHORT) // the title keeps the project's name
  expect(bandButtons(project, 60, false, false, true).research).toBe(RESEARCH_SHORT)
  expect(bandButtons(project, 50, false, false, true).research).toBeNull()
  expect(bandButtons(project, 80, true, true, true)).toEqual({ go: false, studio: false, status: false, research: RESEARCH_LABEL })
  expect(bandButtons(project, 60, true, true, true).research).toBe(RESEARCH_SHORT)

  // The insight line is drawn last and dropped after the hint when the band is short.
  expect(bandLayout(project, 140, 12, '2026-10-09', 0, true)).toMatchObject({ tier: 'full', showHint: true, showInsight: true })
  expect(bandLayout(project, 140, 5, '2026-10-09', 0, true)).toMatchObject({ tier: 'full', showHint: false, showInsight: true })
  expect(bandLayout(project, 140, 4, '2026-10-09', 0, true)).toMatchObject({ tier: 'full', showHint: false, showInsight: false })
  expect(bandLayout(project, 140, 3, '2026-10-09', 0, true)).toMatchObject({ tier: 'focus', showInsight: false, showCurrent: true })
  expect(bandLayout(project, 140, 12, '2026-10-09')).toMatchObject({ showInsight: false })
})

test('the toast, the header state and the lens bars read plainly', () => {
  const read = (stages: Record<string, StageValue>) => summarise(JSON.parse(projectJson(stages)), 1)
  const research = collateBoard(BOARD, null, '', 's')
  const after = read({ ...RESEARCHING, research: 'done' })

  expect(after === null ? null : researchDoneToast(read(RESEARCHING), after, research)).toBe('Research done: 24 sources, 13 facts, 9 terms')
  expect(after === null ? null : researchDoneToast(after, after, research)).toBeNull()
  expect(after === null ? null : researchDoneToast(read(RESEARCHING), after, null)).toBeNull()
  const one = { ...research, counts: { ...research.counts, sources: 1, facts: 1, terms: 1 } }
  expect(after === null ? null : researchDoneToast(read(RESEARCHING), after, one)).toBe('Research done: 1 source, 1 fact, 1 term')
  expect(plural(2, 'process', 'processes')).toBe('2 processes')

  expect(boardState(read(RESEARCHING), research)).toEqual({ look: 'running', text: 'Researching', aside: '3 of 9 lenses done' })
  expect(boardState(read(RESEARCHING), null).aside).toBe('waiting for the first findings')
  expect(boardState(read({ ...RESEARCHED, expert: 'doing', plan: 'todo' }), research).text).toBe('Building the Instant Expert')
  expect(boardState(read(RESEARCHED), research)).toEqual({ look: 'done', text: 'Research done', aside: '24 sources, 13 facts' })
  expect(boardState(read({ setup: 'done', intake: 'done', research: 'blocked' }), research).look).toBe('blocked')

  expect(barFill(0, 5, 20)).toBe(0)
  expect(barFill(1, 5, 20)).toBe(4)
  expect(barFill(9, 5, 20)).toBe(20)
  expect(barFill(1, 0, 20)).toBe(20)
  expect(barFill(1, 50, 20)).toBe(1) // any start shows
  expect(lensLayout(78)).toEqual({ label: 25, bar: 21, count: 5, found: true })
  expect(lensLayout(72)).toEqual({ label: 25, bar: 15, count: 5, found: true })
  expect(lensLayout(60)).toEqual({ label: 18, bar: 21, count: 5, found: false })
  for (const width of [30, 40, 56, 60, 64, 72, 78, 100]) {
    const layout = lensLayout(width)
    expect(layout.label + layout.bar + layout.count + 13 + 3 + (layout.found ? 11 : 0) <= Math.max(width, 4 + 13 + 5 + 13 + 3)).toBe(true)
  }
  expect(lensLayout(40).bar).toBeGreaterThanOrEqual(4)

  for (const spec of LENSES) {
    expect(spec.color).toMatch(/^#[0-9A-F]{6}$/)
  }
})

test('swatches: base64 with no runtime help, Raster cells, SVG chips and readable ink', () => {
  expect(base64(Uint8Array.of(77, 97, 110))).toBe('TWFu')
  expect(base64(Uint8Array.of(77, 97))).toBe('TWE=')
  expect(base64(Uint8Array.of(77))).toBe('TQ==')
  expect(base64(new Uint8Array(0))).toBe('')

  const grid = swatchCells(['#0B3D5C', '#F2A900'])
  expect(grid).toMatchObject({ columns: 19, rows: 3 })
  const cells = decodeCells(grid.cells)
  expect(cells).toHaveLength(19 * 3)
  expect(cells[9]).toEqual([0x20, 0x01000000, 0x01000000]) // the gap between chips
  expect(cells[19 + 10 + 1]).toEqual([0x23, 0x161616, 0xf2a900]) // "#" in dark ink on amber
  expect(cells[2 * 19]).toEqual([0x2580, 0x0b3d5c, 0x01000000]) // the bottom rim

  expect(inkOn('#0B3D5C')).toBe('#FFFFFF')
  expect(inkOn('#F2A900')).toBe('#161616')
  expect(inkOn('#E8EEF2')).toBe('#161616')
  expect(hexIn('Deep blue #0b3d5c here')).toBe('#0B3D5C')
  expect(hexIn('#abc')).toBe('#AABBCC')
  expect(hexIn('#12345678')).toBeNull()
  expect(hexIn('no colour')).toBeNull()

  const svg = paletteSvg(['#0B3D5C', '#F2A900', '#E8EEF2'], 2)
  expect(svg).toMatchObject({ width: 192, height: 88 })
  expect(svg.source.startsWith('<svg xmlns="http://www.w3.org/2000/svg"')).toBe(true)
  expect(svg.source).not.toContain('<script')
  expect(svg.source.match(/<rect /g)?.length).toBe(3)
})

test('the tool calls that touch the board are the ones that name it', () => {
  expect(touchesResearch({ tool: 'Bash', command: 'python _tools/research/board.py' })).toBe(true)
  expect(touchesResearch({ tool: 'Bash', command: 'echo "{}" >> 01_Research/board.jsonl' })).toBe(true)
  expect(touchesResearch({ tool: 'Write', file_path: 'C:\\demos\\h\\01_Research\\research.md' })).toBe(true)
  expect(touchesResearch({ tool: 'Bash', command: 'python _tools/studio/build_studio.py' })).toBe(false)
  expect(touchesResearch({ tool: 'Read', file_path: 7 })).toBe(false)
  expect(STAGE_ORDER).toContain('research')
})

test('a lens counts what it found the way board.py writes it, so the number holds still between collations', () => {
  // board.py writes each lens's `findings` (everything but sources) beside `facts` (facts and quotes alone).
  const found: Line[] = ['fact', 'quote', 'term', 'process', 'kpi', 'persona'].map((kind, n) => ({
    ts: at(20 + n), lens: 'inputs', kind, title: `Finding ${n}`, detail: '', sourceId: 'S-in1', confidence: 'high',
  }))
  const lines = parseBoardLines(jsonl([LINES[0] as Line, ...found]))
  const board = { lenses: [{ id: 'inputs', label: 'Their files', sources: 1, minimum: 1, facts: 2, findings: 6, status: 'done' }] }

  expect(collateBoard(board, null, '', 's').lenses[0]?.facts).toBe(6)
  expect(collateBoard(board, lines, '', 's').lenses[0]?.facts).toBe(6)
  expect(collateBoard({ lenses: [{ id: 'inputs', facts: 4 }] }, null, '', 's').lenses[0]?.facts).toBe(4) // a board.json from before findings
})
