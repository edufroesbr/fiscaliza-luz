'use strict';

// Envia a gravação em partes. Só aparece para quem abriu o link de convite (…/trajeto.html#convite=código).
const ERROS_SEGUIDOS = 6;

const convite = (() => {
  const novo = new URLSearchParams(location.hash.slice(1)).get('convite');
  if (novo) {
    history.replaceState(null, '', location.pathname); // o código não fica à vista na barra
    try {
      localStorage.setItem('convite', novo);
    } catch {
      // navegação privada: vale só até fechar a página
    }
    return novo;
  }
  try {
    return localStorage.getItem('convite');
  } catch {
    return null;
  }
})();

const responder = (texto) => (el('resposta').textContent = texto);
const esperar = (ms) => new Promise((ok) => setTimeout(ok, ms));

async function pedir(caminho, opcoes = {}) {
  const r = await fetch(`envio${caminho}`, { ...opcoes, headers: { 'X-Convite': convite } });
  const corpo = await r.json().catch(() => ({}));
  if (r.ok) return corpo;
  const erro = new Error(
    typeof corpo.detail === 'string' ? corpo.detail : 'O servidor não respondeu.'
  );
  erro.definitivo = r.status < 500 && r.status !== 408;
  throw erro;
}

async function enviar() {
  if (!gravacao) return responder('Grave um trajeto primeiro.');
  if (!el('autorizo').checked) return responder('Marque a autorização para enviar.');
  const { video: arquivo, tipo, dados } = gravacao;
  el('enviar').disabled = true;
  el('progresso').hidden = false;
  el('progresso').value = 0;
  responder('Enviando. Deixe esta página aberta.');
  try {
    const { id, parte } = await pedir('', {
      method: 'POST',
      body: JSON.stringify({
        tipo,
        tamanho: arquivo.size,
        inicio: dados.inicio,
        autorizo: true,
        pontos: dados.pontos,
      }),
    });
    let recebido = 0;
    let erros = 0;
    while (recebido < arquivo.size) {
      try {
        const r = await pedir(`/${id}?posicao=${recebido}`, {
          method: 'PUT',
          body: arquivo.slice(recebido, recebido + parte),
        });
        if (r.recebido <= recebido) erros++;
        else erros = 0;
        recebido = r.recebido;
      } catch (erro) {
        if (erro.definitivo) throw erro;
        erros++;
      }
      if (erros >= ERROS_SEGUIDOS) throw new Error('A conexão caiu.');
      if (erros) await esperar(1000 * 2 ** erros);
      el('progresso').value = recebido / arquivo.size;
    }
    gravacao = null;
    el('autorizo').checked = false;
    responder('Recebido. Obrigado! O resultado aparece abaixo em alguns minutos.');
  } catch (erro) {
    responder(`${erro.message} A gravação continua aqui: tente de novo ou baixe os arquivos.`);
  }
  el('progresso').hidden = true;
  el('enviar').disabled = false;
  listar();
}

const ESTADOS = {
  recebendo: 'incompleto',
  recebido: 'em análise',
  analisado: 'analisado',
  recusado: 'recusado',
};

async function listar() {
  let envios;
  try {
    envios = await pedir('');
  } catch (erro) {
    if (erro.definitivo) responder(erro.message);
    return;
  }
  el('enviados').replaceChildren(
    ...envios.map((e) => {
      const item = document.createElement('li');
      const extra =
        e.estado === 'analisado' ? `: ${e.postes} postes vistos` : e.motivo ? `: ${e.motivo}` : '';
      const apagar = document.createElement('button');
      apagar.type = 'button';
      apagar.textContent = 'Apagar';
      apagar.onclick = async () => {
        if (!confirm('Apagar este envio e os resultados dele?')) return;
        await pedir(`/${e.id}`, { method: 'DELETE' }).catch((erro) => responder(erro.message));
        listar();
      };
      item.append(
        `Noite de ${e.noite.split('-').reverse().join('/')}, ${ESTADOS[e.estado]}${extra} `,
        apagar
      );
      return item;
    })
  );
}

if (convite) {
  el('envio').hidden = false;
  el('enviar').onclick = enviar;
  document.addEventListener('gravacao', () => responder('Gravação pronta para enviar.'));
  listar();
}
