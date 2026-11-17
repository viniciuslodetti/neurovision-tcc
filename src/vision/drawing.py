import cv2


def draw_face_points(frame, landmarks, radius=2):
    """Desenha um ponto verde em cada landmark do rosto."""
    height, width = frame.shape[:2]
    for point in landmarks:
        # Os pontos vêm normalizados (0 a 1); aqui viram posição em pixels.
        x = int(point.x * width)
        y = int(point.y * height)
        cv2.circle(frame, (x, y), radius, (0, 255, 0), -1)


def draw_eye_points(frame, landmarks, eye, radius=4):
    """Destaca em amarelo os 6 pontos usados no cálculo do EAR de um olho."""
    height, width = frame.shape[:2]
    for index in eye:
        x = int(landmarks[index].x * width)
        y = int(landmarks[index].y * height)
        cv2.circle(frame, (x, y), radius, (0, 255, 255), -1)


def draw_shoulder_points(frame, landmarks, shoulders, radius=8, thickness=2):
    """Desenha os ombros em magenta, ligados por uma linha (a largura usada
    para normalizar a medida)."""
    height, width = frame.shape[:2]
    points = [(int(landmarks[i].x * width), int(landmarks[i].y * height)) for i in shoulders]
    cv2.line(frame, points[0], points[1], (255, 0, 255), thickness, cv2.LINE_AA)
    for point in points:
        cv2.circle(frame, point, radius, (255, 0, 255), -1, cv2.LINE_AA)
