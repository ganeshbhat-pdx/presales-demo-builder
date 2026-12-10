# Browser pass with the prototype-qa agent

The headless check (`shots.py --probe`) already walks every page at every size. The browser
pass adds what only a live browser can do: open menus and dialogs, and reload a page to prove a
refresh keeps your place. It also re-walks every page as a cross-check.

## 1. The preview server

The prototype is served from the project root over http (browsers block `file://` for this).

1. Port: `previewPort` from `dc status --json` (default 8790).
2. Is it up? `python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:<port>/', timeout=3); print('up')"`
3. If not, start it from the project root with Bash `run_in_background`, exactly as
   `.claude/launch.json` says: `python -m http.server <port> --bind 127.0.0.1`. Check again.
   If the port is taken by something else, pick the next free port and record it:
   `dc set preview.port <new port>`.

The probe is then reachable at `http://127.0.0.1:<port>/_tools/qa/qa_probe.js`.

## 2. How many agents

Check what browser tools exist: ToolSearch `select:mcp__playwright__browser_run_code_unsafe`.

| tools available | agents |
|---|---|
| `browser_run_code_unsafe` (isolated pages) | three `prototype-qa` agents in parallel, in one message: **A** `1366x768, 1440x900`; **B** `1920x1080, 2560x1440`; **C** `768x1024, 375x812` |
| only navigate / resize / evaluate | one `prototype-qa` agent for all six sizes (they would fight over one shared tab) |
| no Playwright tools | none; note "pop-ups and refresh not browser-checked" in the stage note |

Never point an agent at the person's own browser pane.

## 3. The prompt for each agent

```
Project folder: <full path of the project root>
Screen sizes: 1366x768, 1440x900
Preview port: <port> (the server is running)
Roles: all
Measure the prototype as your instructions say (walk, pop-ups, refresh) and return the
defect table. Do not fix anything.
```

## 4. Reading the results

Each agent returns a verdict line and a table (size, type, pages, selector, measurement) and
writes `03_Prototype/qa/browser-<sizes>.json`. Merge its rows into the defect list from the
headless run; a defect both found is one defect. Rows the headless run did not have are usually
pop-up states or refresh problems: fix them like any other (`fixing.md`), then ask the same agent
size group to measure again.

If an agent reports `DEMO.ready` never became true, or a script error on load, run
`python _tools/prototype/check_proto.py` and fix that first; nothing else can be measured
until the page boots.
