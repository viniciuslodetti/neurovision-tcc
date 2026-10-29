import csv
import sys
from pathlib import Path
import cv2

from config import CALIBRATION_SECONDS
from detectors.blink_detector import LEFT_EYE, RIGHT_EYE
from detectors.shoulder_detector import LEFT_SHOULDER, RIGHT_SHOULDER
from monitor import Monitor
from vision.drawing import draw_eye_points, draw_face_points, draw_shoulder_points

def main():
    if len(sys.argv) < 2:
        print("Uso: python src/main.py caminho/do/video.mp4")
        return

    video_path = sys.argv[1]
    video = cv2.VideoCapture(video_path)
    if not video.isOpened():
        print(f"Não consegui abrir o vídeo: {video_path}")
        return

    # FPS declarado no arquivo. Só é usado para a janela tocar em velocidade
    # parecida com a real; os cálculos vão usar o timestamp de cada frame.
    fps = video.get(cv2.CAP_PROP_FPS)
    wait_ms = int(1000 / fps) if fps > 0 else 33
    print(f"Vídeo aberto: {video_path} ({fps:.1f} FPS)")

    # Log: uma linha por frame. Cada etapa acrescenta suas colunas.
    log_path = Path("logs") / (Path(video_path).stem + ".csv")
    log_path.parent.mkdir(exist_ok=True)
    log_file = open(log_path, "w", newline="")
    log = csv.writer(log_file)
    log.writerow(["frame", "timestamp_ms", "face_detected",
                  "ear_left", "ear_right", "blink_left", "blink_right", "calibrating",
                  "state_left", "state_right", "event",
                  "yaw", "pitch", "roll", "head_speed", "head_state", "head_event",
                  "pose_detected", "shoulder_width_px", "shoulder_up_left",
                  "shoulder_up_right", "shoulder_state_left", "shoulder_state_right",
                  "shoulder_event"])

    # O núcleo: MediaPipe, calibração e detectores. Aqui só se mostra e grava.
    monitor = Monitor()

    # WINDOW_NORMAL permite redimensionar a janela (o vídeo pode ser maior que a tela).
    cv2.namedWindow("NeuroVision", cv2.WINDOW_NORMAL)
    cv2.resizeWindow("NeuroVision", 960, 540)

    frame_count = 0
    while True:
        ok, frame = video.read()
        if not ok:  # acabou o vídeo
            break
        frame_count += 1

        # Posição real deste frame dentro do vídeo, em milissegundos.
        timestamp_ms = video.get(cv2.CAP_PROP_POS_MSEC)
        result = monitor.process(frame, timestamp_ms)
        if result.calibrated_now:
            calibrator = monitor.calibrator
            print(f"Calibrado. Olho aberto: esq {calibrator.left.open_ear:.3f}"
                  f"  dir {calibrator.right.open_ear:.3f}"
                  f" | variação: esq {calibrator.left.noise:.4f}"
                  f"  dir {calibrator.right.noise:.4f}")
        print_events(result)

        log.writerow(log_row(frame_count, timestamp_ms, result, monitor))
        draw(frame, frame_count, timestamp_ms, result, monitor)
        cv2.imshow("NeuroVision", frame)

        if cv2.waitKey(wait_ms) & 0xFF == ord("q"):
            break

    video.release()
    monitor.close()
    log_file.close()
    cv2.destroyAllWindows()
    print(f"Fim. {frame_count} frames lidos. Log salvo em {log_path}")
    counts = monitor.counts()
    if counts is None:
        print(f"A calibração não terminou: o vídeo tem menos de {CALIBRATION_SECONDS} s com rosto.")
    else:
        blink, head, shoulder = counts["blink"], counts["head"], counts["shoulder"]
        print(f"Piscadas: esquerda {blink['left']} | direita {blink['right']}"
              f" | ambos {blink['both']}")
        print(f"Cabeça: esquerda {head['left']} | direita {head['right']}"
              f" | cima {head['up']} | baixo {head['down']}"
              f" | inclinação esq {head['tilt_left']} | inclinação dir {head['tilt_right']}")
        print(f"Ombros: esquerdo {shoulder['left']} | direito {shoulder['right']}"
              f" | ambos {shoulder['both']}")


def print_events(result):
    for event in result.events:
        if event.kind == "head":
            print(f"Cabeça  {event.direction:10s} em {event.timestamp_ms / 1000:6.2f} s"
                  f" | amplitude {event.amplitude:.0f} graus"
                  f" | pico {event.peak_velocity:.0f} graus/s")
        elif event.kind == "blink":
            print(f"Piscada {event.direction:10s} em {event.timestamp_ms / 1000:6.2f} s"
                  f" | duração {event.duration_ms:.0f} ms"
                  f" | fechou {event.amplitude * 100:.0f}%")
        else:
            print(f"Ombro   {event.direction:10s} em {event.timestamp_ms / 1000:6.2f} s"
                  f" | subiu {event.amplitude * 100:.0f}% da largura"
                  f" | pico {event.peak_velocity:.2f} larguras/s")


def last_direction(result, kind):
    # Direção do último evento deste tipo no frame, ou "" se não houve.
    directions = [e.direction for e in result.events if e.kind == kind]
    return directions[-1] if directions else ""


def log_row(frame_count, timestamp_ms, result, monitor):
    """Monta a linha do CSV deste frame. Medidas que não existem ficam vazias."""
    face = result.face
    if face is None:
        row = [frame_count, f"{timestamp_ms:.1f}", 0, "", "", "", "",
               int(not monitor.calibrator.done), "", "", "", "", "", "", "", "", ""]
    else:
        state_left = state_right = head_speed = head_state = ""
        if not result.calibrating:
            state_left, state_right = monitor.blink.left.state, monitor.blink.right.state
            head_speed = f"{max(abs(s) for s in monitor.head.speeds.values()):.1f}"
            head_state = monitor.head.state
        angles = result.angles
        row = [frame_count, f"{timestamp_ms:.1f}", 1,
               f"{result.ear_left:.4f}", f"{result.ear_right:.4f}",
               f"{face.blendshapes['eyeBlinkLeft']:.4f}",
               f"{face.blendshapes['eyeBlinkRight']:.4f}",
               int(result.calibrating), state_left, state_right,
               last_direction(result, "blink"),
               f"{angles['yaw']:.2f}", f"{angles['pitch']:.2f}", f"{angles['roll']:.2f}",
               head_speed, head_state, last_direction(result, "head")]

    shoulder_columns = [int(result.pose is not None), "", "", "", "", "", ""]
    if result.shoulders is not None:
        shoulder_columns[1] = f"{result.shoulders[2]:.1f}"
        if monitor.shoulder is not None:
            left, right = monitor.shoulder.left, monitor.shoulder.right
            shoulder_columns[2:] = [f"{left.up:.4f}", f"{right.up:.4f}", left.state,
                                    right.state, last_direction(result, "shoulder")]
    return row + shoulder_columns


def draw(frame, frame_count, timestamp_ms, result, monitor):
    """Desenha pontos e textos na imagem. Só exibição, nenhuma conta."""
    def put(text, y, color):
        cv2.putText(frame, text, (10, y), cv2.FONT_HERSHEY_SIMPLEX, 0.8, color, 2)

    put(f"t = {timestamp_ms / 1000:.2f} s   frame {frame_count}", 30, (0, 255, 0))

    if result.face is not None:
        landmarks = result.face.landmarks
        draw_face_points(frame, landmarks)
        draw_eye_points(frame, landmarks, LEFT_EYE)
        draw_eye_points(frame, landmarks, RIGHT_EYE)
        state_left = state_right = ""
        if not result.calibrating:
            state_left, state_right = monitor.blink.left.state, monitor.blink.right.state
        put(f"EAR esq {result.ear_left:.2f} {state_left}   dir {result.ear_right:.2f} {state_right}",
            65, (0, 255, 255))

    if result.shoulders is not None:
        draw_shoulder_points(frame, result.pose, (LEFT_SHOULDER, RIGHT_SHOULDER))

    counts = monitor.counts()
    if counts is None:
        put(f"Calibrando {monitor.calibrator.elapsed_ms / 1000:.0f}/{CALIBRATION_SECONDS} s",
            100, (0, 200, 255))
        return
    blink, head, shoulder = counts["blink"], counts["head"], counts["shoulder"]
    put(f"Piscadas: esq {blink['left']}  dir {blink['right']}  ambos {blink['both']}",
        100, (0, 200, 255))
    put(f"Cabeca {monitor.head.state}: esq {head['left']}  dir {head['right']}"
        f"  cima {head['up']}  baixo {head['down']}"
        f"  incl.esq {head['tilt_left']}  incl.dir {head['tilt_right']}", 135, (255, 200, 0))
    put(f"Ombros: esq {shoulder['left']}  dir {shoulder['right']}  ambos {shoulder['both']}"
        f"   ({monitor.shoulder.left.state} / {monitor.shoulder.right.state})",
        170, (255, 0, 255))


if __name__ == "__main__":
    main()
