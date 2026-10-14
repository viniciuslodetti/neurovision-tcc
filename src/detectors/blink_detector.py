import math
from dataclasses import dataclass

from config import (BLINK_CLOSED_RATIO, BLINK_MIN_SPEED, BLINK_PAIR_WINDOW_MS,
                    BLINK_START_RATIO)
from events import Event

# Estados de cada olho. Uma piscada é a volta completa:
# ABERTO -> FECHANDO -> FECHADO -> ABRINDO -> ABERTO
OPEN, CLOSING, CLOSED, OPENING = "ABERTO", "FECHANDO", "FECHADO", "ABRINDO"

# Os 6 pontos de cada olho no Face Landmarker, na ordem P1..P6 do EAR:
#   P1 e P4 = cantos do olho
#   P2 e P3 = pálpebra de cima
#   P6 e P5 = pálpebra de baixo (P6 abaixo de P2, P5 abaixo de P3)
# "Esquerdo" e "direito" são os olhos da própria pessoa, em imagem não espelhada.
LEFT_EYE = (362, 385, 387, 263, 373, 380)
RIGHT_EYE = (33, 160, 158, 133, 153, 144)


def eye_aspect_ratio(landmarks, eye, width, height):
    # x e y vêm como fração da largura e da altura da imagem; z vem na mesma
    # escala de x. Multiplicando, os três ficam em pixels e as distâncias
    # passam a ser reais (sem a distorção de uma imagem mais larga que alta).
    points = []
    for index in eye:
        point = landmarks[index]
        points.append((point.x * width, point.y * height, point.z * width))
    p1, p2, p3, p4, p5, p6 = points

    eye_height = (math.dist(p2, p6) + math.dist(p3, p5)) / 2
    eye_width = math.dist(p1, p4)
    return eye_height / eye_width


@dataclass
class Blink:
    # Uma piscada completa de UM olho, antes de decidir esquerda/direita/ambos.
    start_ms: float
    end_ms: float
    closed_start_ms: float  # primeiro instante com o olho fechado de fato
    closed_end_ms: float    # último instante com o olho fechado de fato
    min_ratio: float        # menor abertura atingida (1 = aberto, 0 = fechado)
    peak_speed: float       # maior velocidade de fechamento, em fração por segundo


class EyeStateMachine:
    def __init__(self, open_ear):
        self.open_ear = open_ear
        self.state = OPEN
        self.ratio = 1.0
        self.last_ms = None

    def update(self, timestamp_ms, ear):
        # Abertura relativa ao olho aberto do usuário: 1.0 = aberto.
        ratio = ear / self.open_ear

        # Velocidade de fechamento desde o frame anterior (positiva = fechando).
        speed = 0.0
        if self.last_ms is not None and timestamp_ms > self.last_ms:
            speed = (self.ratio - ratio) / ((timestamp_ms - self.last_ms) / 1000)
        self.ratio = ratio
        self.last_ms = timestamp_ms

        # Os "if" são em sequência (não "elif") de propósito: a 30 FPS o olho
        # pode ir de aberto a fechado em um único frame, e a máquina precisa
        # conseguir passar por dois estados na mesma chamada.
        if self.state == OPEN and ratio < BLINK_START_RATIO:
            self.state = CLOSING
            self.start_ms = timestamp_ms
            self.min_ratio = ratio
            self.peak_speed = speed

        if self.state != OPEN:
            self.min_ratio = min(self.min_ratio, ratio)
            self.peak_speed = max(self.peak_speed, speed)

        if self.state == CLOSING:
            if ratio < BLINK_CLOSED_RATIO:
                self.state = CLOSED
                self.closed_start_ms = timestamp_ms
            elif ratio >= BLINK_START_RATIO:
                self.state = OPEN  # voltou sem fechar: não é piscada

        if self.state == CLOSED:
            if ratio >= BLINK_CLOSED_RATIO:
                self.state = OPENING
            else:
                self.closed_end_ms = timestamp_ms

        if self.state == OPENING:
            if ratio >= BLINK_START_RATIO:
                self.state = OPEN
                # Piscada é rápida. Fechamento lento (apertar os olhos, olhar
                # para baixo) completa a volta mas não conta.
                if self.peak_speed >= BLINK_MIN_SPEED:
                    return Blink(self.start_ms, timestamp_ms, self.closed_start_ms,
                                 self.closed_end_ms, self.min_ratio, self.peak_speed)
                return None
            if ratio < BLINK_CLOSED_RATIO:
                self.state = CLOSED  # fechou de novo antes de abrir
                self.closed_end_ms = timestamp_ms

        return None


class BlinkDetector:
    def __init__(self, left_open_ear, right_open_ear):
        self.left = EyeStateMachine(left_open_ear)
        self.right = EyeStateMachine(right_open_ear)
        self.pending = {}  # "left"/"right" -> Blink terminada, aguardando decisão
        self.counts = {"left": 0, "right": 0, "both": 0}

    def update(self, timestamp_ms, ear_left, ear_right, blocked=False):
        if blocked:
            # Movimento brusco da cabeça altera o EAR sem o olho ter fechado.
            # Enquanto ele dura, nada é contado e o que estava em andamento
            # é descartado.
            self.left.state = OPEN
            self.right.state = OPEN
            self.pending.clear()
            return []

        blink = self.left.update(timestamp_ms, ear_left)
        if blink:
            self.pending["left"] = blink
        blink = self.right.update(timestamp_ms, ear_right)
        if blink:
            self.pending["right"] = blink

        events = []
        if len(self.pending) == 2:
            left, right = self.pending["left"], self.pending["right"]
            if (left.closed_start_ms <= right.closed_end_ms
                    and right.closed_start_ms <= left.closed_end_ms):
                # Os dois olhos estiveram FECHADOS ao mesmo tempo: um evento só.
                # Compara só o trecho fechado de fato, porque depois de piscar
                # um olho pode demorar a reabrir por completo enquanto o outro
                # já está piscando.
                events.append(self._emit("both", [left, right]))
                self.pending.clear()
            else:
                # Piscadas separadas no tempo: sai a que fechou primeiro.
                side = "left" if left.closed_start_ms < right.closed_start_ms else "right"
                events.append(self._emit(side, [self.pending.pop(side)]))
        elif len(self.pending) == 1:
            side, blink = next(iter(self.pending.items()))
            other = self.right if side == "left" else self.left
            # Se o outro olho ainda está no meio de uma piscada, espera ele
            # terminar. Senão, espera a janela antes de decidir que foi um só.
            other_busy = other.state in (CLOSED, OPENING)
            if not other_busy and timestamp_ms - blink.end_ms >= BLINK_PAIR_WINDOW_MS:
                events.append(self._emit(side, [blink]))
                self.pending.clear()
        return events

    def _emit(self, direction, blinks):
        self.counts[direction] += 1
        start_ms = min(b.start_ms for b in blinks)
        end_ms = max(b.end_ms for b in blinks)
        return Event(
            kind="blink",
            direction=direction,
            timestamp_ms=start_ms,
            duration_ms=end_ms - start_ms,
            amplitude=1 - sum(b.min_ratio for b in blinks) / len(blinks),
            peak_velocity=max(b.peak_speed for b in blinks),
        )
