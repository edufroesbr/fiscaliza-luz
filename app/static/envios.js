'use strict';

const el = (id) => document.getElementById(id);
const dia = (d) => d.slice(0, 10).split('-').reverse().join('/');
// No servidor, o painel fica em …/painel/ e a ronda na pasta de cima; no computador, em /ronda/.
const RONDA = new URL(location.pathname.includes('/painel/') ? '../' : 'ronda/', location.href);

async function pedir(caminho, metodo = 'GET', corpo) {
  const r = await fetch(`api/${caminho}`, {
    method: metodo,
    headers: { 'X-Painel': '1', ...(corpo && { 'Content-Type': 'application/json' }) },
    body: corpo && JSON.stringify(corpo),
  });
  if (!r.ok) throw new Error(`Não foi possível concluir (erro ${r.status}).`);
  return r.json();
}

function tabela(id, titulos, linhas, vazio) {
  const criar = (tipo, valores) => {
    const tr = document.createElement('tr');
    for (const valor of valores) {
      const celula = document.createElement(tipo);
      celula.append(valor);
      tr.append(celula);
    }
    return tr;
  };
  el(id).replaceChildren(
    ...(linhas.length
      ? [criar('th', titulos), ...linhas.map((l) => criar('td', l))]
      : [criar('td', [vazio])])
  );
}

function mapa({ lat, lon }) {
  const a = document.createElement('a');
  a.href = `https://www.google.com/maps/search/?api=1&query=${lat},${lon}`;
  a.target = '_blank';
  a.rel = 'noopener';
  a.textContent = 'Abrir mapa';
  return a;
}

function cancelar(c) {
  if (c.cancelado) return 'Cancelado';
  if (new Date(c.validade) < new Date()) return 'Vencido';
  const b = document.createElement('button');
  b.type = 'button';
  b.textContent = 'Cancelar';
  b.onclick = async () => {
    if (!confirm(`Cancelar o convite de ${c.nome}?`)) return;
    await pedir(`convites/${c.id}`, 'DELETE');
    carregar();
  };
  return b;
}

async function carregar() {
  const [convites, envios, passagens] = await Promise.all(
    ['convites', 'envios', 'passagens'].map((c) => pedir(c))
  );
  tabela(
    'convites',
    ['Apelido', 'Vale até', ''],
    convites.map((c) => [c.nome, dia(c.validade), cancelar(c)]),
    'Nenhum convite.'
  );
  tabela(
    'passagens',
    ['Poste', 'Noites apagado', 'Última', ''],
    passagens.map((p) => [p.codigo, String(p.noites), dia(p.ultima), mapa(p)]),
    'Nenhum poste a conferir.'
  );
  tabela(
    'envios',
    ['Noite', 'Voluntário', 'Situação', 'Postes vistos', 'Suspeitos'],
    envios.map((e) => [
      dia(e.noite),
      e.convite,
      e.motivo ? `${e.estado}: ${e.motivo}` : e.estado,
      String(e.postes),
      String(e.suspeitos),
    ]),
    'Nenhum envio.'
  );
}

const falhou = (erro) => (el('link').textContent = erro.message);

el('novo').onsubmit = async (evento) => {
  evento.preventDefault();
  try {
    const { codigo } = await pedir('convites', 'POST', {
      nome: el('nome').value,
      dias: +el('dias').value,
    });
    el('link').textContent = new URL(`trajeto.html#convite=${codigo}`, RONDA).href;
    el('nome').value = '';
    await carregar();
  } catch (erro) {
    falhou(erro);
  }
};

carregar().catch(falhou);
