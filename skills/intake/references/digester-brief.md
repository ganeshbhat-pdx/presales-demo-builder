# Briefs for the input-digester agents

Load this in step 5 of the intake skill. One brief per job from
`python _tools/intake/digests.py todo` (add `--json` if you prefer to read it as data).

Give every path as an absolute path: the project root (forward slashes) plus the relative path
from `todo`. The agent's instructions (exact names, references, people by role, the PEOPLE block,
the return format) live in its own definition; the brief only adds the job.

## Single file

```
Project: <customer>, <project> (<new build | modernisation of the current system>).
Digest this file. Word cap: <words> words.

File: <label> (<kind>, <pages> pages)
Read: <absolute path of each "read" file>
Page pictures to read visually: <absolute paths, or "none">
Screenshots inside or beside it: <absolute paths, or "none">
First line of the digest, copy exactly:
<firstLine>
```

## Batch of small files

```
Project: <customer>, <project> (<new build | modernisation>).
Digest each of these short files separately, in this order. Word cap: about <words / number of
files> words each, <words> in total.

1. File: <label> (<kind>)
   Read: <absolute path>
   First line: <firstLine>
2. ...
```

## Screenshots

```
Project: <customer>, <project>.
These pictures look like screens of the customer's current system. For each one, write a
screenshots-job digest (first line, # label, What it is, ## Legacy screenshots), about 80 words
each: which screen, its title, visible fields, columns, buttons and statuses in their exact words,
and whether the data looks real.

1. Picture: <label>  Path: <absolute path>
   First line: <firstLine>
2. ...
```

## Source code archive

```
Project: <customer>, modernisation of the current system.
This folder holds the current system's source code, unpacked from <label>. Write one source code
job digest. Word cap: <words> words.
Folder: <absolute path of the .unpacked folder>
Start with Glob for the file list, then read: database scripts (CREATE TABLE, views, stored
procedures), page or form files, configuration (system names only; never copy credentials).
First line: <firstLine>
```

## Long scanned file split across agents

When a file has more than about 40 page pictures, give each agent a page range ("Read only page
pictures 1 to 20") and the same first line. Merge their returns into one digest under that first
line, keeping each section's bullets in page order.
