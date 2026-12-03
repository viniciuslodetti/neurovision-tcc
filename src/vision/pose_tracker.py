from pathlib import Path
import cv2
import mediapipe as mp
from mediapipe.tasks.python import BaseOptions, vision

MODEL_PATH = Path(__file__).resolve().parents[2] / "models" / "pose_landmarker.task"


class PoseTracker:
    def __init__(self):
        if not MODEL_PATH.exists():
            raise FileNotFoundError(f"Modelo não encontrado: {MODEL_PATH} (veja o README)")

        options = vision.PoseLandmarkerOptions(
            base_options=BaseOptions(model_asset_path=str(MODEL_PATH)),
            # Mesmo modo do rosto: frames em ordem, cada um com seu timestamp.
            running_mode=vision.RunningMode.VIDEO,
            num_poses=1,
        )
        self.landmarker = vision.PoseLandmarker.create_from_options(options)

    def process(self, frame_bgr, timestamp_ms):
        # Devolve os 33 pontos do corpo, ou None se não achou ninguém.
        # Cada ponto tem x, y, z normalizados e "visibility" (0 a 1): o quanto
        # o modelo acredita que o ponto está mesmo visível na imagem.
        frame_rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
        image = mp.Image(image_format=mp.ImageFormat.SRGB, data=frame_rgb)
        result = self.landmarker.detect_for_video(image, int(timestamp_ms))

        if not result.pose_landmarks:
            return None
        return result.pose_landmarks[0]

    def close(self):
        self.landmarker.close()
