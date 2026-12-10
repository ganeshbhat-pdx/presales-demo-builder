#!/usr/bin/env node
// Demo Builder: classic SessionStart hook (docs/DESIGN.md section 12; the
// twelve stages of docs/DESIGN-v2.md section A).
//
// Reads the hook's JSON from stdin and tells Claude where the folder stands:
//   - a demo project (.demo-builder/project.json): five lines of context
//     (customer with the project type and engagement type, project and demo
//     date, current stage, next step, read feedback.md); while a refine loop
//     is open (.demo-builder/refine.jsonl, read by refine_log.py's rule) the
//     next step is that loop, through demo-builder:refine (DESIGN.md 17.2);
//   - an empty folder, or one holding only customer files: one line
//     suggesting /demo-builder:new-demo;
//   - anything else: prints nothing.
// Plain node, no dependencies. Never throws; always exits 0.

import { readdirSync, readFileSync, statSync } from 'node:fs'
import { join } from 'node:path'

const STAGES = [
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
const STATUSES = new Set(['todo', 'doing', 'done', 'skipped', 'blocked'])
// As dcstate.DEFAULT_ARTEFACTS.
const DEFAULT_ARTEFACTS = {
  prototype: true, demoScript: true, runSheet: true, forPdxBriefing: true, instantExpert: true, brd: true, sizingWorkbook: false,
}
const MONTHS = [
  'January', 'February', 'March', 'April', 'May', 'June',
  'July', 'August', 'September', 'October', 'November', 'December',
]
const STATUS_WORDS = { todo: 'not started', doing: 'in progress', blocked: 'blocked' }
// As dcstate.ENGAGEMENT_TYPES labels (DESIGN.md 18).
const ENGAGEMENT_LABELS = {
  'outsystems-odc': 'OutSystems Developer Cloud (ODC)',
  'outsystems-o11': 'OutSystems 11',
  'outsystems-agentic': 'Agentic OutSystems (AI agents on ODC)',
  'ai-first': 'AI-first agentic solution',
  other: 'another platform',
}
// As refine_log.py LABELS (DESIGN.md 17.2).
const REFINE_LABELS = {
  research: 'Research', expert: 'Instant Expert', plan: 'Plan', blueprint: 'Solution Blueprint', prototype: 'Prototype',
  verify: 'Test', script: 'Demo script and run-sheet', briefing: 'For PDX briefing', brd: 'BRD', sizing: 'Sizing',
  handover: 'Handover', studio: 'Demo Studio', setup: 'Set up', intake: 'Read inputs',
}
const PHASE_WORDS = { collecting: 'collecting notes', applying: 'making the changes', applied: 'changes made, waiting for the verdict' }

// The same folder rule as the mod's classifyFolder (hooks/register.tsx).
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

const isRecord = value => value !== null && typeof value === 'object' && !Array.isArray(value)

/** One line of plain text: no line breaks, no em or en dashes, capped. */
function clean(value, max = 120) {
  if (typeof value !== 'string') return ''
  return value
    .replace(/[\u2012-\u2015\u2212]/g, '-')
    .replace(/[\u0000-\u001f\u007f]/g, ' ')
    .replace(/\s+/g, ' ')
    .trim()
    .slice(0, max)
}

/** 'empty', 'inputs' or 'other', from one listing of the folder. */
function classifyFolder(entries) {
  if (entries.length > 60) return 'other'
  let inputs = 0
  for (const entry of entries) {
    const name = entry.name.toLowerCase()
    if (IGNORED.has(name) || name.startsWith('~$')) continue
    if (CODE_NAMES.has(name)) return 'other'
    if (entry.kind === 'dir') {
      if (!INPUT_FOLDER.test(entry.name)) return 'other'
      inputs += 1
      continue
    }
    const dot = name.lastIndexOf('.')
    const ext = dot > 0 ? name.slice(dot + 1) : ''
    if (!DOC_EXTENSIONS.has(ext)) return 'other'
    inputs += 1
  }
  return inputs === 0 ? 'empty' : 'inputs'
}

/** ' Demo date: 20 October 2026 (in 12 days).' for a YYYY-MM-DD demoDate; '' for anything else. */
function demoDateText(value, now = new Date()) {
  const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(typeof value === 'string' ? value.trim() : '')
  if (!match) return ''
  const [year, month, day] = match.slice(1).map(Number)
  const when = Date.UTC(year, month - 1, day)
  const check = new Date(when)
  if (check.getUTCMonth() !== month - 1 || check.getUTCDate() !== day) return ''
  const today = Date.UTC(now.getFullYear(), now.getMonth(), now.getDate())
  const days = Math.round((when - today) / 86400000)
  const left =
    days < 0 ? `${-days} day${days === -1 ? '' : 's'} ago` : days === 0 ? 'today' : days === 1 ? 'tomorrow' : `in ${days} days`
  return ` Demo date: ${day} ${MONTHS[month - 1]} ${year} (${left}).`
}

function listFolder(dir) {
  return readdirSync(dir, { withFileTypes: true }).map(entry => ({
    name: entry.name,
    kind: entry.isDirectory() ? 'dir' : entry.isFile() ? 'file' : 'other',
  }))
}

/** ' It is a new build that adds to their client portal; engagement: ...' for line 1, from projectType, existingSystem and engagement. */
function kindText(data) {
  const existing = clean(data.existingSystem, 120)
  const type =
    data.projectType === 'modernisation'
      ? 'a modernisation of a system they use now'
      : existing
        ? `a new build that adds to what they already have (${existing})`
        : data.projectType === 'new-build'
          ? 'a new build'
          : ''
  const eng = isRecord(data.engagement) ? data.engagement : {}
  const engType = typeof eng.type === 'string' ? eng.type : null
  const label = clean(eng.label, 80) || (engType ? ENGAGEMENT_LABELS[engType] || clean(engType, 40) : '')
  const engagement = label
    ? `engagement type: ${label}${eng.confirmed === true ? ', confirmed' : ', not confirmed yet (the plan confirms it with the person)'}`
    : 'engagement type: not set yet (intake works it out from the documents, the plan confirms it)'
  return type ? ` It is ${type}; ${engagement}.` : ` E${engagement.slice(1)}.`
}

/**
 * The open refine loop, read from .demo-builder/refine.jsonl by refine_log.py's
 * rule (a loop is open from its "open" until its "approved" or "closed"): the
 * newest one's stage, label, round and phase; null when none is open.
 */
function openRefineLoop(cwd) {
  let text = ''
  try {
    text = readFileSync(join(cwd, '.demo-builder', 'refine.jsonl'), 'utf8')
  } catch {
    return null
  }
  const loops = []
  const current = new Map()
  for (const row of text.split(/\r?\n/)) {
    let record = null
    try {
      record = row.trim() ? JSON.parse(row) : null
    } catch {
      record = null // a line still being written
    }
    if (!isRecord(record)) continue
    const stage = typeof record.stage === 'string' ? record.stage : null
    if (record.event === 'open') {
      if (current.has(stage)) current.get(stage).ended = 'superseded'
      const loop = { stage, records: [record], ended: null }
      current.set(stage, loop)
      loops.push(loop)
      continue
    }
    let loop = current.get(stage)
    if (!loop) {
      loop = { stage, records: [], ended: null }
      current.set(stage, loop)
      loops.push(loop)
    }
    loop.records.push(record)
    if (record.event === 'approved' || record.event === 'closed') {
      loop.ended = record.event
      current.delete(stage)
    }
  }
  const open = [...loops].reverse().find(loop => loop.ended === null)
  if (!open) return null
  const recs = open.records
  const isInt = value => Number.isInteger(value)
  const maxSeen = Math.max(0, ...recs.filter(r => ['round', 'snapshot', 'undo'].includes(r.event) && isInt(r.round)).map(r => r.round))
  const phaseRec = [...recs].reverse().find(r => ['open', 'snapshot', 'round', 'undo', 'next'].includes(r.event))
  const event = phaseRec ? phaseRec.event : 'open'
  const phase = event === 'snapshot' ? 'applying' : event === 'round' ? 'applied' : 'collecting'
  const round = phase === 'collecting' ? maxSeen + 1 : (isInt(phaseRec.round) && phaseRec.round) || maxSeen
  const stage = open.stage || ''
  return { stage, label: REFINE_LABELS[stage] || stage.charAt(0).toUpperCase() + stage.slice(1).toLowerCase(), round, phase }
}

/** The five lines for a demo project, read the way dcstate.normalise reads project.json. */
function projectContext(data, cwd = '') {
  const artefacts = { ...DEFAULT_ARTEFACTS, ...(isRecord(data.artefacts) ? data.artefacts : {}) }
  const entries = isRecord(data.stages) ? data.stages : {}
  const stages = STAGES.map(stage => {
    const entry = isRecord(entries[stage.id]) ? entries[stage.id] : {}
    let status = STATUSES.has(entry.status) ? entry.status : 'todo'
    if (stage.optional && !artefacts[stage.optional] && status === 'todo') status = 'skipped'
    return { ...stage, status, note: clean(entry.note, 160) }
  })
  const counted = stages.filter(stage => stage.status !== 'skipped')
  const current = stages.find(stage => stage.status !== 'done' && stage.status !== 'skipped')

  const customer = clean(data.customer) || 'not recorded'
  const project = clean(data.project) || 'not recorded'
  const app = clean(data.appName)
  const lines = [
    `Demo Builder project for the customer ${customer}.${kindText(data)}`,
    `Project: ${project}${app ? ` (the prototype is called ${app})` : ''}.${demoDateText(data.demoDate)}`,
  ]
  const loop = cwd ? openRefineLoop(cwd) : null

  if (loop !== null) {
    const where = current === undefined ? '' : ` (stage ${counted.indexOf(current) + 1} of ${counted.length})`
    lines.push(`Current stage: ${current === undefined ? 'none; every stage is done' : `${current.label}, ${STATUS_WORDS[current.status]}`}${where}; the ${loop.label} review is open, round ${loop.round}, ${PHASE_WORDS[loop.phase]}.`)
    lines.push(
      `Next step: carry the review on with the Skill tool, demo-builder:refine with args "${loop.stage}" (the loop is already open, do not open another); ` +
        'when the person says it is perfect, carry on to the next stage by yourself (DESIGN.md 17.3).',
    )
  } else if (current === undefined) {
    lines.push(`Current stage: none; every stage is done (${counted.length} of ${counted.length}).`)
    lines.push('Next step: the demo is ready to hand over; offer to open the deliverables, or make the changes the person asks for.')
  } else {
    const where = `stage ${counted.indexOf(current) + 1} of ${counted.length}`
    const why = current.status === 'blocked' && current.note ? `: ${current.note}` : ''
    lines.push(`Current stage: ${current.label}, ${STATUS_WORDS[current.status]}${why} (${where}).`)
    lines.push(
      current.status === 'blocked'
        ? `Next step: ask the person what ${current.label} is waiting on, then run /demo-builder:build-demo to carry on.`
        : `Next step: run /demo-builder:build-demo to carry on from ${current.label}; /demo-builder:status gives a plain summary.`,
    )
  }

  lines.push('Before any work, read .demo-builder/feedback.md and follow every correction recorded there.')
  return lines.join('\n')
}

/** What to tell Claude about this folder, or null for nothing. */
function contextFor(cwd, onboarding = 'auto') {
  const statePath = join(cwd, '.demo-builder', 'project.json')
  let text = null
  try {
    if (statSync(statePath).isFile()) text = readFileSync(statePath, 'utf8')
  } catch {
    text = null
  }

  if (text !== null) {
    try {
      const data = JSON.parse(text.replace(/^\uFEFF/, ''))
      if (isRecord(data)) return projectContext(data, cwd)
    } catch {
      // fall through to the unreadable-file note
    }
    return [
      'Demo Builder project, but .demo-builder/project.json could not be read (it is not valid JSON).',
      'Run python _tools/scaffold/dc.py status to see what is wrong before doing any other work, and tell the person in plain words.',
    ].join('\n')
  }

  if (onboarding === 'off') return null

  let kind = 'other'
  try {
    kind = classifyFolder(listFolder(cwd))
  } catch {
    kind = 'other'
  }

  if (kind === 'empty') {
    return 'This folder is empty. If the person wants to build a customer demo here, suggest /demo-builder:new-demo: it asks a few questions and sets everything up.'
  }
  if (kind === 'inputs') {
    return 'This folder holds only customer files and no demo project yet. If the person wants a customer demo from them, suggest /demo-builder:new-demo: it asks a few questions and sets everything up.'
  }
  return null
}

function readStdin(timeoutMs) {
  return new Promise(resolve => {
    if (process.stdin.isTTY) {
      resolve('')
      return
    }
    let body = ''
    const timer = setTimeout(() => resolve(body), timeoutMs)
    process.stdin.setEncoding('utf8')
    process.stdin.on('data', chunk => {
      body += chunk
    })
    process.stdin.on('end', () => {
      clearTimeout(timer)
      resolve(body)
    })
    process.stdin.on('error', () => {
      clearTimeout(timer)
      resolve(body)
    })
  })
}

async function main() {
  const raw = await readStdin(3000)
  let input = {}
  try {
    input = JSON.parse(raw || '{}')
  } catch {
    input = {}
  }
  const cwd = isRecord(input) && typeof input.cwd === 'string' && input.cwd !== '' ? input.cwd : process.cwd()
  const onboarding = clean(process.env.CLAUDE_PLUGIN_OPTION_ONBOARDING || 'auto').toLowerCase()
  const additionalContext = contextFor(cwd, onboarding)

  if (additionalContext) {
    process.stdout.write(`${JSON.stringify({ hookSpecificOutput: { hookEventName: 'SessionStart', additionalContext } })}\n`)
  }
}

process.on('uncaughtException', () => process.exit(0))
process.on('unhandledRejection', () => process.exit(0))
main()
  .catch(() => undefined)
  .finally(() => process.exit(0))
