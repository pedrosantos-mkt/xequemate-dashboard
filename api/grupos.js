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
  // Cada grupo: número de pessoas, tipo ('q' = leads qualificados, 'd' = desqualificados) e um id fixo (q1, d1…).
  // O id não muda quando outros grupos são criados ou removidos, e é por ele que o histórico é comparado.
  const tiposIn = Array.isArray(b.tipos) ? b.tipos : [], idsIn = Array.isArray(b.ids) ? b.ids : [];
  const pares = (Array.isArray(b.membros) ? b.membros : []).map((n, i) => ({ n: Number(n), t: tiposIn[i] === 'd' ? 'd' : 'q', id: String(idsIn[i] || '') }))
    .filter(x => Number.isFinite(x.n) && x.n >= 0 && x.n < 1e6).slice(0, 30);
  if (!pares.length) return res.status(400).json({ ok: false, erro: 'Informe ao menos um grupo' });
  const agora = new Date(Date.now() - 3 * 3600e3);
  const p = n => String(n).padStart(2, '0');
  const dia = agora.toISOString().slice(0, 10);
  const ant = (await ler()) || {};
  // contagem salva antes de existir id/histórico: ids pela posição dentro do tipo, e ela vira o primeiro ponto do histórico
  const idsPos = ts => { const k = { q: 0, d: 0 }; return ts.map(t => { const x = t === 'd' ? 'd' : 'q'; return x + (++k[x]); }); };
  const antIds = Array.isArray(ant.membros) ? (Array.isArray(ant.ids) && ant.ids.length === ant.membros.length ? ant.ids : idsPos(Array.isArray(ant.tipos) ? ant.tipos : ant.membros.map(() => 'q'))) : [];
  let hist = Array.isArray(ant.hist) ? ant.hist : (antIds.length ? [{ d: ant.dia || '0000-00-00', m: Object.fromEntries(antIds.map((id, i) => [id, ant.membros[i]])) }] : []);
  // ids: mantém os válidos e sem repetição; grupo novo ganha o próximo número do tipo, nunca um que já foi usado
  const usados = new Set(hist.flatMap(x => Object.keys(x.m || {})).concat(antIds));
  const vistos = new Set();
  for (const x of pares) { if (!new RegExp('^' + x.t + '\\d{1,3}$').test(x.id) || vistos.has(x.id)) x.id = ''; else vistos.add(x.id); }
  for (const x of pares) {
    if (x.id) continue;
    let k = 1; while (usados.has(x.t + k) || vistos.has(x.t + k)) k++;
    x.id = x.t + k; vistos.add(x.id);
  }
  const membros = pares.map(x => Math.round(x.n)), tipos = pares.map(x => x.t), ids = pares.map(x => x.id);
  // histórico: uma contagem por dia (a última do dia vale), para calcular a saída dos grupos
  hist = hist.filter(x => x.d !== dia).concat([{ d: dia, m: Object.fromEntries(ids.map((id, i) => [id, membros[i]])) }]).slice(-90);
  const dado = { membros, tipos, ids, dia, atualizado: `${p(agora.getUTCDate())}/${p(agora.getUTCMonth() + 1)} às ${p(agora.getUTCHours())}h${p(agora.getUTCMinutes())}`, hist };
  await put(ARQ, JSON.stringify(dado), { access: 'private', allowOverwrite: true, addRandomSuffix: false, contentType: 'application/json' });
  return res.status(200).json({ ok: true, ...dado });
};
