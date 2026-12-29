/* global L */
const $ = (id) => document.getElementById(id);
const num = (v, casas = 1) =>
  v.toLocaleString('pt-BR', { minimumFractionDigits: casas, maximumFractionDigits: casas });
const sinal = (v, casas = 1) => (v > 0 ? '+' : '') + num(v, casas);
const NOMES = 'jan fev mar abr mai jun jul ago set out nov dez'.split(' ');
const nomeMes = (m) => `${NOMES[Number(m.slice(5)) - 1]}/${m.slice(0, 4)}`;
const UNIDADE = 'nW/cm²/sr';

// Escalas de cor: um matiz para brilho; vermelho/cinza/azul para variação.
const BRILHO = ['#2b1d00', '#6b4700', '#b87a00', '#f2a600', '#ffd36b', '#fff6dc'];
const VARIACAO = ['#eb6263', '#8f4546', '#383838', '#2a5a8f', '#338ced'];
const LIMITE_BRILHO = [0.5, 100]; // escala logarítmica
const LIMITE_VARIACAO = 20;

let regiao = null; // { nome, geometria }
let municipio = null; // preenchido só quando a região é um município da lista
let dados = null;
let grades = {};
let camada = 'atual';
let pedido = 0; // descarta respostas de pedidos antigos
let municipios = new Map();

const mapa = L.map('mapa', { zoomControl: false }).setView([-15.5, -52], 4);
L.control.zoom({ position: 'topleft' }).addTo(mapa);
L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
  maxZoom: 19,
  attribution: '© OpenStreetMap | Luzes: NOAA/EOG VIIRS, Banco Mundial',
}).addTo(mapa);
const contorno = L.geoJSON(null, {
  style: { color: '#efefef', weight: 1.5, fill: false },
  interactive: false,
}).addTo(mapa);
const marcas = L.layerGroup().addTo(mapa);
const dicaMapa = L.tooltip({ direction: 'top', offset: [0, -8] });
let imagem = null;

// ---------- Utilidades ----------

function el(tag, texto, classe) {
  const e = document.createElement(tag);
  if (texto !== undefined) {
    e.textContent = texto;
  }
  if (classe) {
    e.className = classe;
  }
  return e;
}

function estado(texto, erro = false) {
  $('estado').textContent = texto;
  $('estado').classList.toggle('erro', erro);
}

async function api(caminho, corpo) {
  const r = await fetch(
    caminho,
    corpo && {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(corpo),
    }
  );
  const resposta = await r.json().catch(() => null);
  if (!r.ok) {
    const detalhe = resposta?.detail;
    throw new Error(typeof detalhe === 'string' ? detalhe : `O servidor respondeu ${r.status}.`);
  }
  return resposta;
}

function decodificar(texto) {
  const bytes = Uint8Array.from(atob(texto), (c) => c.charCodeAt(0));
  return new Float32Array(bytes.buffer);
}

function cor(rampa, t) {
  const p = Math.min(Math.max(t, 0), 1) * (rampa.length - 1);
  const i = Math.min(Math.floor(p), rampa.length - 2);
  const canal = (hex, k) => parseInt(hex.slice(1 + 2 * k, 3 + 2 * k), 16);
  return [0, 1, 2].map((k) => {
    const a = canal(rampa[i], k);
    return Math.round(a + (canal(rampa[i + 1], k) - a) * (p - i));
  });
}

function tabelaDeCores(rampa) {
  return Array.from({ length: 256 }, (_, i) => cor(rampa, i / 255));
}
const CORES = { brilho: tabelaDeCores(BRILHO), variacao: tabelaDeCores(VARIACAO) };

// ---------- Mapa ----------

const mercator = (lat) => Math.log(Math.tan(Math.PI / 4 + (lat * Math.PI) / 360));
const mercatorInverso = (y) => (Math.atan(Math.exp(y)) * 360) / Math.PI - 90;

function desenharCamada() {
  const g = dados.grade;
  const valores = grades[camada];
  const varia = camada === 'variacao';
  const tabela = varia ? CORES.variacao : CORES.brilho;
  const [logMin, logMax] = LIMITE_BRILHO.map(Math.log);
  const sul = g.norte - g.altura * g.res;
  const [yNorte, ySul] = [mercator(g.norte), mercator(sul)];

  const tela = document.createElement('canvas');
  tela.width = g.largura;
  tela.height = g.altura;
  const ctx = tela.getContext('2d');
  const saida = ctx.createImageData(g.largura, g.altura);
  for (let y = 0; y < g.altura; y++) {
    // A grade é regular em latitude; o mapa, em Mercator. Reamostra as linhas.
    const lat = mercatorInverso(yNorte + ((ySul - yNorte) * (y + 0.5)) / g.altura);
    const linha = Math.min(Math.max(Math.floor((g.norte - lat) / g.res), 0), g.altura - 1);
    for (let x = 0; x < g.largura; x++) {
      const v = valores[linha * g.largura + x];
      if (Number.isNaN(v) || (!varia && v < LIMITE_BRILHO[0])) {
        continue;
      }
      const t = varia ? (v / LIMITE_VARIACAO + 1) / 2 : (Math.log(v) - logMin) / (logMax - logMin);
      const c = tabela[Math.round(Math.min(Math.max(t, 0), 1) * 255)];
      const i = 4 * (y * g.largura + x);
      saida.data.set(c, i);
      saida.data[i + 3] = varia ? 60 + 195 * Math.min(Math.abs(v) / 5, 1) : 220;
    }
  }
  ctx.putImageData(saida, 0, 0);
  imagem?.remove();
  imagem = L.imageOverlay(
    tela.toDataURL(),
    [
      [sul, g.oeste],
      [g.norte, g.oeste + g.largura * g.res],
    ],
    { className: 'luzes' }
  ).addTo(mapa);

  for (const b of $('camadas').children) {
    b.setAttribute('aria-pressed', b.dataset.camada === camada);
  }
  const legenda = $('legenda');
  const rampa = el('div', undefined, 'rampa');
  rampa.style.background = `linear-gradient(90deg, ${(varia ? VARIACAO : BRILHO).join(',')})`;
  const marcasLegenda = el('div', undefined, 'marcas');
  const textos = varia
    ? [`−${LIMITE_VARIACAO} ou menos`, '0', `+${LIMITE_VARIACAO} ou mais`]
    : ['0,5', '7', '100 ou mais'];
  marcasLegenda.append(...textos.map((t) => el('span', t)));
  legenda.replaceChildren(
    el('span', `${varia ? 'Variação do brilho' : 'Brilho (radiância)'}, ${UNIDADE}`),
    rampa,
    marcasLegenda
  );
  legenda.hidden = false;
}

function valorEm(latlng) {
  if (!dados) {
    return null;
  }
  const g = dados.grade;
  const x = Math.floor((latlng.lng - g.oeste) / g.res);
  const y = Math.floor((g.norte - latlng.lat) / g.res);
  if (x < 0 || y < 0 || x >= g.largura || y >= g.altura) {
    return null;
  }
  const v = grades[camada][y * g.largura + x];
  return Number.isNaN(v) ? null : v;
}

function mostrarValor(e) {
  const v = desenho.ativo ? null : valorEm(e.latlng);
  if (v === null) {
    dicaMapa.remove();
    return;
  }
  const texto = camada === 'variacao' ? sinal(v) : num(v);
  dicaMapa.setLatLng(e.latlng).setContent(`${texto} ${UNIDADE}`).addTo(mapa);
}
mapa.on('mousemove', mostrarValor);
mapa.on('mouseout', () => dicaMapa.remove());

// ---------- Desenho de área: dois cliques, cantos opostos ----------

const desenho = { ativo: false, canto: null, previa: null };

function alternarDesenho(ativo) {
  desenho.ativo = ativo;
  desenho.canto = null;
  desenho.previa?.remove();
  desenho.previa = null;
  $('desenhar').setAttribute('aria-pressed', ativo);
  $('mapa').classList.toggle('desenhando', ativo);
  estado(ativo ? 'Clique em dois cantos opostos da área no mapa.' : '');
}

$('desenhar').addEventListener('click', () => alternarDesenho(!desenho.ativo));
mapa.on('mousemove', (e) => {
  if (desenho.canto) {
    desenho.previa.setBounds(L.latLngBounds(desenho.canto, e.latlng));
  }
});
mapa.on('click', (e) => {
  if (!desenho.ativo) {
    mostrarValor(e); // em telas de toque não há "mousemove"
    return;
  }
  if (!desenho.canto) {
    desenho.canto = e.latlng;
    desenho.previa = L.rectangle(L.latLngBounds(e.latlng, e.latlng), {
      color: '#efefef',
      weight: 1.5,
      interactive: false,
    }).addTo(mapa);
    return;
  }
  const b = L.latLngBounds(desenho.canto, e.latlng);
  alternarDesenho(false);
  const [o, s, l, n] = [b.getWest(), b.getSouth(), b.getEast(), b.getNorth()];
  const anel = [
    [o, s],
    [l, s],
    [l, n],
    [o, n],
    [o, s],
  ];
  $('busca').value = '';
  escolher('Área desenhada', { type: 'Polygon', coordinates: [anel] });
});

// ---------- Escolha da região ----------

function escolher(nome, geometria, escolhido = null) {
  regiao = { nome, geometria };
  municipio = escolhido;
  acompanharDiario();
  contorno.clearLayers().addData({ type: 'Feature', properties: {}, geometry: geometria });
  mapa.fitBounds(contorno.getBounds(), { padding: [30, 30] });
  return analisar();
}

async function escolherMunicipio() {
  const m = municipios.get($('busca').value.trim().toLowerCase());
  if (!m) {
    return;
  }
  const este = ++pedido;
  estado('Buscando o limite do município…');
  try {
    const geometria = await api(`api/municipios/${m.id}/limite`);
    if (este !== pedido) {
      return;
    }
    history.replaceState(null, '', `#${m.id}`);
    await escolher(`${m.nome} - ${m.uf}`, geometria, m);
  } catch (e) {
    if (este === pedido) {
      estado(e.message, true);
    }
  }
}
$('busca').addEventListener('change', escolherMunicipio);
$('form').addEventListener('submit', (e) => {
  e.preventDefault();
  escolherMunicipio();
});

$('arquivo').addEventListener('change', async (e) => {
  const arquivo = e.target.files[0];
  e.target.value = '';
  if (!arquivo) {
    return;
  }
  try {
    const g = JSON.parse(await arquivo.text());
    const geometrias = g.features?.map((f) => f.geometry) ?? [g.geometry ?? g];
    const poligonos = geometrias.flatMap((x) =>
      x?.type === 'Polygon' ? [x.coordinates] : x?.type === 'MultiPolygon' ? x.coordinates : []
    );
    if (!poligonos.length) {
      throw new Error('sem polígonos');
    }
    $('busca').value = '';
    await escolher(arquivo.name, { type: 'MultiPolygon', coordinates: poligonos });
  } catch {
    estado('Este arquivo não é um GeoJSON com polígonos.', true);
  }
});

// ---------- Análise ----------

async function analisar() {
  if (!regiao || !$('mes').value) {
    return;
  }
  const este = ++pedido;
  const mes = $('mes').value;
  $('resultado').hidden = true;
  $('camadas').hidden = true;
  $('legenda').hidden = true;
  marcas.clearLayers();
  imagem?.remove();
  dados = null;
  estado('Lendo as imagens de satélite…');
  try {
    const { geometria } = regiao;
    const r = await api('api/analise', {
      geometria,
      mes,
      comparar: $('comparar').value || null,
      queda_min: Number($('queda').value),
    });
    if (este !== pedido) {
      return;
    }
    dados = r;
    mostrar();
    estado('');
  } catch (e) {
    if (este === pedido) {
      estado(e.message, true);
    }
    return;
  }

  $('titulo-serie').textContent = `Brilho médio em ${NOMES[Number(mes.slice(5)) - 1]}, por ano`;
  $('serie').replaceChildren(el('p', 'Lendo os outros anos…', 'nota'));
  try {
    const pontos = await api('api/serie', {
      geometria: regiao.geometria,
      mes_do_ano: Number(mes.slice(5)),
    });
    if (este === pedido) {
      desenharSerie(pontos);
    }
  } catch (e) {
    if (este === pedido) {
      $('serie').replaceChildren(el('p', e.message, 'nota'));
    }
  }
}
$('mes').addEventListener('change', () => {
  // O mesmo mês de um ano anterior evita o efeito da estação.
  sugerirComparacao();
  analisar();
});
$('comparar').addEventListener('change', analisar);
$('queda').addEventListener('change', analisar);

function indicador(rotulo, valor, detalhe) {
  const d = el('div');
  const dd = el('dd');
  dd.append(el('b', valor), el('br'), el('small', detalhe));
  d.append(el('dt', rotulo), dd);
  return d;
}

function mostrar() {
  const { resumo: r, comparacao: c, grade: g } = dados;
  grades = { atual: decodificar(g.atual) };
  if (g.antes) {
    grades.antes = decodificar(g.antes);
    grades.variacao = grades.atual.map((v, i) => v - grades.antes[i]);
  }
  if (!grades[camada]) {
    camada = 'atual';
  }

  $('titulo').textContent = `${regiao.nome}, ${nomeMes(dados.mes)}`;
  $('avisos').replaceChildren(...dados.avisos.map((a) => el('li', a)));
  $('indicadores').replaceChildren(
    indicador('Brilho médio', num(r.media), UNIDADE),
    c && c.variacao_pct !== null
      ? indicador('Variação do brilho', `${sinal(c.variacao_pct)}%`, `desde ${nomeMes(c.mes)}`)
      : indicador('Brilho máximo', num(r.maximo), UNIDADE),
    indicador(
      'Área iluminada',
      `${num(r.area_iluminada_km2, 0)} km²`,
      `${num(r.pct_iluminada)}% da região` +
        (c ? `; ${sinal(c.variacao_area_km2, 0)} km² desde ${nomeMes(c.mes)}` : '')
    ),
    indicador('Noites sem nuvem', num(r.noites, 0), 'mediana no mês')
  );

  const maior = Math.max(...dados.faixas.map((f) => f.pct));
  $('faixas').replaceChildren(
    ...dados.faixas.map((f) => {
      const linha = el('div', undefined, 'faixa');
      const intervalo =
        f.ate === null ? `≥ ${f.de}` : f.de === 0 ? `< ${f.ate}` : `${f.de}–${f.ate}`;
      const barra = el('i');
      barra.style.width = `${(70 * f.pct) / maior}%`;
      const direita = el('div');
      direita.append(barra, el('span', `${num(f.pct)}%`));
      linha.title = `${f.nome} (${intervalo} ${UNIDADE}): ${num(f.km2)} km²`;
      const rotulo = el('span', `${f.nome} `);
      rotulo.append(el('small', intervalo));
      linha.append(rotulo, direita);
      return linha;
    })
  );

  mostrarPontos();
  for (const b of $('camadas').children) {
    b.hidden = !grades[b.dataset.camada];
  }
  $('camadas').querySelector('[data-camada=atual]').textContent = nomeMes(dados.mes);
  if (c) {
    $('camadas').querySelector('[data-camada=antes]').textContent = nomeMes(c.mes);
  }
  $('camadas').hidden = !c;
  $('resultado').hidden = false;
  desenharCamada();
}

$('camadas').addEventListener('click', (e) => {
  if (e.target.dataset.camada) {
    camada = e.target.dataset.camada;
    desenharCamada();
  }
});

function mostrarPontos() {
  const { pontos } = dados;
  $('nota-pontos').textContent = pontos.length
    ? 'Do maior para o menor déficit de luz. Clique para ver no mapa.'
    : 'Nenhum vazio de luz ou queda forte encontrado.';
  $('csv').hidden = !pontos.length;
  const quedas = pontos.filter((p) => p.tipo === 'perda').length;
  $('abrir').hidden = !quedas || dados.comparacao.mes >= dados.mes;
  $('abrir').textContent =
    quedas === 1 ? 'Abrir chamado para a queda' : `Abrir chamados para as ${quedas} quedas`;
  marcas.clearLayers();
  $('pontos').replaceChildren(
    ...pontos.map((p, i) => {
      const titulo =
        p.tipo === 'perda'
          ? `Queda de ${num(p.queda_pct, 0)}% no brilho`
          : 'Mais escuro que o entorno';
      const detalhe =
        `${num(p.radiancia)} contra ${num(p.referencia)} ` +
        (p.tipo === 'perda' ? `em ${nomeMes(dados.comparacao.mes)}` : 'ao redor') +
        `, ${num(p.km2)} km²`;
      const marca = L.circleMarker([p.lat, p.lon], {
        radius: 7,
        color: '#191919',
        weight: 2,
        fillColor: '#efefef',
        fillOpacity: 1,
      })
        .bindPopup(`<b>${i + 1}. ${titulo}</b><br>${detalhe}<br>${p.lat}, ${p.lon}`)
        .addTo(marcas);
      const b = el('button', `${i + 1}. ${titulo}`);
      b.type = 'button';
      b.append(el('small', detalhe));
      b.addEventListener('click', () => {
        mapa.setView([p.lat, p.lon], 15);
        marca.openPopup();
      });
      const li = el('li');
      li.append(b);
      return li;
    })
  );
}

$('csv').addEventListener('click', () => {
  const linhas = [
    [
      'tipo',
      'latitude',
      'longitude',
      'area_km2',
      'radiancia',
      'referencia',
      'mes',
      'comparado_com',
    ],
    ...dados.pontos.map((p) => [
      p.tipo,
      p.lat,
      p.lon,
      p.km2.toFixed(3),
      p.radiancia.toFixed(2),
      p.referencia.toFixed(2),
      dados.mes,
      p.tipo === 'perda' ? dados.comparacao.mes : '',
    ]),
  ];
  const a = el('a');
  a.href = URL.createObjectURL(
    new Blob([linhas.map((l) => l.join(',')).join('\n')], { type: 'text/csv' })
  );
  a.download = `vistoria-${dados.mes}.csv`;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
});

// ---------- Série anual ----------

function desenharSerie(pontos) {
  const caixa = $('serie');
  if (pontos.length < 2) {
    caixa.replaceChildren(el('p', 'Não há anos suficientes para este mês.', 'nota'));
    return;
  }
  const [W, H, esq, dir, topo, base] = [340, 150, 34, 30, 14, 20];
  const ano = (p) => Number(p.mes.slice(0, 4));
  const [a0, a1] = [ano(pontos[0]), ano(pontos.at(-1))];
  const max = Math.max(...pontos.map((p) => p.media), 0.1);
  const ordem = 10 ** Math.floor(Math.log10(max / 3));
  const passo = [1, 2, 5, 10].map((k) => k * ordem).find((s) => max / s <= 4);
  const teto = Math.ceil(max / passo) * passo;
  const X = (p) => esq + ((ano(p) - a0) / (a1 - a0)) * (W - esq - dir);
  const Y = (v) => H - base - (v / teto) * (H - topo - base);

  const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
  svg.setAttribute('viewBox', `0 0 ${W} ${H}`);
  svg.setAttribute('role', 'img');
  svg.setAttribute('aria-label', `Brilho médio de ${a0} a ${a1}; valores na tabela abaixo`);
  const add = (tag, attrs, texto) => {
    const e = document.createElementNS('http://www.w3.org/2000/svg', tag);
    Object.entries(attrs).forEach(([k, v]) => e.setAttribute(k, v));
    if (texto !== undefined) {
      e.textContent = texto;
    }
    svg.append(e);
    return e;
  };
  for (let i = 0; i * passo <= teto + passo / 2; i++) {
    const v = i * passo;
    add('line', { x1: esq, x2: W - dir, y1: Y(v), y2: Y(v), stroke: 'var(--linha)' });
    add('text', { x: esq - 6, y: Y(v) + 4, 'text-anchor': 'end' }, num(v, passo < 1 ? 2 : 0));
  }
  add('text', { x: X(pontos[0]), y: H - 4, 'text-anchor': 'middle' }, a0);
  add('text', { x: X(pontos.at(-1)), y: H - 4, 'text-anchor': 'middle' }, a1);
  // Interrompe a linha quando falta um ano no meio.
  const d = pontos
    .map((p, i) => {
      const segue = i && ano(p) - ano(pontos[i - 1]) === 1;
      return `${segue ? 'L' : 'M'}${X(p)},${Y(p.media)}`;
    })
    .join('');
  add('path', {
    d,
    fill: 'none',
    stroke: 'var(--serie)',
    'stroke-width': 2,
    'stroke-linejoin': 'round',
  });
  const guia = add('line', {
    y1: topo,
    y2: H - base,
    stroke: 'var(--texto-2)',
    visibility: 'hidden',
  });
  for (const p of pontos) {
    add('circle', {
      cx: X(p),
      cy: Y(p.media),
      r: 4,
      fill: 'var(--serie)',
      stroke: 'var(--superficie)',
      'stroke-width': 2,
    });
  }
  const ultimo = pontos.at(-1);
  add('text', { x: X(ultimo) + 7, y: Y(ultimo.media) + 4 }, num(ultimo.media)).style.fill =
    'var(--texto)';

  const dica = el('div');
  dica.id = 'dica';
  dica.hidden = true;
  svg.addEventListener('pointermove', (e) => {
    const r = svg.getBoundingClientRect();
    const x = ((e.clientX - r.left) / r.width) * W;
    const p = pontos.reduce((m, q) => (Math.abs(X(q) - x) < Math.abs(X(m) - x) ? q : m));
    guia.setAttribute('x1', X(p));
    guia.setAttribute('x2', X(p));
    guia.setAttribute('visibility', 'visible');
    dica.textContent = `${nomeMes(p.mes)}: ${num(p.media, 2)} ${UNIDADE}`;
    dica.style.left = `${Math.min(Math.max((X(p) / W) * 100, 25), 75)}%`;
    dica.hidden = false;
  });
  svg.addEventListener('pointerleave', () => {
    guia.setAttribute('visibility', 'hidden');
    dica.hidden = true;
  });

  const tabela = el('table');
  const linha = (tag, celulas) => {
    const tr = el('tr');
    tr.append(...celulas.map((c) => el(tag, c)));
    return tr;
  };
  tabela.append(
    linha('th', ['Mês', 'Brilho médio', 'Área iluminada', 'Noites']),
    ...pontos.map((p) =>
      linha('td', [nomeMes(p.mes), num(p.media, 2), `${num(p.pct_iluminada)}%`, num(p.noites, 0)])
    )
  );
  const detalhes = el('details');
  detalhes.append(el('summary', 'Ver tabela'), tabela);
  caixa.replaceChildren(svg, dica);
  if (new Set(pontos.map((p) => p.versao)).size > 1) {
    const troca = pontos.find((p) => p.versao !== pontos[0].versao);
    caixa.append(
      el('p', `A NOAA mudou o processamento; os dados novos começam em ${ano(troca)}.`, 'nota')
    );
  }
  caixa.append(detalhes);
}

// ---------- Postes e chamados ----------

const STATUS = ['a confirmar', 'aberto', 'enviado', 'em inspeção', 'resolvido', 'improcedente'];
const MOTIVOS = [
  ['apagada', 'Lâmpada apagada ou piscando'],
  ['arvore', 'Árvore encobrindo a luz'],
  ['dano', 'Poste ou luminária danificado'],
  ['outro', 'Outro'],
];
const ZOOM_POSTES = 14;
const camadaPostes = L.layerGroup().addTo(mapa);
const telaPostes = L.canvas({ padding: 0.2, tolerance: 6 });
let totalPostes = 0;
let pedidoPostes = 0;

function mostrarAba(aba) {
  $('analise').hidden = aba !== 'analise';
  $('manutencao').hidden = aba !== 'manutencao';
  document
    .querySelectorAll('nav button')
    .forEach((b) => b.setAttribute('aria-pressed', b.dataset.aba === aba));
}
document.querySelector('nav').addEventListener('click', (e) => {
  if (e.target.dataset.aba) {
    mostrarAba(e.target.dataset.aba);
  }
});

function estadoChamados(texto) {
  $('estado-chamados').textContent = texto;
}

function popupPoste(p) {
  const caixa = el('div');
  const motivo = el('select');
  motivo.setAttribute('aria-label', 'Motivo');
  motivo.append(...MOTIVOS.map(([valor, nome]) => new Option(nome, valor)));
  const botao = el('button', 'Abrir chamado');
  const retorno = el('small');
  botao.addEventListener('click', async () => {
    botao.disabled = true;
    try {
      const c = await api('api/chamados', { poste_id: p.id, motivo: motivo.value });
      retorno.textContent = `Chamado nº ${c.id} aberto.`;
      await carregarChamados();
    } catch (e) {
      retorno.textContent = e.message;
      botao.disabled = false;
    }
  });
  caixa.append(el('b', `Poste ${p.codigo}`));
  if (p.lampadas) {
    const plural = p.lampadas > 1 ? 'lâmpadas' : 'lâmpada';
    caixa.append(el('div', `${p.lampadas} ${plural}, ${num(p.watts, 0)} W no total`));
  }
  caixa.append(motivo, botao, retorno);
  return caixa;
}

async function carregarPostes() {
  const este = ++pedidoPostes;
  const b = mapa.getBounds();
  const area = new URLSearchParams({
    oeste: b.getWest(),
    sul: b.getSouth(),
    leste: b.getEast(),
    norte: b.getNorth(),
  });
  const r = await api(`api/postes?${area}`);
  if (este !== pedidoPostes) {
    return;
  }
  totalPostes = r.total;
  const perto = mapa.getZoom() >= ZOOM_POSTES;
  camadaPostes.clearLayers();
  if (perto) {
    for (const p of r.postes) {
      L.circleMarker([p.lat, p.lon], {
        renderer: telaPostes,
        radius: 4,
        color: '#191919',
        weight: 1,
        fillColor: '#338ced',
        fillOpacity: 1,
        bubblingMouseEvents: false,
      })
        .bindPopup(() => popupPoste(p), { minWidth: 220 })
        .addTo(camadaPostes);
    }
  }
  const total = totalPostes.toLocaleString('pt-BR');
  $('total-postes').textContent = !totalPostes
    ? 'Nenhum poste cadastrado. Peça o cadastro à prefeitura ou à concessionária e importe aqui (colunas: codigo, latitude, longitude).'
    : !perto
      ? `${total} cadastrados. Aproxime o mapa para vê-los.`
      : `${total} cadastrados.` +
        (r.incompleto ? ' Aproxime mais para ver todos.' : ' Clique em um para abrir chamado.');
}
const atualizarPostes = () =>
  carregarPostes().catch((e) => ($('total-postes').textContent = e.message));
mapa.on('moveend', atualizarPostes);

$('arquivo-postes').addEventListener('change', async (e) => {
  const arquivo = e.target.files[0];
  e.target.value = '';
  if (!arquivo) {
    return;
  }
  $('total-postes').textContent = 'Importando…';
  try {
    const bytes = await arquivo.arrayBuffer();
    let texto;
    try {
      texto = new TextDecoder('utf-8', { fatal: true }).decode(bytes);
    } catch {
      texto = new TextDecoder('windows-1252').decode(bytes); // CSV salvo pelo Excel
    }
    const r = await api('api/postes', texto);
    await carregarPostes();
    estadoChamados(`${r.importados.toLocaleString('pt-BR')} postes importados.`);
  } catch (erro) {
    $('total-postes').textContent = erro.message;
  }
});

$('abrir').addEventListener('click', async () => {
  $('abrir').disabled = true;
  try {
    const r = await api('api/verificacoes', {
      geometria: regiao.geometria,
      regiao: regiao.nome.slice(0, 200),
      mes: dados.mes,
      comparar: dados.comparacao.mes,
      queda_min: Number($('queda').value),
    });
    await carregarChamados();
    mostrarAba('manutencao');
    estadoChamados(
      `Chamados abertos agora: ${r.abertos}.` +
        (r.repetidos ? ` Áreas que já tinham chamado em andamento: ${r.repetidos}.` : '') +
        (r.restantes
          ? ` Faltam ${r.restantes}, de menor impacto: volte à análise e abra de novo.`
          : '')
    );
  } catch (e) {
    estado(e.message, true);
  } finally {
    $('abrir').disabled = false;
  }
});

const data = (iso) => iso.slice(0, 10).split('-').reverse().join('/');

function descreverMedicao(m) {
  return m.tipo === 'diario'
    ? `queda de ${num(m.queda_pct, 0)}% nas últimas noites limpas até ${data(m.ate)}, em relação ${m.base ? `à ${m.base}` : 'aos 90 dias anteriores'}`
    : `queda de ${num(m.queda_pct, 0)}% de ${nomeMes(m.comparado)} a ${nomeMes(m.mes)}`;
}

function textoDoChamado(c) {
  const m = c.medicao;
  const listados = c.postes.slice(0, 20).join(', ');
  return [
    `Solicito inspeção da iluminação pública (chamado interno nº ${c.id}).`,
    '',
    `Motivo: ${c.descricao}`,
    c.regiao && `Região: ${c.regiao}`,
    `Local: ${c.lat}, ${c.lon}`,
    `Mapa: https://www.openstreetmap.org/?mlat=${c.lat}&mlon=${c.lon}#map=17/${c.lat}/${c.lon}`,
    m && `Medição por satélite: ${descreverMedicao(m)}, em área de ${num(m.km2)} km².`,
    c.postes.length > 0 &&
      `Postes a verificar (${c.postes.length}): ${listados}${c.postes.length > 20 ? ' e outros, conforme planilha' : ''}`,
    m &&
      'A medição por satélite cobre a área toda e não identifica o poste com defeito. Verificar lâmpadas apagadas, árvores encobrindo a luz e troca recente por LED.',
  ]
    .filter((l, i) => l || i === 1) // a linha 1 é o espaço após a abertura
    .join('\n');
}

async function carregarChamados() {
  const lista = await api('api/chamados');
  const pendentes = lista.filter((c) => c.status === 'aberto' || c.status === 'a confirmar').length;
  document.querySelector('[data-aba=manutencao]').textContent =
    `Chamados${pendentes ? ` (${pendentes})` : ''}`;
  $('exportar').hidden = !lista.length;
  if (!lista.length) {
    $('chamados').replaceChildren(el('li', 'Nenhum chamado aberto.', 'nota'));
    return;
  }
  $('chamados').replaceChildren(
    ...lista.map((c) => {
      const li = el('li');
      const m = c.medicao;
      const detalhe = [
        c.regiao,
        m && descreverMedicao(m),
        !m
          ? `poste ${c.postes[0]}`
          : c.postes.length
            ? `postes na área: ${c.postes.length}`
            : 'sem postes cadastrados na área',
      ];
      const status = el('select');
      status.setAttribute('aria-label', `Status do chamado ${c.id}`);
      status.append(...STATUS.map((s) => new Option(s, s, false, s === c.status)));
      status.addEventListener('change', async () => {
        try {
          const r = await fetch(`api/chamados/${c.id}`, {
            method: 'PATCH',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ status: status.value }),
          });
          if (!r.ok) {
            throw new Error('Não foi possível mudar o status.');
          }
          estadoChamados('');
          await carregarChamados();
        } catch (e) {
          status.value = c.status;
          estadoChamados(e.message);
        }
      });
      const ver = el('button', 'Ver');
      ver.type = 'button';
      ver.addEventListener('click', () => {
        mapa.setView([c.lat, c.lon], 16);
        L.popup()
          .setLatLng([c.lat, c.lon])
          .setContent(el('b', `Chamado nº ${c.id}`))
          .openOn(mapa);
      });
      const enviar = el('button', 'E-mail');
      enviar.type = 'button';
      enviar.addEventListener('click', () => {
        const para = $('email');
        if (!para.value || !para.checkValidity()) {
          estadoChamados('Informe o e-mail da concessionária.');
          para.focus();
          return;
        }
        const assunto = encodeURIComponent(`Iluminação pública: pedido de inspeção nº ${c.id}`);
        location.href = `mailto:${encodeURIComponent(para.value)}?subject=${assunto}&body=${encodeURIComponent(textoDoChamado(c).replaceAll('\n', '\r\n'))}`;
        estadoChamados('Depois de enviar o e-mail, mude o status para "enviado".');
      });
      const acoes = el('div', undefined, 'acoes');
      acoes.append(status, ver, enviar);
      li.append(
        el('b', `Nº ${c.id}. ${c.descricao}`),
        el('small', detalhe.filter(Boolean).join('; ')),
        acoes
      );
      return li;
    })
  );
}
// ---------- Alerta diário ----------

let relogioDiario = null;

function mostrarDiario(d) {
  const botao = $('verificar-diario');
  botao.disabled = d.estado === 'executando';
  $('estado-diario').textContent = {
    nunca: () =>
      `${regiao.nome}: ainda não verificado. A primeira vez lê 90 noites e pode levar vários minutos.`,
    executando: () =>
      d.total ? `Lendo as noites: ${d.feitas} de ${d.total}.` : 'Buscando as noites que faltam…',
    erro: () => `Não foi possível verificar. ${d.mensagem}`,
    pronto: () => {
      const partes = [
        `${regiao.nome}: verificado em ${new Date(d.quando).toLocaleString('pt-BR')}.`,
      ];
      if (!d.ultima_util) {
        partes.push('Nenhuma noite limpa encontrada.');
      } else {
        partes.push(`Última noite aproveitada: ${data(d.ultima_util)}.`);
        partes.push(
          d.suficiente
            ? `Locais com queda: ${d.locais}.` +
                (d.sem_poste ? ` Ignorados por não terem poste cadastrado: ${d.sem_poste}.` : '')
            : 'Ainda não há noites limpas suficientes para comparar.'
        );
      }
      if (d.noites_com_erro) {
        partes.push(`Noites que falharam: ${d.noites_com_erro}. Verifique de novo para completar.`);
      }
      return partes.join(' ');
    },
  }[d.estado]();
}

async function acompanharDiario(iniciar = false) {
  clearTimeout(relogioDiario);
  if (!municipio) {
    $('estado-diario').textContent = 'Escolha um município na aba Análise.';
    $('verificar-diario').disabled = true;
    return;
  }
  const alvo = municipio;
  try {
    const d = iniciar ? await api(`api/diario/${alvo.id}`, {}) : await api(`api/diario/${alvo.id}`);
    if (alvo !== municipio) {
      return;
    }
    mostrarDiario(d);
    if (d.estado === 'executando') {
      relogioDiario = setTimeout(acompanharDiario, 2000);
    } else {
      await carregarChamados();
    }
  } catch (e) {
    $('estado-diario').textContent = e.message;
    $('verificar-diario').disabled = false;
  }
}
$('verificar-diario').addEventListener('click', () => acompanharDiario(true));

$('email').value = localStorage.getItem('email-concessionaria') ?? '';
$('email').addEventListener('change', () =>
  localStorage.setItem('email-concessionaria', $('email').value)
);
atualizarPostes();
acompanharDiario();
carregarChamados().catch((e) => estadoChamados(e.message));

// ---------- Início ----------

function sugerirComparacao() {
  const mes = $('mes').value;
  const opcoes = new Set([...$('comparar').options].map((o) => o.value));
  const anterior = [1, 2, 3, 4, 5]
    .map((n) => `${Number(mes.slice(0, 4)) - n}${mes.slice(4)}`)
    .find((m) => opcoes.has(m));
  $('comparar').value = anterior ?? '';
}

async function iniciar() {
  try {
    const [lista, meses] = await Promise.all([api('api/municipios'), api('api/meses')]);
    municipios = new Map(lista.map((m) => [`${m.nome} - ${m.uf}`.toLowerCase(), m]));
    $('lista').append(...lista.map((m) => new Option('', `${m.nome} - ${m.uf}`)));
    const opcoes = () => meses.toReversed().map((m) => new Option(nomeMes(m), m));
    $('mes').append(...opcoes());
    $('comparar').append(new Option('Não comparar', ''), ...opcoes());
    sugerirComparacao();
    ['busca', 'mes', 'comparar'].forEach((id) => ($(id).disabled = false));
    const ultimo = new Date(`${meses.at(-1)}-28`);
    const atraso = Math.round((Date.now() - ultimo) / (30.4 * 864e5));
    estado('Escolha um município ou desenhe uma área no mapa.');
    if (atraso > 3) {
      $('atraso').textContent =
        `Imagem mais recente: ${nomeMes(meses.at(-1))} (há ${atraso} meses). Para falhas recentes, use o alerta diário, na aba Chamados.`;
    }
    const inicial = lista.find((m) => m.id === location.hash.slice(1));
    if (inicial) {
      $('busca').value = `${inicial.nome} - ${inicial.uf}`;
      escolherMunicipio();
    }
  } catch (e) {
    estado(`Não foi possível carregar os dados. ${e.message}`, true);
  }
}
iniciar();
