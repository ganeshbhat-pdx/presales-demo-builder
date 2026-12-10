/* Review pins: the two expressions Claude runs with the browser pane's javascript tool
   (mcp__Claude_Browser__javascript_tool, action "javascript_exec") while the pane shows a review
   copy made by make_review.py. Each is ONE expression on ONE line: paste the line exactly as the
   tool's text. Both work with or without the overlay loaded, read only this page's pins (every
   review copy on the server shares localStorage["dc-review"]; each pin carries its page), and
   return JSON. A review copy also names its project, so two projects served on the same port
   never see each other's pins. Save what READ returns to a file to pass it to
   refine_log.py --pins-json or compare.py --pins. Never use them on a deliverable: pins exist
   only in review copies. */

// READ: the open pins on this page, plus how many are done.
(() => { let a = []; try { a = JSON.parse(localStorage.getItem('dc-review') || '[]'); } catch (e) { return { error: 'Pins cannot be read here: ' + e.message }; } if (!Array.isArray(a)) a = []; const page = location.pathname, proj = (window.DCReviewConfig || {}).project, mine = a.filter(p => p && (!p.page || p.page === page) && (!proj || !p.project || p.project === proj)); return { page, route: location.hash, overlay: !!window.DCReview, open: mine.filter(p => p.status !== 'done').map(p => ({ id: p.id, n: p.n, route: p.route, note: p.note, text: p.text, selector: p.selector, tag: p.tag, rect: p.rect, viewport: p.viewport, ts: p.ts })), done: mine.filter(p => p.status === 'done').length }; })()

// DONE: mark pins done by id (replace the ids in the last brackets), then the overlay shows them ticked.
((ids) => { let a = []; try { a = JSON.parse(localStorage.getItem('dc-review') || '[]'); } catch (e) { return { error: 'Pins cannot be read here: ' + e.message }; } if (!Array.isArray(a)) a = []; const t = new Date().toISOString(), page = location.pathname, proj = (window.DCReviewConfig || {}).project, here = p => p && (!p.page || p.page === page) && (!proj || !p.project || p.project === proj); let marked = 0; a.forEach(p => { if (here(p) && ids.includes(p.id) && p.status !== 'done') { p.status = 'done'; p.doneAt = t; p.updatedAt = t; marked++; } }); try { localStorage.setItem('dc-review', JSON.stringify(a)); } catch (e) { return { error: 'Pins cannot be saved here: ' + e.message }; } if (window.DCReview && DCReview.refresh) DCReview.refresh(); const mine = a.filter(here); return { marked, open: mine.filter(p => p.status !== 'done').length, done: mine.filter(p => p.status === 'done').length }; })(["PIN_ID_1", "PIN_ID_2"])
