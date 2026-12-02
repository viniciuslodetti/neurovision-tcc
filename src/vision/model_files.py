"""Os modelos do MediaPipe (.task) não ficam no git: são baixados na primeira vez.

No seu computador eles já estão em models/. No servidor (Streamlit Cloud), a
pasta começa vazia e o primeiro uso baixa os dois (uns 13 MB, poucos segundos).
"""
import os
import tempfile
import urllib.request
from pathlib import Path

MODELS_DIR = Path(__file__).resolve().parents[2] / "models"

URLS = {
    "face_landmarker.task": "https://storage.googleapis.com/mediapipe-models/face_landmarker/"
                            "face_landmarker/float16/latest/face_landmarker.task",
    "pose_landmarker.task": "https://storage.googleapis.com/mediapipe-models/pose_landmarker/"
                            "pose_landmarker_full/float16/latest/pose_landmarker_full.task",
}


def model_path(name):
    """Caminho do modelo, baixando antes se ele ainda não existir."""
    path = MODELS_DIR / name
    if not path.exists():
        MODELS_DIR.mkdir(exist_ok=True)
        # Baixa para um arquivo temporário e só depois troca o nome: se duas
        # pessoas abrirem ao mesmo tempo, ninguém lê um arquivo pela metade.
        fd, tmp = tempfile.mkstemp(dir=MODELS_DIR, suffix=".part")
        os.close(fd)
        try:
            urllib.request.urlretrieve(URLS[name], tmp)
            os.replace(tmp, path)
        except Exception as error:
            Path(tmp).unlink(missing_ok=True)
            raise RuntimeError(f"Não consegui baixar o modelo {name}: {error}") from error
    return path
