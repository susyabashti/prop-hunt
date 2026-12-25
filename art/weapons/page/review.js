// Approve / Ask for a change. Answers are saved with the page, so Claude can read them.
const items = new Map(); let db = null;
export function review(id, name, hint = 'What should change?') {
  const el = document.createElement('div'); el.className = 'review';
  el.innerHTML = `<p class="state" aria-live="polite">Waiting for you</p><div class="chips"><button type="button" class="ok" aria-pressed="false">Approve</button><button type="button" class="ask" aria-pressed="false">Ask for a change</button></div>
    <form hidden><label for="note-${id}">${hint}</label><textarea id="note-${id}"></textarea><button type="submit">Send</button></form>`;
  const q = s => el.querySelector(s), item = { name, data: null }; items.set(id, item);
  item.draw = () => {
    const status = item.data?.status, state = q('.state');
    q('.ok').setAttribute('aria-pressed', status === 'approved'); q('.ask').setAttribute('aria-pressed', status === 'change');
    state.className = 'state ' + (status || ''); state.textContent = status === 'approved' ? 'Approved' : status === 'change' ? `Change asked: ${item.data.note}` : 'Waiting for you'; tally();
  };
  const save = async (status, note = '') => {
    const before = item.data, undo = text => { item.data = before; item.draw(); q('.state').textContent = text; };
    item.data = { status, note, name, at: new Date().toISOString() }; item.draw();
    if (!db) return undo('Could not save here. Please tell me in the project thread.');
    try { await db.doc('reviews/' + id).set(item.data); } catch { undo('That did not save. Please try again.'); }
  };
  q('.ok').onclick = () => { q('form').hidden = true; save(item.data?.status === 'approved' ? 'open' : 'approved'); };
  q('.ask').onclick = () => { const f = q('form'); f.hidden = !f.hidden; if (!f.hidden) { if (item.data?.status === 'change') q('textarea').value = item.data.note; q('textarea').focus(); } };
  q('form').onsubmit = e => { e.preventDefault(); const note = q('textarea').value.trim(); if (!note) return q('textarea').focus(); q('form').hidden = true; save('change', note); };
  return el;
}
function tally() { document.getElementById('tally').textContent = `${[...items.values()].filter(i => i.data?.status === 'approved').length} of ${items.size} approved`; }
export async function connect() {
  tally(); db = await globalThis.claude?.use?.('db') ?? null; if (!db) return;
  db.collection('reviews').onSnapshot(s => s.docs.forEach(d => { const i = items.get(d.id); if (i) { i.data = d.data(); i.draw(); } }));
}
