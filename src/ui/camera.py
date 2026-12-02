"""Câmera ao vivo da Nova Sessão: conta os movimentos enquanto a webcam filma.

A imagem vai do navegador para o Python pelo streamlit-webrtc (WebRTC, o mesmo
jeito das chamadas de vídeo), sem passar pelo st.image, por isso fica fluida.

Duas partes rodam ao mesmo tempo:
- o streamlit-webrtc chama LiveSession.on_frame numa thread separada, para
  cada frame da câmera: o frame passa pelo núcleo (Monitor) e volta desenhado;
- a página lê os contadores (LiveSession.snapshot) a cada REFRESH_S segundos.
Um lock impede que as duas mexam nos mesmos dados ao mesmo tempo.

O vídeo não é gravado: só os movimentos vão para o banco.
"""
import threading
import time

import av
import cv2
import streamlit as st
from aiortc.codecs import vpx
from streamlit_webrtc import WebRtcMode, webrtc_streamer

import database
import settings
from config import CALIBRATION_SECONDS
from monitor import Monitor
from ui import live_panel
from ui.overlay import draw

REFRESH_S = 0.5  # de quanto em quanto tempo os contadores da página são atualizados

# 640x480 basta para o MediaPipe e deixa cada frame rápido de processar.
CAMERA = {"video": {"width": {"ideal": 640}, "height": {"ideal": 480}}, "audio": False}

# Qualidade da imagem que VOLTA para a tela (já com os desenhos). O codificador
# de vídeo (VP8) da biblioteca aiortc começa em 250-500 kbps e só sobe aos
# poucos, então a imagem ficava borrada no começo da sessão. Como o sistema roda
# no próprio computador (localhost), a rede não é limite: começa em 2 Mbps.
# Medido com a câmera falsa: imagem bem mais nítida já nos primeiros segundos.
# Não muda a contagem: o núcleo analisa a imagem que chega, não a que volta.
vpx.MIN_BITRATE = 1_500_000
vpx.DEFAULT_BITRATE = 2_000_000
vpx.MAX_BITRATE = 4_000_000

# Textos dos botões e avisos do streamlit-webrtc (o padrão é em inglês).
TEXTS = {
    "start": "Iniciar sessão",
    "stop": "Encerrar sessão",
    "select_device": "Escolher câmera",
    "select_camera": "Câmera",
    "media_api_not_available": "Este navegador não dá acesso à câmera.",
    "device_ask_permission": "Permita o acesso à câmera no aviso do navegador.",
    "device_not_available": "Nenhuma câmera encontrada.",
    "device_access_denied": "O acesso à câmera foi negado. Libere nas configurações "
                            "do navegador (ícone ao lado do endereço).",
}


def rtc_configuration():
    """Servidores que ajudam a câmera a se conectar com o servidor do app.

    No seu computador não precisa de nada. Online, o vídeo atravessa a internet
    e muitas redes (4G, Wi-Fi de faculdade) bloqueiam a conexão direta: um
    servidor TURN repassa o vídeo. Com TURN_URLS configurado, usa esse TURN;
    sem ele, o streamlit-webrtc procura sozinho as chaves da Cloudflare (ou da
    Twilio) e, se não houver nenhuma, usa só o STUN público do Google.
    """
    urls = settings.get("TURN_URLS")
    if not urls:
        return None
    return {"iceServers": [
        {"urls": ["stun:stun.l.google.com:19302"]},
        {"urls": [url.strip() for url in urls.split(",")],
         "username": settings.get("TURN_USERNAME"), "credential": settings.get("TURN_CREDENTIAL")},
    ]}


class LiveSession:
    """Estado de uma sessão ao vivo, do primeiro frame até "Encerrar sessão"."""

    def __init__(self):
        self.lock = threading.Lock()
        self.monitor = None        # criado no primeiro frame (carrega os modelos)
        self.events = []
        self.started_at = None     # data e hora do primeiro frame
        self.last_frame_at = None  # data e hora do último frame
        self.first_time = None     # tempo (s) do primeiro frame, base do timestamp
        self.timestamp_ms = 0.0    # tempo do último frame desde o início
        self.calibrated_at = None  # timestamp em que a calibração terminou
        self.face_seen = False     # o rosto apareceu no último frame
        self.error = None
        self.closed = False        # encerrada: não processa mais frames

    @property
    def started(self):
        return self.monitor is not None

    def on_frame(self, frame):
        """Chamado pelo streamlit-webrtc a cada frame da câmera (em outra thread)."""
        image = frame.to_ndarray(format="bgr24")
        with self.lock:
            if self.closed or self.error:
                return frame
            try:
                if self.monitor is None:
                    self.monitor = Monitor()
                    self.started_at = settings.now()
                result = self.monitor.process(image, self.next_timestamp(frame))
            except Exception as error:  # ex.: modelo do MediaPipe faltando
                self.error = str(error)
                return frame
            self.last_frame_at = settings.now()
            self.events += result.events
            self.face_seen = result.face is not None
            if result.calibrated_now:
                self.calibrated_at = self.timestamp_ms
        draw(image, result)
        # Espelhada só na tela, como um espelho. O núcleo analisou a imagem
        # original, então esquerda e direita continuam sendo as do usuário.
        return av.VideoFrame.from_ndarray(cv2.flip(image, 1), format="bgr24")

    def next_timestamp(self, frame):
        """Milissegundos desde o primeiro frame, pelo horário em que a câmera o filmou."""
        now = frame.time if frame.time is not None else time.perf_counter()
        if self.first_time is None:
            self.first_time = now
        # O MediaPipe exige um timestamp sempre crescente.
        self.timestamp_ms = max((now - self.first_time) * 1000, self.timestamp_ms + 1)
        return self.timestamp_ms

    def snapshot(self):
        """Cópia dos números do momento, para a página mostrar."""
        with self.lock:
            return {"started": self.started, "face": self.face_seen,
                    "calibrated_at": self.calibrated_at, "timestamp_ms": self.timestamp_ms,
                    "events": list(self.events), "error": self.error}

    def finish(self):
        """Para de processar, libera os modelos e devolve os dados da sessão."""
        with self.lock:
            self.closed = True
            if self.monitor is not None:
                self.monitor.close()
            duration_s = None
            if self.calibrated_at is not None:
                duration_s = (self.timestamp_ms - self.calibrated_at) / 1000
            return self.started_at, self.last_frame_at, duration_s, list(self.events)


def save_pending():
    """Salva a sessão ao vivo que parou de receber frames e ainda não foi salva.

    Acontece ao clicar em "Encerrar sessão", e também quando o usuário troca
    de modo ou de página no meio da sessão (a câmera para sozinha).
    """
    live = st.session_state.get("live")
    if live is None or live.closed or not live.started:
        return False
    start, end, duration_s, events = live.finish()
    session = {"file": "câmera ao vivo", "source": "camera", "events": events,
               "session_id": None, "duration_s": duration_s}
    # Regra do banco: sessão sem calibração completa não é salva.
    if duration_s is not None:
        session["session_id"] = database.save_session(
            database.connect(), st.session_state.user_id, start, end, duration_s, events)
    st.session_state.last_session = session
    return True


def show_status(snapshot, panel):
    """Atualiza o painel da direita com os números do momento."""
    if snapshot["error"]:
        live_panel.show_message(panel, "Erro", f"O processamento parou: {snapshot['error']}")
        return
    calibrated_at = snapshot["calibrated_at"]
    if not snapshot["started"]:
        status, hint = "Iniciando", "Carregando os modelos…"
    elif calibrated_at is None:
        status = "Calibrando"
        if snapshot["face"]:
            hint = (f"Fique parado olhando para a câmera por uns {CALIBRATION_SECONDS} "
                    "segundos. O sistema está medindo o seu normal.")
        else:
            hint = "Rosto não encontrado: centralize o rosto na câmera."
    else:
        status = "Monitorando"
        if snapshot["face"]:
            hint = "Pode seguir normalmente. Clique em “Encerrar sessão” para salvar."
        else:
            hint = "Rosto fora da câmera: os olhos e a cabeça não estão sendo contados."

    seconds = 0.0
    if calibrated_at is not None:
        seconds = max(snapshot["timestamp_ms"] - calibrated_at, 0) / 1000
    live_panel.show_numbers(panel, status, hint, snapshot["events"], seconds)


def show():
    """Câmera com os pontos desenhados e, ao lado, os contadores ao vivo."""
    live = st.session_state.get("live")
    if live is None or live.closed:
        live = st.session_state.live = LiveSession()

    left, right = st.columns([2, 1])
    with left:
        ctx = webrtc_streamer(
            key="camera", mode=WebRtcMode.SENDRECV, video_frame_callback=live.on_frame,
            media_stream_constraints=CAMERA, translations=TEXTS,
            rtc_configuration=rtc_configuration(),
            media_toggle_controls=False,  # sem botão de pausar a câmera no meio da sessão
            video_html_attrs={"autoPlay": True, "muted": True, "style": {"width": "100%"}})
    with right, st.container(border=True, key="card_live", height="stretch"):
        panel = st.empty()

    if not ctx.state.playing:
        # Câmera parada com uma sessão em andamento: foi encerrada agora (ou o
        # usuário saiu da página no meio). Salva e mostra o resultado.
        if save_pending():
            st.rerun()
        live_panel.show_message(
            panel, "Pronto", "Clique em “Iniciar sessão” e permita o acesso à câmera. Nos "
            f"primeiros {CALIBRATION_SECONDS} segundos fique parado, olhando para a câmera.")
        return

    st.session_state.last_session = None  # esconde o resultado da sessão anterior
    # Atualiza os contadores até a sessão ser encerrada. Ao clicar em "Encerrar
    # sessão", o Streamlit recarrega a página e interrompe este laço; na
    # recarga a câmera já está parada e save_pending() salva a sessão.
    while True:
        show_status(live.snapshot(), panel)
        time.sleep(REFRESH_S)
