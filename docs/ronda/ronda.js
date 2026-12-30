'use strict';

// Os registros ficam só neste aparelho (localStorage). Nada é enviado a servidor algum.
const GRAUS = 0.02; // lado do bloco de postes; o mesmo valor está em app/exportar_ronda.py
const ZOOM_POSTES = 16;
const ZOOM_MARCAR = 17; // abaixo disso, o toque é impreciso demais
const AREAS = 'https://raw.githubusercontent.com/edufroesbr/fiscaliza-luz/alertas/areas.json';
const PORTAL = 'https://brasilia.cidadeiluminada.com.br';
const CHAVE = 'ronda-registros';
const PROBLEMAS = {
  apagada: 'Lâmpada apagada',
  piscando: 'Lâmpada piscando',
  dia: 'Lâmpada acesa durante o dia',
  arvore: 'Árvore encobrindo a luz',
  dano: 'Poste ou luminária danificado',
};
const RESULTADOS = { apagado: 'Havia luz apagada', aceso: 'Tudo aceso' };
const VIZINHO = 60; // metros entre postes apagados para contar como a mesma sequência
const SEQUENCIA = 5; // o Ilumina DF tem um tipo de chamado próprio a partir de 5 pontos
const MAPEAR = 'mapear'; // poste que falta na base, sem defeito visto
const nomeDo = (tipo) => (tipo === MAPEAR ? 'Poste que falta no mapa' : PROBLEMAS[tipo]);

const $ = (id) => document.getElementById(id);
const mapa = L.map('mapa', { preferCanvas: true, zoomControl: false }).setView(
  [-15.7942, -47.8825],
  16
);
L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
  maxZoom: 20,
  maxNativeZoom: 19,
  attribution: '© OpenStreetMap | Postes: ANEEL | Viadutos: Seduh-DF | Brilho: NOAA',
}).addTo(mapa);

let registros = ler();
const camadaAreas = L.layerGroup().addTo(mapa);
const camadaPostes = L.layerGroup().addTo(mapa);
const camadaRegistros = L.layerGroup().addTo(mapa);
const marcaNova = L.layerGroup().addTo(mapa);

function ler() {
  try {
    return JSON.parse(localStorage.getItem(CHAVE)) || [];
  } catch {
    return [];
  }
}

function gravar() {
  try {
    localStorage.setItem(CHAVE, JSON.stringify(registros));
  } catch {
    avisar('Não foi possível guardar neste aparelho. Copie a lista antes de fechar.');
  }
  desenharRegistros();
}

let relogio;
function avisar(texto, segundos = 4) {
  clearTimeout(relogio);
  $('aviso').textContent = texto;
  $('aviso').hidden = !texto;
  if (texto && segundos) relogio = setTimeout(() => ($('aviso').hidden = true), segundos * 1000);
}

function criar(tag, texto, props = {}) {
  return Object.assign(document.createElement(tag), { textContent: texto }, props);
}

function abrirPainel(titulo, ...nos) {
  $('titulo').textContent = titulo;
  $('conteudo').replaceChildren(...nos);
  $('painel').hidden = false;
  $('painel').scrollTop = 0;
}

function fecharPainel() {
  $('painel').hidden = true;
  marcaNova.clearLayers();
}

// ---------- Postes ----------

const blocos = new Map();
const indice = fetch('postes/indice.json')
  .then((r) => (r.ok ? r.json() : Promise.reject(new Error(r.status))))
  .then((nomes) => new Set(nomes));
indice.catch(() => avisar('Não foi possível carregar os postes. Verifique a conexão.', 0));

function carregarBloco(nome) {
  if (!blocos.has(nome)) {
    const pedido = fetch(`postes/${nome}.json`).then((r) => {
      if (!r.ok) throw new Error(r.status);
      return r.json();
    });
    pedido.catch(() => blocos.delete(nome));
    blocos.set(nome, pedido);
  }
  return blocos.get(nome);
}

// Contornos de viadutos, túneis e passagens subterrâneas: [lat, lon, lat, lon, ...] em 1e-5 grau.
const MARGEM = 8; // metros; os contornos oficiais são aproximados
let cobertos = [];
fetch('postes/cobertos.json')
  .then((r) => (r.ok ? r.json() : []))
  .then((lista) => (cobertos = lista))
  .catch(() => {});

function estaCoberto([lat, lon]) {
  const kx = 1.1132 * Math.cos((lat * Math.PI) / 180); // metros por 1e-5 grau
  const ky = 1.1065;
  return cobertos.some((anel) => {
    let dentro = false;
    for (let i = 0; i + 3 < anel.length; i += 2) {
      const [ay, ax, by, bx] = [0, 1, 2, 3].map((k) =>
        k % 2 ? (anel[i + k] - lon * 1e5) * kx : (anel[i + k] - lat * 1e5) * ky
      );
      const [dx, dy] = [bx - ax, by - ay];
      const t = Math.max(0, Math.min(1, -(ax * dx + ay * dy) / (dx * dx + dy * dy || 1)));
      if (Math.hypot(ax + t * dx, ay + t * dy) <= MARGEM) return true;
      if (ay > 0 !== by > 0 && ax - (ay * dx) / dy > 0) dentro = !dentro;
    }
    return dentro;
  });
}

let vez = 0;
async function desenharPostes() {
  const atual = ++vez;
  if (mapa.getZoom() < ZOOM_POSTES) {
    camadaPostes.clearLayers();
    avisar('Aproxime o mapa para ver os postes.');
    return;
  }
  const vista = mapa.getBounds().pad(0.2);
  const nomes = [];
  for (let a = Math.floor(vista.getSouth() / GRAUS); a <= Math.floor(vista.getNorth() / GRAUS); a++)
    for (let b = Math.floor(vista.getWest() / GRAUS); b <= Math.floor(vista.getEast() / GRAUS); b++)
      nomes.push(`${a}_${b}`);
  try {
    const existentes = await indice;
    const listas = await Promise.all(nomes.filter((n) => existentes.has(n)).map(carregarBloco));
    if (atual !== vez) return;
    camadaPostes.clearLayers();
    const raio = mapa.getZoom() >= 18 ? 11 : 8;
    for (const lista of listas)
      for (let i = 0; i < lista.length; i += 3) {
        const ponto = [lista[i] / 1e5, lista[i + 1] / 1e5];
        if (!vista.contains(ponto)) continue;
        L.circleMarker(ponto, {
          radius: raio,
          color: '#111',
          weight: 1.5,
          fillColor: '#ffd60a',
          fillOpacity: 0.95,
          bubblingMouseEvents: false,
        })
          .on('click', () => escolher(ponto, lista[i + 2]))
          .addTo(camadaPostes);
      }
    camadaRegistros.eachLayer((c) => c.bringToFront());
  } catch {
    if (atual === vez) avisar('Falha ao carregar os postes. Mova o mapa para tentar de novo.');
  }
}

// `lampadas` vazio: ponto marcado pela pessoa, onde a base não mostra poste.
function escolher(ponto, lampadas) {
  marcaNova.clearLayers();
  if (!lampadas)
    L.circleMarker(ponto, {
      radius: 12,
      color: '#fff',
      weight: 3,
      fillColor: '#1c7ed6',
      fillOpacity: 1,
      interactive: false,
    }).addTo(marcaNova);
  const [lat, lon] = ponto;
  const plaqueta = criar('input', '', {
    type: 'text',
    inputMode: 'numeric',
    maxLength: 12,
    autocomplete: 'off',
    value: registros.find((r) => r.lat === lat && r.lon === lon)?.plaqueta || '',
  });
  const campo = criar('label', 'Número da plaqueta (se conseguir ler)', { className: 'campo' });
  campo.append(plaqueta);
  const opcoes = criar('div', '', { className: 'opcoes' });
  const tipos = Object.keys(PROBLEMAS);
  if (!lampadas) tipos.push(MAPEAR);
  for (const tipo of tipos) {
    const nome = tipo === MAPEAR ? 'Sem defeito visto, só falta no mapa' : PROBLEMAS[tipo];
    opcoes.append(
      criar('button', nome, {
        type: 'button',
        className: tipo === 'apagada' ? 'principal' : '',
        onclick: () => {
          registros = registros.filter((r) => r.lat !== lat || r.lon !== lon);
          registros.push({
            lat,
            lon,
            tipo,
            marcado: !lampadas,
            quando: new Date().toISOString(),
            protocolo: '',
            plaqueta: soPlaqueta(plaqueta.value),
          });
          fecharPainel();
          gravar();
          avisar(`Registrado: ${nomeDo(tipo).toLowerCase()}.`);
        },
      })
    );
  }
  let texto = 'O que você viu neste poste?';
  if (lampadas > 1) texto = `Poste com ${lampadas} lâmpadas. O que você viu?`;
  if (!lampadas)
    texto =
      'Este poste não está na nossa base. O ponto azul marca onde você tocou. O que você viu?';
  abrirPainel(
    lampadas ? 'Registrar poste' : 'Poste fora da base',
    criar('p', texto, { className: 'nota' }),
    ...(estaCoberto(ponto)
      ? [
          criar(
            'p',
            'Junto a viaduto, túnel ou passagem subterrânea: o satélite pode não ver esta luz. Aqui, só a vistoria no local confirma a falha.',
            { className: 'nota alerta' }
          ),
        ]
      : []),
    campo,
    opcoes
  );
}

// ---------- Registros ----------

const lugar = (r) => `${r.lat.toFixed(5)}, ${r.lon.toFixed(5)}`;
const quando = (r) =>
  new Date(r.quando).toLocaleString('pt-BR', { dateStyle: 'short', timeStyle: 'short' });
const mapaExterno = (lat, lon) => `https://www.google.com/maps/search/?api=1&query=${lat},${lon}`;
const soPlaqueta = (v) => v.replace(/[^\da-z-]/gi, '').toUpperCase(); // o Ilumina DF mostra um * antes
const texto = (r) =>
  `${nomeDo(r.tipo)}.${r.plaqueta ? ` Plaqueta ${r.plaqueta}.` : ''} Visto no local em ${quando(r)}. Posição ${r.marcado ? 'aproximada ' : ''}do poste: ${lugar(r)} (${mapaExterno(r.lat, r.lon)}).`;

function desenharRegistros() {
  $('total').textContent = registros.length;
  camadaRegistros.clearLayers();
  for (const r of registros)
    L.circleMarker([r.lat, r.lon], {
      radius: 12,
      color: '#fff',
      weight: 3,
      fillColor: r.tipo === MAPEAR ? '#1c7ed6' : r.protocolo ? '#2e9e5b' : '#e5342b',
      fillOpacity: 1,
      bubblingMouseEvents: false,
    })
      .on('click', abrirRegistros)
      .addTo(camadaRegistros);
}

// Postes apagados ainda sem chamado, agrupados de vizinho em vizinho.
function sequencias() {
  const restam = registros.filter((r) => r.tipo === 'apagada' && !r.protocolo);
  const grupos = [];
  while (restam.length) {
    const grupo = [restam.pop()];
    for (const a of grupo)
      for (let i = restam.length - 1; i >= 0; i--)
        if (mapa.distance([a.lat, a.lon], [restam[i].lat, restam[i].lon]) <= VIZINHO)
          grupo.push(...restam.splice(i, 1));
    if (grupo.length >= SEQUENCIA) grupos.push(grupo);
  }
  return grupos;
}

const textoSequencia = (grupo) =>
  `${grupo.length} postes apagados próximos entre si, possível defeito no circuito:\n${grupo
    .map((r, i) => `${i + 1}. ${texto(r)}`)
    .join('\n')}`;

async function copiar(conteudo) {
  try {
    await navigator.clipboard.writeText(conteudo);
    avisar('Texto copiado.');
  } catch {
    window.prompt('Copie o texto:', conteudo);
  }
}

function abrirRegistros() {
  if (!registros.length) {
    abrirPainel(
      'Meus registros',
      criar(
        'p',
        'Nenhum ainda. Toque em um poste do mapa para registrar. Se ele não aparecer, toque no lugar onde está.'
      )
    );
    return;
  }
  const topo = criar('div', '', { className: 'linha' });
  topo.append(
    criar('button', 'Compartilhar lista', {
      type: 'button',
      className: 'principal',
      onclick: compartilhar,
    }),
    criar('a', 'Abrir portal da CEB', {
      className: 'botao',
      href: PORTAL,
      target: '_blank',
      rel: 'noopener',
    })
  );
  const nota = criar(
    'p',
    'No Ilumina DF, escolha Plaqueta, toque no mesmo poste e cole o texto. Os registros ficam só neste aparelho.',
    { className: 'nota' }
  );
  const avisos = sequencias().map((grupo) => {
    const item = criar('div', '', { className: 'item' });
    item.append(
      criar(
        'p',
        `${grupo.length} postes apagados próximos. Se estiverem em sequência, abra um só chamado, do tipo "05 ou mais pontos apagados de noite em sequência".`,
        { className: 'alerta' }
      ),
      criar('button', 'Copiar texto da sequência', {
        type: 'button',
        onclick: () => copiar(textoSequencia(grupo)),
      })
    );
    return item;
  });
  const itens = [...registros].reverse().map((r) => {
    const item = criar('div', '', { className: 'item' });
    const linha = criar('div', '', { className: 'linha' });
    linha.append(
      criar('button', 'Copiar texto', { type: 'button', onclick: () => copiar(texto(r)) }),
      criar('button', 'Ver', { type: 'button', onclick: () => irPara([r.lat, r.lon], 18) }),
      criar('button', r.plaqueta ? 'Mudar plaqueta' : 'Anotar plaqueta', {
        type: 'button',
        onclick: () => {
          const p = window.prompt('Número da plaqueta do poste:', r.plaqueta || '');
          if (p === null) return;
          r.plaqueta = soPlaqueta(p);
          gravar();
          abrirRegistros();
        },
      }),
      ...(r.tipo === MAPEAR
        ? []
        : [
            criar('button', r.protocolo ? 'Mudar protocolo' : 'Anotar protocolo', {
              type: 'button',
              onclick: () => {
                const p = window.prompt('Protocolo da CEB:', r.protocolo);
                if (p === null) return;
                r.protocolo = p.trim();
                gravar();
                abrirRegistros();
              },
            }),
          ]),
      criar('button', 'Apagar', {
        type: 'button',
        onclick: () => {
          if (!window.confirm('Apagar este registro?')) return;
          registros = registros.filter((x) => x !== r);
          gravar();
          abrirRegistros();
        },
      })
    );
    const plaqueta = r.plaqueta ? ` Plaqueta ${r.plaqueta}.` : '';
    const protocolo = r.protocolo ? ` Protocolo ${r.protocolo}.` : '';
    item.append(
      criar('p', `${nomeDo(r.tipo)}, ${quando(r)}. ${lugar(r)}.${plaqueta}${protocolo}`),
      linha
    );
    return item;
  });
  abrirPainel('Meus registros', topo, nota, ...avisos, ...itens);
}

async function compartilhar() {
  const bloco = (titulo, lista) =>
    lista.length
      ? [
          `${titulo}: ${lista.length} poste(s)\n\n${lista
            .map(
              (r, i) => `${i + 1}. ${texto(r)}${r.protocolo ? ` Protocolo ${r.protocolo}.` : ''}`
            )
            .join('\n')}`,
        ]
      : [];
  const conteudo = [
    ...bloco(
      'Iluminação pública com problema',
      registros.filter((r) => r.tipo !== MAPEAR)
    ),
    ...bloco(
      'Postes que faltam no mapa',
      registros.filter((r) => r.tipo === MAPEAR)
    ),
  ].join('\n\n');
  if (!navigator.share) return copiar(conteudo);
  try {
    await navigator.share({ text: conteudo });
  } catch (e) {
    if (e.name !== 'AbortError') copiar(conteudo);
  }
}

// ---------- Áreas para vistoria ----------

const CHAVE_AREAS = 'ronda-areas';
let vistorias = [];
try {
  vistorias = JSON.parse(localStorage.getItem(CHAVE_AREAS)) || [];
} catch {
  // sem dados guardados
}

function anotarArea(a, resultado) {
  const lugarArea = { lat: +a.c.lat.toFixed(5), lon: +a.c.lng.toFixed(5) };
  vistorias = vistorias.filter((v) => v.lat !== lugarArea.lat || v.lon !== lugarArea.lon);
  vistorias.push({ ...lugarArea, resultado, queda: a.queda_pct, quando: new Date().toISOString() });
  try {
    localStorage.setItem(CHAVE_AREAS, JSON.stringify(vistorias));
    avisar(`Anotado: ${RESULTADOS[resultado].toLowerCase()}.`);
  } catch {
    avisar('Não foi possível guardar neste aparelho. Copie o resultado antes de fechar.');
  }
  abrirAreas();
}

const textoVistorias = () =>
  `Vistoria das áreas apontadas pelo satélite: ${vistorias.length} vistas, ${
    vistorias.filter((v) => v.resultado === 'apagado').length
  } com luz apagada.\n\n${vistorias
    .map(
      (v, i) =>
        `${i + 1}. ${RESULTADOS[v.resultado]}, ${quando(v)}. Queda no satélite: ${v.queda}%. Centro da área: ${lugar(v)}.`
    )
    .join('\n')}`;

const areas = fetch(AREAS).then((r) => (r.ok ? r.json() : Promise.reject(new Error(r.status))));
const centro = (a) =>
  L.latLngBounds(
    a.quadros.map(([o, s, l, n]) => L.latLngBounds([s, o], [n, l]).getCenter())
  ).getCenter();

areas
  .then(({ areas: lista }) => {
    for (const a of lista)
      for (const [oeste, sul, leste, norte] of a.quadros)
        L.rectangle(
          [
            [sul, oeste],
            [norte, leste],
          ],
          {
            color: a.recente ? '#e5342b' : '#e67700',
            weight: 2,
            fillOpacity: 0.06,
            interactive: false,
          }
        ).addTo(camadaAreas);
  })
  .catch(() => {});

async function abrirAreas() {
  let dados;
  try {
    dados = await areas;
  } catch {
    abrirPainel(
      'Áreas para vistoria',
      criar('p', 'A lista do dia não está disponível agora. Os postes funcionam normalmente.')
    );
    return;
  }
  const aqui = mapa.getCenter();
  const lista = dados.areas
    .map((a) => ({ ...a, c: centro(a) }))
    .map((a) => ({ ...a, km: aqui.distanceTo(a.c) / 1000 }));
  lista.sort((a, b) => a.km - b.km);
  const nota = criar(
    'p',
    `Locais que perderam brilho no satélite até ${new Date(`${dados.ate}Z`).toLocaleDateString('pt-BR')}, dos mais próximos aos mais distantes. São indícios: muitos podem não ter falha. E o satélite não vê toda falha: luz sob viaduto, em passagem subterrânea, sob marquise ou copa fechada pode apagar sem aparecer aqui.`,
    { className: 'nota' }
  );
  const itens = lista.slice(0, 30).map((a) => {
    const item = criar('div', '', { className: 'item' });
    const linha = criar('div', '', { className: 'linha' });
    linha.append(
      criar('button', 'Ver no mapa', { type: 'button', onclick: () => irPara(a.c, 16) }),
      criar('a', 'Traçar rota', {
        className: 'botao',
        target: '_blank',
        rel: 'noopener',
        href: `https://www.google.com/maps/dir/?api=1&destination=${a.c.lat.toFixed(5)},${a.c.lng.toFixed(5)}`,
      })
    );
    const km = a.km.toLocaleString('pt-BR', { maximumFractionDigits: 1 });
    item.append(
      criar(
        'p',
        `A ${km} km: queda de ${a.queda_pct}%, ${a.incompleto ? 'postes fora da nossa base' : `${a.lampadas} lâmpadas`}.${a.recente ? ' Queda recente.' : ''}`
      ),
      linha
    );
    const vista = vistorias.find(
      (v) => v.lat === +a.c.lat.toFixed(5) && v.lon === +a.c.lng.toFixed(5)
    );
    const resposta = criar('div', '', { className: 'linha resposta' });
    for (const [chave, nome] of Object.entries(RESULTADOS)) {
      const botao = criar('button', nome, { type: 'button', onclick: () => anotarArea(a, chave) });
      botao.setAttribute('aria-pressed', String(vista?.resultado === chave));
      resposta.append(botao);
    }
    item.append(
      criar('p', 'O que você viu à noite, na área toda?', { className: 'nota' }),
      resposta
    );
    return item;
  });
  const resumo = vistorias.length
    ? [
        criar('button', `Copiar resultado das vistorias (${vistorias.length})`, {
          type: 'button',
          onclick: () => copiar(textoVistorias()),
        }),
      ]
    : [];
  abrirPainel('Áreas para vistoria', nota, ...resumo, ...itens);
}

function irPara(ponto, zoom) {
  fecharPainel();
  parar();
  mapa.setView(ponto, zoom);
}

// ---------- Posição ----------

let vigia = null;
let eu = null;

function parar() {
  if (vigia !== null) navigator.geolocation.clearWatch(vigia);
  vigia = null;
  $('seguir').setAttribute('aria-pressed', 'false');
}

function seguir() {
  if (vigia !== null) return parar();
  if (!navigator.geolocation) return avisar('Este aparelho não informa a posição.');
  $('seguir').setAttribute('aria-pressed', 'true');
  avisar('Buscando sua posição…', 0);
  let primeira = true;
  vigia = navigator.geolocation.watchPosition(
    ({ coords }) => {
      const ponto = [coords.latitude, coords.longitude];
      if (!eu)
        eu = L.circleMarker(ponto, {
          radius: 9,
          color: '#fff',
          weight: 3,
          fillColor: '#1c7ed6',
          fillOpacity: 1,
          interactive: false,
        }).addTo(mapa);
      eu.setLatLng(ponto);
      if (primeira) avisar('');
      mapa.setView(ponto, primeira ? Math.max(18, mapa.getZoom()) : mapa.getZoom());
      primeira = false;
    },
    (e) => {
      parar();
      avisar(
        e.code === 1
          ? 'Permita o acesso à localização para usar este botão.'
          : 'Posição indisponível. Tente ao ar livre.'
      );
    },
    { enableHighAccuracy: true, maximumAge: 5000, timeout: 20000 }
  );
}

$('seguir').onclick = seguir;
$('fechar').onclick = fecharPainel;
$('abrir-registros').onclick = abrirRegistros;
$('abrir-areas').onclick = abrirAreas;
mapa.on('dragstart', parar);
mapa.on('click', ({ latlng }) => {
  if (!$('painel').hidden) return fecharPainel();
  if (mapa.getZoom() < ZOOM_MARCAR)
    return avisar('Aproxime mais o mapa para marcar um poste que não aparece.');
  parar();
  escolher([+latlng.lat.toFixed(5), +latlng.lng.toFixed(5)], 0);
});
mapa.on('moveend', desenharPostes);
desenharRegistros();
desenharPostes();
