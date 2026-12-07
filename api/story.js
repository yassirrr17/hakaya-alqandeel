// «احكيلنا حكايتك»: a visitor's story reaches Mohammed.
// Every story is one folder in the Vercel Blob store of this project: stories/<date>_<id>/
//   story.json  (how they told it, the text, the contact they left)
//   voice.*     (their recording)   or   story.pdf
// He reads them in Vercel: Storage -> the Blob store -> stories/.
// The store is PRIVATE (Mohammed made it so, 2026-12-07): only he sees the stories, in Vercel.
// Vercel adds BLOB_STORE_ID when the store is connected (the library signs in with the project's OIDC token);
// an older store gives BLOB_READ_WRITE_TOKEN instead. Either one is enough.
import { put } from '@vercel/blob';
const hasStore = () => !!(process.env.BLOB_STORE_ID || process.env.BLOB_READ_WRITE_TOKEN);

const MAXF = 4 * 1024 * 1024;            // one request to a Vercel function carries at most 4.5 MB
const TYPES = { voice: ['webm', 'mp4', 'm4a', 'mp3', 'ogg', 'wav', 'aac', '3gp', 'amr'], pdf: ['pdf'] };
const json = (o, status = 200) => new Response(JSON.stringify(o), { status, headers: { 'content-type': 'application/json' } });
const cut = (v, n) => (typeof v === 'string' ? v.slice(0, n) : '');
const ID = /^\d{8}-\d{6}_[a-z0-9]{8}$/;

function newId() {
  const d = new Date(), p = n => String(n).padStart(2, '0');
  const r = Math.random().toString(36).slice(2, 10).padEnd(8, '0');
  return `${d.getUTCFullYear()}${p(d.getUTCMonth() + 1)}${p(d.getUTCDate())}-${p(d.getUTCHours())}${p(d.getUTCMinutes())}${p(d.getUTCSeconds())}_${r}`;
}

export async function POST(request) {
  if (!hasStore()) return json({ ok: false, why: 'no-store' }, 503);
  const url = new URL(request.url);
  const part = url.searchParams.get('part');

  // 2nd request: the recording or the PDF of a story that was already saved
  if (part) {
    const id = url.searchParams.get('id') || '';
    const ext = (url.searchParams.get('ext') || '').toLowerCase();
    if (!ID.test(id) || !TYPES[part] || !TYPES[part].includes(ext)) return json({ ok: false, why: 'bad' }, 400);
    const body = await request.arrayBuffer();
    if (!body.byteLength || body.byteLength > MAXF) return json({ ok: false, why: 'size' }, 413);
    const name = part === 'pdf' ? 'story.pdf' : `voice.${ext}`;
    await put(`stories/${id}/${name}`, body, { access: 'private', addRandomSuffix: true, contentType: request.headers.get('content-type') || undefined });
    return json({ ok: true });
  }

  // 1st request: the story itself
  let s;
  try { s = await request.json(); } catch { return json({ ok: false, why: 'bad' }, 400); }
  if (!s || s.hp) return json({ ok: true, id: newId() });          // a robot filled the hidden field: say yes, keep nothing
  if (s.consent !== true || !['pVoice', 'pWrite', 'pPdf'].includes(s.way)) return json({ ok: false, why: 'bad' }, 400);
  const t = s.text || {};
  const story = {
    way: { pVoice: 'voice', pWrite: 'written', pPdf: 'pdf' }[s.way],
    received: new Date().toISOString(),
    contact: cut(s.contact, 120),
    text: s.way === 'pWrite' ? { start: cut(t.start, 12000), turn: cut(t.turn, 12000), lesson: cut(t.lesson, 12000) } : null,
    file: s.way === 'pWrite' ? null : cut(s.file, 200),
    consent: true,
    lang: cut(request.headers.get('accept-language'), 60),
    country: cut(request.headers.get('x-vercel-ip-country'), 4),
  };
  if (story.way === 'written' && !(story.text.start + story.text.turn + story.text.lesson).trim()) return json({ ok: false, why: 'empty' }, 400);
  const id = newId();
  await put(`stories/${id}/story.json`, JSON.stringify(story, null, 2), { access: 'private', addRandomSuffix: true, contentType: 'application/json; charset=utf-8' });
  return json({ ok: true, id });
}

export function GET() { return json({ ok: true, store: hasStore() }); }
