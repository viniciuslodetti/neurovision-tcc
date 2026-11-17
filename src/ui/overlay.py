"""Desenha sobre o frame o que o núcleo encontrou (rosto, olhos e ombros).

Usado pela Nova Sessão nos dois modos: vídeo enviado e câmera ao vivo.

O desenho é feito DEPOIS do núcleo analisar o frame, então não muda a
contagem: serve só para o usuário ver o que está sendo medido.

É o mesmo desenho do main.py (todos os pontos do rosto, os 6 pontos de cada
olho e os ombros), mas com o tamanho proporcional à largura do vídeo. No
main.py os tamanhos são fixos e foram pensados para vídeo Full HD; numa
imagem menor, como a da webcam (640 px), os mesmos pixels ficariam 3 vezes
mais grossos em relação ao rosto e os pontos virariam uma mancha.
"""
from detectors.blink_detector import LEFT_EYE, RIGHT_EYE
from detectors.shoulder_detector import LEFT_SHOULDER, RIGHT_SHOULDER
from vision.drawing import draw_eye_points, draw_face_points, draw_shoulder_points

BASE_WIDTH = 1920  # largura em que os tamanhos do main.py ficam como lá


def size(value, scale, minimum):
    """Tamanho do main.py ajustado à largura do vídeo, sem ficar menor que minimum."""
    return max(minimum, round(value * scale))


def draw(frame, result):
    """Pontos do rosto (verde), dos olhos (amarelo) e ombros (magenta)."""
    scale = frame.shape[1] / BASE_WIDTH
    if result.face is not None:
        draw_face_points(frame, result.face.landmarks, radius=size(2, scale, 1))
        eye = size(4, scale, 2)  # um pouco maiores, para os pontos da piscada se destacarem
        draw_eye_points(frame, result.face.landmarks, LEFT_EYE, radius=eye)
        draw_eye_points(frame, result.face.landmarks, RIGHT_EYE, radius=eye)
    if result.shoulders is not None:
        draw_shoulder_points(frame, result.pose, (LEFT_SHOULDER, RIGHT_SHOULDER),
                             radius=size(8, scale, 3), thickness=size(2, scale, 1))
