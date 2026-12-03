"""Página Nova Sessão: conta os movimentos pela câmera ao vivo ou num vídeo enviado.

A câmera fica em ui/camera.py; aqui fica o modo de vídeo enviado e o resultado,
que é o mesmo nos dois modos.
"""
import os
import tempfile
import time

import cv2
import streamlit as st

import database
import settings
from monitor import Monitor
from ui import camera, live_panel
from ui.overlay import draw
from ui.session_view import show_session
from ui.stats import clock

MODES = ["Câmera ao vivo", "Enviar vídeo"]

# Mandar uma imagem para o navegador a cada frame deixaria tudo lento. A prévia
# é atualizada no máximo PREVIEW_FPS vezes por segundo (pelo relógio, não pela
# contagem de frames), reduzida para PREVIEW_WIDTH pixels e em JPEG: o JPEG
# codifica ~17x mais rápido que o PNG e fica ~8x menor.
PREVIEW_FPS = 15
PREVIEW_WIDTH = 960
JPEG_QUALITY = 80
# Online, cada imagem atravessa a internet até o navegador: imagens demais se
# acumulam na fila e a prévia parece travada. Lá ela é menor e mais espaçada.
ONLINE_PREVIEW_FPS = 4
ONLINE_PREVIEW_WIDTH = 640
ONLINE_JPEG_QUALITY = 70
LOG_EVERY_S = 5  # de quantos em quantos segundos o andamento vai para o log


def preview_settings():
    """(atualizações por segundo, largura, qualidade do JPEG) da prévia."""
    if settings.online():
        return ONLINE_PREVIEW_FPS, ONLINE_PREVIEW_WIDTH, ONLINE_JPEG_QUALITY
    return PREVIEW_FPS, PREVIEW_WIDTH, JPEG_QUALITY

# A prévia preenche a coluna. Vídeo em pé (celular) fica limitado em altura, com
# faixas escuras dos lados, para não empurrar a página para baixo.
PREVIEW_CSS = """<style>
.st-key-preview img { width: 100%; max-height: 70vh; object-fit: contain; background: #170A47; }
</style>"""


def preview_jpeg(frame, max_width, quality):
    """Frame reduzido e codificado em JPEG, pronto para o st.image."""
    height, width = frame.shape[:2]
    if width > max_width:
        frame = cv2.resize(frame, (max_width, int(height * max_width / width)))
    return cv2.imencode(".jpg", frame, [cv2.IMWRITE_JPEG_QUALITY, quality])[1].tobytes()


def process(upload):
    """Roda o núcleo no vídeo enviado, mostrando o andamento, e salva a sessão."""
    # O OpenCV só abre vídeo a partir de um arquivo, então o upload vira um
    # arquivo temporário, apagado no fim.
    suffix = os.path.splitext(upload.name)[1]
    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
        tmp.write(upload.getbuffer())
    try:
        return run_monitor(tmp.name, upload.name)
    finally:
        os.unlink(tmp.name)


def run_monitor(path, file_name):
    video = cv2.VideoCapture(path)
    if not video.isOpened():
        return {"file": file_name, "error": "Não consegui abrir este vídeo."}
    total_frames = max(int(video.get(cv2.CAP_PROP_FRAME_COUNT)), 1)

    # Espaços que vão sendo atualizados durante o processamento.
    st.html(PREVIEW_CSS)
    left, right = st.columns([2, 1])
    with left:
        with st.container(key="preview"):
            preview = st.empty()
        progress = st.progress(0.0, text="Carregando os modelos…")
    with right, st.container(border=True, key="card_live", height="stretch"):
        panel = st.empty()
    live_panel.show_message(panel, "Iniciando", "Carregando os modelos…")

    monitor = Monitor()
    events = []
    calibrated_at = None   # momento do vídeo em que a calibração terminou
    timestamp_ms = 0.0
    frame_count = 0
    last_preview = 0.0     # quando a prévia foi atualizada (relógio, em segundos)
    preview_fps, preview_width, quality = preview_settings()
    started = last_log = time.perf_counter()
    start = settings.now()
    try:
        while True:
            ok, frame = video.read()
            if not ok:
                break
            frame_count += 1
            timestamp_ms = video.get(cv2.CAP_PROP_POS_MSEC)
            result = monitor.process(frame, timestamp_ms)
            events += result.events
            if result.calibrated_now:
                calibrated_at = timestamp_ms

            if time.perf_counter() - last_log >= LOG_EVERY_S:
                # Aparece no log do servidor (no Streamlit Cloud, "Manage app"):
                # mostra se o processamento continua andando e a que velocidade.
                last_log = time.perf_counter()
                elapsed = last_log - started
                print(f"[vídeo] {frame_count}/{total_frames} quadros em {elapsed:.0f} s "
                      f"({elapsed / frame_count * 1000:.0f} ms por quadro)", flush=True)
            if time.perf_counter() - last_preview >= 1 / preview_fps:
                last_preview = time.perf_counter()
                draw(frame, result)
                preview.image(preview_jpeg(frame, preview_width, quality), width="stretch")
                progress.progress(min(frame_count / total_frames, 1.0),
                                  text=f"Processando… {clock(timestamp_ms / 1000)}")
                if result.face is None:
                    hint = "Rosto não encontrado neste trecho do vídeo."
                elif calibrated_at is None:
                    hint = "Medindo o seu normal nos primeiros segundos do vídeo."
                else:
                    hint = "Contando os movimentos do vídeo."
                seconds = 0 if calibrated_at is None else (timestamp_ms - calibrated_at) / 1000
                live_panel.show_numbers(
                    panel, "Calibrando" if calibrated_at is None else "Monitorando", hint,
                    events, seconds)
    finally:
        video.release()
        monitor.close()
    print(f"[vídeo] fim: {frame_count} quadros em {time.perf_counter() - started:.0f} s",
          flush=True)
    end = settings.now()

    session = {"file": file_name, "source": "video", "events": events, "session_id": None,
               "duration_s": None}
    # Regra do banco: sessão sem calibração completa não é salva.
    if calibrated_at is not None:
        session["duration_s"] = (timestamp_ms - calibrated_at) / 1000
        conn = database.connect()
        session["session_id"] = database.save_session(conn, st.session_state.user_id, start,
                                                      end, session["duration_s"], events)
    return session


def show_results(session):
    st.subheader(f"Resultado: {session['file']}")
    if session.get("error"):
        st.error(session["error"])
        return
    if session["session_id"] is None:
        if session.get("source") == "camera":
            st.warning("A sessão foi encerrada antes de terminar a calibração (é preciso "
                       "alguns segundos com o rosto visível). Ela não foi salva.")
        else:
            st.warning("O vídeo acabou antes de terminar a calibração (é preciso alguns "
                       "segundos com o rosto visível). A sessão não foi salva.")
        return
    st.success(f"Sessão salva (nº {session['session_id']}). Ela também aparece no Histórico.")
    show_session(session["events"], session.get("duration_s"))


def show_upload():
    upload = st.file_uploader("Vídeo", type=["mp4", "mov", "avi", "mkv"])
    if upload is not None and st.button("Processar vídeo", type="primary",
                                        icon=":material/play_arrow:", key="process"):
        st.session_state.last_session = process(upload)
        st.rerun()  # redesenha a página só com o resultado, sem a prévia


def show():
    st.title("Nova sessão")
    st.caption("Use a câmera ao vivo ou envie um vídeo seu para contar os movimentos "
               "repetitivos. O sistema só conta movimentos: não faz nenhum diagnóstico. "
               "O vídeo não é gravado.")

    mode = st.segmented_control("Modo", MODES, default=MODES[0], key="session_mode",
                                label_visibility="collapsed")
    # O sistema mede a cabeça e os ombros em relação à câmera: se a câmera se
    # mexe, para ele é o usuário que se mexeu, e conta movimentos que não existiram.
    st.info("**Deixe a câmera parada.** Apoie o notebook, o celular ou a webcam numa "
            "superfície ou num suporte, sem segurar na mão. Se a câmera se mexer, o sistema "
            "entende como movimento seu e conta movimentos a mais.", icon=":material/info:")
    if mode == "Enviar vídeo":
        # Se a câmera estava ligada ao trocar de modo, ela parou: salva o que foi contado.
        camera.save_pending()
        show_upload()
    else:
        camera.show()

    if st.session_state.get("last_session"):
        show_results(st.session_state.last_session)
