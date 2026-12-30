'use strict';

// Grava a parte de cima da câmera e a posição, para achar postes apagados depois (app/trajeto.py).
const PARTE = 0.6; // fração de cima da imagem: pega as luminárias e evita a maior parte de placas e rostos
const DURACAO = 15 * 60 * 1000;
const el = (id) => document.getElementById(id);
const tela = el('tela');
const pincel = tela.getContext('2d');
const video = document.createElement('video');
video.muted = true;
video.playsInline = true;

let gravador = null;
let pontos = [];
let inicio = 0;
let ultima = null;
let trava = null;
let limite = null;
let gravacao = null; // última gravação pronta; envio.js usa

const estado = (texto) => (el('estado').textContent = texto);

function desenhar() {
  if (video.videoWidth)
    pincel.drawImage(
      video,
      0,
      0,
      video.videoWidth,
      video.videoHeight * PARTE,
      0,
      0,
      tela.width,
      tela.height
    );
  requestAnimationFrame(desenhar);
}

function anotarPosicao({ coords: c }) {
  ultima = c;
  el('medidas').textContent =
    `Precisão da posição: ${Math.round(c.accuracy)} m. Pontos gravados: ${pontos.length}.`;
  if (gravador?.state !== 'recording') return;
  pontos.push({
    t: Math.round(performance.now() - inicio),
    lat: c.latitude,
    lon: c.longitude,
    precisao: Math.round(c.accuracy),
    rumo: Number.isFinite(c.heading) ? Math.round(c.heading) : null,
    velocidade: Number.isFinite(c.speed) ? +c.speed.toFixed(1) : null,
  });
}

async function manterAcesa() {
  try {
    if (gravador?.state === 'recording' && !document.hidden)
      trava = await navigator.wakeLock.request('screen');
  } catch {
    // o aparelho não permite; a tela precisa ficar acesa na mão
  }
}
document.addEventListener('visibilitychange', () => {
  if (document.hidden && gravador?.state === 'recording') parar();
});

async function ligar() {
  if (!navigator.mediaDevices?.getUserMedia || !window.MediaRecorder)
    return estado('Este navegador não grava vídeo. Use o Chrome ou o Safari atualizado.');
  try {
    video.srcObject = await navigator.mediaDevices.getUserMedia({
      audio: false,
      video: {
        facingMode: { ideal: 'environment' },
        width: { ideal: 1280 },
        height: { ideal: 720 },
      },
    });
    await video.play();
  } catch {
    return estado('Sem acesso à câmera. Libere a permissão no navegador e tente de novo.');
  }
  desenhar();
  navigator.geolocation.watchPosition(
    anotarPosicao,
    (erro) => {
      if (erro.code === erro.PERMISSION_DENIED)
        estado('Sem acesso à localização. Libere a permissão: sem ela, a gravação não serve.');
      else el('medidas').textContent = 'Sinal de posição perdido. Tentando de novo.';
    },
    { enableHighAccuracy: true, maximumAge: 0 }
  );
  estado('Câmera ligada. Espere a precisão ficar abaixo de 15 m.');
  el('gravar').textContent = 'Começar a gravar';
  el('gravar').onclick = comecar;
}

function comecar() {
  if (!ultima) return estado('Ainda sem posição. Espere alguns segundos.');
  if (video.videoWidth < video.videoHeight) return estado('Deite o celular antes de começar.');
  const tipo = ['video/mp4', 'video/webm'].find((t) => MediaRecorder.isTypeSupported(t));
  const partes = [];
  const quando = new Date();
  pontos = [];
  el('arquivos').replaceChildren();
  gravador = new MediaRecorder(tela.captureStream(10), {
    mimeType: tipo,
    videoBitsPerSecond: 2_000_000,
  });
  gravador.ondataavailable = (e) => e.data.size && partes.push(e.data);
  gravador.onstart = () => {
    inicio = performance.now();
    pontos = [];
    anotarPosicao({ coords: ultima });
  };
  gravador.onstop = () => entregar(partes, tipo, quando);
  gravador.start(1000);
  limite = setTimeout(parar, DURACAO);
  manterAcesa();
  estado('Gravando. Pode seguir o trajeto.');
  el('gravar').textContent = 'Parar';
  el('gravar').onclick = parar;
}

function parar() {
  clearTimeout(limite);
  if (gravador?.state === 'recording') gravador.stop();
  trava?.release();
  trava = null;
  el('gravar').textContent = 'Começar a gravar';
  el('gravar').onclick = comecar;
}

function entregar(partes, tipo, quando) {
  const nome = `trajeto-${quando.toISOString().slice(0, 16).replace(/\D/g, '')}`;
  const dados = {
    inicio: quando.toISOString(),
    parte: PARTE,
    largura: video.videoWidth,
    altura: video.videoHeight,
    pontos,
  };
  const arquivos = [
    new File(partes, `${nome}.${tipo.split('/')[1]}`, { type: tipo }),
    new File([JSON.stringify(dados)], `${nome}.json`, { type: 'application/json' }),
  ];
  estado(`Gravação pronta, com ${pontos.length} posições. Guarde os dois arquivos juntos.`);
  for (const arquivo of arquivos) {
    const link = document.createElement('a');
    link.href = URL.createObjectURL(arquivo);
    link.download = arquivo.name;
    link.textContent = `Baixar ${arquivo.name} (${(arquivo.size / 1e6).toFixed(1)} MB)`;
    el('arquivos').append(link);
  }
  gravacao = { video: arquivos[0], tipo: tipo.split('/')[1], dados };
  document.dispatchEvent(new Event('gravacao'));
}

el('gravar').onclick = ligar;
