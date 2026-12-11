// Contagem dos grupos de WhatsApp, digitada no próprio painel.
// GET devolve a última contagem; POST (com o PIN) grava uma nova. Fica no Vercel Blob, fora do GitHub.
const { put, get } = require('@vercel/blob');
const ARQ = 'grupos.json';

async function ler() {
  try {
    const r = await get(ARQ, { access: 'private', useCache: false });
    if (!r || !r.stream) return null;
    return JSON.parse(await new Response(r.stream).text());
  } catch (e) { return null; }
}

module.exports = async (req, res) => {
  res.setHeader('Cache-Control', 'no-store');
  // editavel: só há como salvar quando o projeto tem o PIN e o Blob configurados
  // falta: o que ainda não está configurado no projeto (só os nomes, nunca os valores)
  const falta = [!(process.env.GRUPOS_PIN || '').trim() && 'GRUPOS_PIN', !process.env.BLOB_READ_WRITE_TOKEN && 'BLOB_READ_WRITE_TOKEN'].filter(Boolean);
  const editavel = !falta.length;
  if (req.method === 'GET') return res.status(200).json({ ...((await ler()) || {}), editavel, ...(falta.length ? { falta } : {}) });
  if (req.method !== 'POST') return res.status(405).json({ ok: false });
  const b = typeof req.body === 'string' ? JSON.parse(req.body || '{}') : (req.body || {});
  const pin = (process.env.GRUPOS_PIN || '').trim();
  if (!pin || String(b.pin || '').trim() !== pin) return res.status(401).json({ ok: false, erro: 'PIN incorreto' });
  // tipos (opcional): 'q' = grupo de leads qualificados, 'd' = de desqualificados, na mesma ordem de membros
  const tiposIn = Array.isArray(b.tipos) ? b.tipos : null;
  const pares = (Array.isArray(b.membros) ? b.membros : []).map((n, i) => ({ n: Number(n), t: tiposIn && tiposIn[i] === 'd' ? 'd' : 'q' }))
    .filter(x => Number.isFinite(x.n) && x.n >= 0 && x.n < 1e6).slice(0, 30);
  const membros = pares.map(x => Math.round(x.n));
  if (!membros.length) return res.status(400).json({ ok: false, erro: 'Informe ao menos um grupo' });
  const agora = new Date(Date.now() - 3 * 3600e3);
  const p = n => String(n).padStart(2, '0');
  const dado = { membros, ...(tiposIn ? { tipos: pares.map(x => x.t) } : {}), atualizado: `${p(agora.getUTCDate())}/${p(agora.getUTCMonth() + 1)} às ${p(agora.getUTCHours())}h${p(agora.getUTCMinutes())}` };
  await put(ARQ, JSON.stringify(dado), { access: 'private', allowOverwrite: true, addRandomSuffix: false, contentType: 'application/json' });
  return res.status(200).json({ ok: true, ...dado });
};
