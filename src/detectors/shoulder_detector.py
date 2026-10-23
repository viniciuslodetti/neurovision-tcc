import math
from dataclasses import dataclass

from config import (POSE_MIN_VISIBILITY, SHOULDER_FILTER_BETA, SHOULDER_FILTER_MIN_CUTOFF,
                    SHOULDER_MIN_AMPLITUDE, SHOULDER_NEUTRAL_TAU_S, SHOULDER_PAIR_WINDOW_MS,
                    SHOULDER_SPEED_END, SHOULDER_SPEED_START)
from events import Event
from filters import OneEuroFilter

# Índices do Pose Landmarker. "Esquerdo" e "direito" são os da própria pessoa.
LEFT_SHOULDER, RIGHT_SHOULDER = 11, 12

# Estados de um ombro: REPOUSO -> SUBINDO -> (pico: conta ou não) -> REPOUSO
REST, RISING = "REPOUSO", "SUBINDO"


def shoulder_positions(landmarks, width, height):
    """Altura (y em pixels) de cada ombro e a largura entre eles.

    Só os ombros: a orelha do Pose Landmarker é imprecisa e se mexe com a
    cabeça, o que fazia olhar para baixo parecer ombro subindo.

    Devolve None se algum ombro não estiver visível de verdade (o modelo
    "inventa" pontos fora da imagem, com visibilidade baixa).
    """
    if min(landmarks[LEFT_SHOULDER].visibility,
           landmarks[RIGHT_SHOULDER].visibility) < POSE_MIN_VISIBILITY:
        return None

    # Em pixels, para x e y terem a mesma escala.
    left = (landmarks[LEFT_SHOULDER].x * width, landmarks[LEFT_SHOULDER].y * height)
    right = (landmarks[RIGHT_SHOULDER].x * width, landmarks[RIGHT_SHOULDER].y * height)
    return left[1], right[1], math.dist(left, right)


@dataclass
class Lift:
    # Uma subida completa de UM ombro, antes de decidir esquerdo/direito/ambos.
    start_ms: float
    end_ms: float
    amplitude: float   # subida, em fração da largura dos ombros
    peak_speed: float  # larguras de ombro por segundo


class ShoulderStateMachine:
    # Acompanha um ombro. Funciona como o detector de cabeça: a velocidade
    # dispara, a amplitude confirma e o repouso se ajusta devagar.
    def __init__(self, neutral_y):
        self.filter = OneEuroFilter(SHOULDER_FILTER_MIN_CUTOFF, SHOULDER_FILTER_BETA)
        self.neutral_y = neutral_y  # altura de repouso, em pixels
        self.y = None               # altura filtrada, em pixels
        self.last_ms = None
        self.speed = 0.0            # subida em larguras por segundo (+ = subindo)
        self.up = 0.0               # quanto está acima do repouso, em larguras
        self.state = REST

    def update(self, timestamp_ms, y, shoulder_width):
        previous_y, previous_ms = self.y, self.last_ms
        self.y = self.filter.update(timestamp_ms / 1000, y)
        self.last_ms = timestamp_ms
        if self.neutral_y is None:
            self.neutral_y = self.y
        if previous_y is None or timestamp_ms <= previous_ms:
            return None

        # Na imagem, y cresce para baixo: subir é y diminuir. Dividir pela
        # largura dos ombros tira o efeito da distância até a câmera.
        dt = (timestamp_ms - previous_ms) / 1000
        self.speed = (previous_y - self.y) / dt / shoulder_width
        self.up = (self.neutral_y - self.y) / shoulder_width

        if self.state == REST:
            if self.speed >= SHOULDER_SPEED_START:
                self.state = RISING
                self.start_ms = previous_ms
                self.start_y = previous_y
                self.peak_speed = 0.0
                self.excursion = 0.0
            elif abs(self.speed) < SHOULDER_SPEED_END:
                # Ombro parado: o repouso anda um pouquinho na direção da
                # posição atual. Absorve as mudanças lentas de postura.
                weight = min(1.0, dt / SHOULDER_NEUTRAL_TAU_S)
                self.neutral_y += weight * (self.y - self.neutral_y)

        if self.state == RISING:
            self.peak_speed = max(self.peak_speed, self.speed)
            self.excursion = max(self.excursion, (self.start_y - self.y) / shoulder_width)
            if self.speed < SHOULDER_SPEED_END:
                # Parou de subir: chegou ao pico. Conta se subiu o bastante
                # E terminou acima do repouso. Só a subida conta; a descida
                # é a volta e nunca dispara, porque o gatilho é velocidade
                # para cima.
                self.state = REST
                amplitude = min(self.excursion, self.up)
                if amplitude >= SHOULDER_MIN_AMPLITUDE:
                    return Lift(self.start_ms, timestamp_ms, amplitude, self.peak_speed)
        return None


class ShoulderDetector:
    def __init__(self, neutral_left_y, neutral_right_y):
        self.left = ShoulderStateMachine(neutral_left_y)
        self.right = ShoulderStateMachine(neutral_right_y)
        self.pending = {}  # "left"/"right" -> Lift terminada, aguardando decisão
        self.counts = {"left": 0, "right": 0, "both": 0}

    def update(self, timestamp_ms, y_left, y_right, shoulder_width, blocked=False):
        lift_left = self.left.update(timestamp_ms, y_left, shoulder_width)
        lift_right = self.right.update(timestamp_ms, y_right, shoulder_width)

        if blocked:
            # Movimento rápido da cabeça: o corpo costuma ir junto e o Pose
            # se confunde. Nada conta e o que estava em andamento é descartado.
            # Os filtros continuam rodando acima, para não perderem o fio.
            self.left.state = self.right.state = REST
            self.pending.clear()
            return []

        if lift_left:
            self.pending["left"] = lift_left
        if lift_right:
            self.pending["right"] = lift_right

        # Mesma lógica da piscada simultânea: os dois subiram ao mesmo tempo
        # vira UM evento "both", não +1 esquerdo e +1 direito.
        events = []
        if len(self.pending) == 2:
            left, right = self.pending["left"], self.pending["right"]
            if left.start_ms <= right.end_ms and right.start_ms <= left.end_ms:
                events.append(self._emit("both", [left, right]))
                self.pending.clear()
            else:
                side = "left" if left.start_ms < right.start_ms else "right"
                events.append(self._emit(side, [self.pending.pop(side)]))
        elif len(self.pending) == 1:
            side, lift = next(iter(self.pending.items()))
            other = self.right if side == "left" else self.left
            # Se o outro ombro ainda está subindo, espera ele terminar.
            # Senão, espera a janela antes de decidir que foi um só.
            if other.state != RISING and timestamp_ms - lift.end_ms >= SHOULDER_PAIR_WINDOW_MS:
                events.append(self._emit(side, [lift]))
                self.pending.clear()
        return events

    def _emit(self, direction, lifts):
        self.counts[direction] += 1
        start_ms = min(lift.start_ms for lift in lifts)
        return Event(
            kind="shoulder",
            direction=direction,
            timestamp_ms=start_ms,
            duration_ms=max(lift.end_ms for lift in lifts) - start_ms,
            amplitude=max(lift.amplitude for lift in lifts),
            peak_velocity=max(lift.peak_speed for lift in lifts),
        )
