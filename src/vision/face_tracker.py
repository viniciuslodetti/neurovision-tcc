from dataclasses import dataclass
from pathlib import Path
import cv2
import mediapipe as mp
from mediapipe.tasks.python import BaseOptions, vision

MODEL_PATH = Path(__file__).resolve().parents[2] / "models" / "face_landmarker.task"


@dataclass
class Face:
    landmarks: list    # 478 pontos, cada um com x, y, z normalizados
    blendshapes: dict  # nome -> valor de 0 a 1 (ex.: "eyeBlinkLeft")
    matrix: object     # matriz 4x4 com a posição e a rotação da cabeça


class FaceTracker:
    def __init__(self):
        if not MODEL_PATH.exists():
            raise FileNotFoundError(f"Modelo não encontrado: {MODEL_PATH} (veja o README)")

        options = vision.FaceLandmarkerOptions(
            base_options=BaseOptions(model_asset_path=str(MODEL_PATH)),
            # Modo VIDEO: os frames chegam em ordem, cada um com seu timestamp,
            # e o MediaPipe aproveita o frame anterior para rastrear o rosto.
            running_mode=vision.RunningMode.VIDEO,
            num_faces=1,
            # Blendshapes: 52 valores de expressão facial, entre eles o
            # fechamento de cada olho.
            output_face_blendshapes=True,
            # Matriz de transformação: diz como a cabeça está girada no espaço.
            output_facial_transformation_matrixes=True,
        )
        self.landmarker = vision.FaceLandmarker.create_from_options(options)

    def process(self, frame_bgr, timestamp_ms):
        # O OpenCV entrega BGR; o MediaPipe espera RGB.
        frame_rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
        image = mp.Image(image_format=mp.ImageFormat.SRGB, data=frame_rgb)

        # O timestamp precisa ser inteiro (ms) e sempre crescente.
        result = self.landmarker.detect_for_video(image, int(timestamp_ms))

        if not result.face_landmarks:
            return None

        # [0] = primeiro (e único) rosto. Os blendshapes viram um dicionário
        # para serem consultados pelo nome.
        blendshapes = {b.category_name: b.score for b in result.face_blendshapes[0]}
        return Face(landmarks=result.face_landmarks[0], blendshapes=blendshapes,
                    matrix=result.facial_transformation_matrixes[0])

    def close(self):
        self.landmarker.close()
