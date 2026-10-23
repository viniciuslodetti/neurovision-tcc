import csv
import sys
from pathlib import Path
import cv2

from calibration.calibrator import Calibrator
from config import CALIBRATION_SECONDS
from detectors.blink_detector import LEFT_EYE, RIGHT_EYE, BlinkDetector, eye_aspect_ratio
from detectors.head_detector import HeadDetector, head_angles
from detectors.shoulder_detector import (LEFT_SHOULDER, RIGHT_SHOULDER, ShoulderDetector,
                                         shoulder_positions)
from vision.drawing import draw_eye_points, draw_face_points, draw_shoulder_points
from vision.face_tracker import FaceTracker
from vision.pose_tracker import PoseTracker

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

    face_tracker = FaceTracker()
    pose_tracker = PoseTracker()
    calibrator = Calibrator(CALIBRATION_SECONDS)
    # Os detectores são criados quando a calibração termina.
    blink_detector = None
    head_detector = None
    shoulder_detector = None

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

        # O MediaPipe analisa o frame limpo, antes de qualquer desenho.
        face = face_tracker.process(frame, timestamp_ms)
        pose = pose_tracker.process(frame, timestamp_ms)

        # Altura dos ombros. None se não achou o corpo ou se os ombros não
        # estão visíveis.
        height, width = frame.shape[:2]
        shoulders = shoulder_positions(pose, width, height) if pose is not None else None

        text = f"t = {timestamp_ms / 1000:.2f} s   frame {frame_count}"
        cv2.putText(frame, text, (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 0), 2)

        if face is None:
            # Sem rosto neste frame: as colunas de medida ficam vazias.
            row = [frame_count, f"{timestamp_ms:.1f}", 0, "", "", "", "",
                   int(not calibrator.done), "", "", "", "", "", "", "", "", ""]
        else:
            ear_left = eye_aspect_ratio(face.landmarks, LEFT_EYE, width, height)
            ear_right = eye_aspect_ratio(face.landmarks, RIGHT_EYE, width, height)
            blink_left = face.blendshapes["eyeBlinkLeft"]
            blink_right = face.blendshapes["eyeBlinkRight"]
            angles = head_angles(face.matrix)
            calibrating = not calibrator.done

            state_left = state_right = event_name = ""
            head_speed = head_state = head_event = ""
            if calibrating:
                calibrator.update(timestamp_ms, ear_left, ear_right, angles, shoulders)
                if calibrator.done:
                    print(f"Calibrado. Olho aberto: esq {calibrator.left.open_ear:.3f}"
                          f"  dir {calibrator.right.open_ear:.3f}"
                          f" | variação: esq {calibrator.left.noise:.4f}"
                          f"  dir {calibrator.right.noise:.4f}")
                    # O detector de piscadas nasce já com os valores deste usuário.
                    blink_detector = BlinkDetector(calibrator.left.open_ear,
                                                   calibrator.right.open_ear)
                    # O de cabeça nasce com a posição de repouso medida.
                    head_detector = HeadDetector(calibrator.neutral)
                    # E o de ombros com a altura de repouso de cada ombro.
                    shoulder_detector = ShoulderDetector(*calibrator.shoulder_neutral)
            else:
                # A cabeça vem primeiro: o resultado dela decide se as
                # piscadas ficam bloqueadas neste frame.
                for event in head_detector.update(timestamp_ms, angles):
                    head_event = event.direction
                    print(f"Cabeça  {event.direction:10s} em {event.timestamp_ms / 1000:6.2f} s"
                          f" | amplitude {event.amplitude:.0f} graus"
                          f" | pico {event.peak_velocity:.0f} graus/s")
                head_speed = f"{max(abs(s) for s in head_detector.speeds.values()):.1f}"
                head_state = head_detector.state

                blocked = head_detector.blocks_blinks(timestamp_ms)
                for event in blink_detector.update(timestamp_ms, ear_left, ear_right,
                                                   blocked=blocked):
                    event_name = event.direction
                    print(f"Piscada {event.direction:10s} em {event.timestamp_ms / 1000:6.2f} s"
                          f" | duração {event.duration_ms:.0f} ms"
                          f" | fechou {event.amplitude * 100:.0f}%")
                state_left = blink_detector.left.state
                state_right = blink_detector.right.state

            row = [frame_count, f"{timestamp_ms:.1f}", 1,
                   f"{ear_left:.4f}", f"{ear_right:.4f}",
                   f"{blink_left:.4f}", f"{blink_right:.4f}",
                   int(calibrating), state_left, state_right, event_name,
                   f"{angles['yaw']:.2f}", f"{angles['pitch']:.2f}",
                   f"{angles['roll']:.2f}", head_speed, head_state, head_event]

            draw_face_points(frame, face.landmarks)
            draw_eye_points(frame, face.landmarks, LEFT_EYE)
            draw_eye_points(frame, face.landmarks, RIGHT_EYE)
            text = f"EAR esq {ear_left:.2f} {state_left}   dir {ear_right:.2f} {state_right}"
            cv2.putText(frame, text, (10, 65), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 255), 2)

        # Ombros: vêm depois da cabeça, porque também ficam bloqueados quando
        # ela faz um movimento rápido. Rodam com ou sem rosto.
        shoulder_columns = [int(pose is not None), "", "", "", "", "", ""]
        if shoulders is not None:
            y_left, y_right, shoulder_width = shoulders
            shoulder_columns[1] = f"{shoulder_width:.1f}"
            draw_shoulder_points(frame, pose, (LEFT_SHOULDER, RIGHT_SHOULDER))
            if shoulder_detector is not None:
                blocked = head_detector.blocks_blinks(timestamp_ms)
                shoulder_event = ""
                for event in shoulder_detector.update(timestamp_ms, y_left, y_right,
                                                      shoulder_width, blocked=blocked):
                    shoulder_event = event.direction
                    print(f"Ombro   {event.direction:10s} em {event.timestamp_ms / 1000:6.2f} s"
                          f" | subiu {event.amplitude * 100:.0f}% da largura"
                          f" | pico {event.peak_velocity:.2f} larguras/s")
                left, right = shoulder_detector.left, shoulder_detector.right
                shoulder_columns[2:] = [f"{left.up:.4f}", f"{right.up:.4f}",
                                        left.state, right.state, shoulder_event]
        log.writerow(row + shoulder_columns)

        if blink_detector is None:
            text = f"Calibrando {calibrator.elapsed_ms / 1000:.0f}/{CALIBRATION_SECONDS} s"
        else:
            counts = blink_detector.counts
            text = f"Piscadas: esq {counts['left']}  dir {counts['right']}  ambos {counts['both']}"
        cv2.putText(frame, text, (10, 100), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 200, 255), 2)

        if head_detector is not None:
            counts = head_detector.counts
            text = (f"Cabeca {head_detector.state}: esq {counts['left']}  dir {counts['right']}"
                    f"  cima {counts['up']}  baixo {counts['down']}"
                    f"  incl.esq {counts['tilt_left']}  incl.dir {counts['tilt_right']}")
            cv2.putText(frame, text, (10, 135), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 200, 0), 2)

        if shoulder_detector is not None:
            counts = shoulder_detector.counts
            text = (f"Ombros: esq {counts['left']}  dir {counts['right']}  ambos {counts['both']}"
                    f"   ({shoulder_detector.left.state} / {shoulder_detector.right.state})")
            cv2.putText(frame, text, (10, 170), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (255, 0, 255), 2)

        cv2.imshow("NeuroVision", frame)

        if cv2.waitKey(wait_ms) & 0xFF == ord("q"):
            break

    video.release()
    face_tracker.close()
    pose_tracker.close()
    log_file.close()
    cv2.destroyAllWindows()
    print(f"Fim. {frame_count} frames lidos. Log salvo em {log_path}")
    if blink_detector is None:
        print(f"A calibração não terminou: o vídeo tem menos de {CALIBRATION_SECONDS} s com rosto.")
    else:
        counts = blink_detector.counts
        print(f"Piscadas: esquerda {counts['left']} | direita {counts['right']}"
              f" | ambos {counts['both']}")
        counts = head_detector.counts
        print(f"Cabeça: esquerda {counts['left']} | direita {counts['right']}"
              f" | cima {counts['up']} | baixo {counts['down']}"
              f" | inclinação esq {counts['tilt_left']} | inclinação dir {counts['tilt_right']}")
        counts = shoulder_detector.counts
        print(f"Ombros: esquerdo {counts['left']} | direito {counts['right']}"
              f" | ambos {counts['both']}")


if __name__ == "__main__":
    main()
