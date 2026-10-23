import cv2

def draw_face_points(frame, landmarks):
    """Desenha um ponto verde em cada landmark do rosto."""
    height, width = frame.shape[:2]
    for point in landmarks:
        # Os pontos vêm normalizados (0 a 1); aqui viram posição em pixels.
        x = int(point.x * width)
        y = int(point.y * height)
        cv2.circle(frame, (x, y), 2, (0, 255, 0), -1)


def draw_eye_points(frame, landmarks, eye):
    """Destaca em amarelo os 6 pontos usados no cálculo do EAR de um olho."""
    height, width = frame.shape[:2]
    for index in eye:
        x = int(landmarks[index].x * width)
        y = int(landmarks[index].y * height)
        cv2.circle(frame, (x, y), 4, (0, 255, 255), -1)


def draw_shoulder_points(frame, landmarks, shoulders):
    """Desenha os ombros em magenta, ligados por uma linha (a largura usada
    para normalizar a medida)."""
    height, width = frame.shape[:2]
    points = [(int(landmarks[i].x * width), int(landmarks[i].y * height)) for i in shoulders]
    cv2.line(frame, points[0], points[1], (255, 0, 255), 2)
    for point in points:
        cv2.circle(frame, point, 8, (255, 0, 255), -1)
