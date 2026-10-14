import math

from config import (HEAD_BLOCK_HOLD_MS, HEAD_FILTER_BETA, HEAD_FILTER_MIN_CUTOFF,
                    HEAD_MIN_AMPLITUDE, HEAD_NEUTRAL_TAU_S, HEAD_SPEED_END,
                    HEAD_SPEED_START)
from events import Event
from filters import OneEuroFilter

# Estados da cabeça: NEUTRO -> INICIADO -> (pico: conta ou não) -> NEUTRO
NEUTRAL, STARTED = "NEUTRO", "INICIADO"

# Para cada eixo: nome da direção quando o ângulo sobe e quando desce.
# "left"/"right" e os lados da inclinação são os da própria pessoa.
DIRECTIONS = {
    "yaw": ("left", "right"),             # virar o rosto para os lados
    "pitch": ("up", "down"),              # levantar ou abaixar o rosto
    "roll": ("tilt_right", "tilt_left"),  # inclinar a cabeça para o ombro
}


def head_angles(matrix):
    # A parte 3x3 da matriz do MediaPipe é a rotação da cabeça. Estas são as
    # fórmulas padrão para separar uma rotação em três ângulos, em graus.
    yaw = math.degrees(math.atan2(-matrix[2][0], math.hypot(matrix[2][1], matrix[2][2])))
    # Sinal trocado para que levantar o rosto seja positivo.
    pitch = -math.degrees(math.atan2(matrix[2][1], matrix[2][2]))
    roll = math.degrees(math.atan2(matrix[1][0], matrix[0][0]))
    return {"yaw": yaw, "pitch": pitch, "roll": roll}


class HeadDetector:
    def __init__(self, neutral):
        self.filters = {axis: OneEuroFilter(HEAD_FILTER_MIN_CUTOFF, HEAD_FILTER_BETA)
                        for axis in DIRECTIONS}
        # Posição de repouso da cabeça em cada eixo. Começa com o valor medido
        # na calibração e vai se ajustando devagar.
        self.neutral = dict(neutral)
        self.angles = {}                                  # ângulos filtrados
        self.speeds = {axis: 0.0 for axis in DIRECTIONS}  # graus por segundo
        self.last_ms = None
        self.state = NEUTRAL
        self.excursion = 0.0
        self.block_until_ms = 0.0
        self.counts = {name: 0 for names in DIRECTIONS.values() for name in names}

    def blocks_blinks(self, timestamp_ms):
        # Verdadeiro durante um movimento rápido e um pouco depois dele.
        return timestamp_ms <= self.block_until_ms

    def update(self, timestamp_ms, raw_angles):
        # 1) Filtra os ângulos e só depois calcula a velocidade.
        previous = self.angles
        self.angles = {axis: self.filters[axis].update(timestamp_ms / 1000, raw_angles[axis])
                       for axis in DIRECTIONS}
        dt = 0.0
        if previous and timestamp_ms > self.last_ms:
            dt = (timestamp_ms - self.last_ms) / 1000
            self.speeds = {axis: (self.angles[axis] - previous[axis]) / dt
                           for axis in DIRECTIONS}
        else:
            previous = self.angles
        previous_ms = self.last_ms if self.last_ms is not None else timestamp_ms
        self.last_ms = timestamp_ms

        # 2) Máquina de estados.
        events = []
        if self.state == NEUTRAL:
            # O eixo que está mais rápido decide. O gatilho é a velocidade.
            axis = max(self.speeds, key=lambda a: abs(self.speeds[a]))
            if abs(self.speeds[axis]) >= HEAD_SPEED_START:
                self.state = STARTED
                self.axis = axis
                self.sign = 1 if self.speeds[axis] > 0 else -1
                self.start_ms = previous_ms
                self.start_angle = previous[axis]
                self.peak_speed = 0.0
                self.excursion = 0.0
            elif abs(self.speeds[axis]) < HEAD_SPEED_END:
                # Cabeça parada: o neutro anda um pouquinho na direção da
                # posição atual (média móvel lenta).
                weight = min(1.0, dt / HEAD_NEUTRAL_TAU_S)
                for a in DIRECTIONS:
                    self.neutral[a] += weight * (self.angles[a] - self.neutral[a])

        if self.state == STARTED:
            # Velocidade e deslocamento no sentido do movimento.
            speed = self.speeds[self.axis] * self.sign
            self.peak_speed = max(self.peak_speed, speed)
            self.excursion = max(self.excursion,
                                 (self.angles[self.axis] - self.start_angle) * self.sign)
            if self.excursion >= HEAD_MIN_AMPLITUDE:
                self.block_until_ms = timestamp_ms + HEAD_BLOCK_HOLD_MS

            if speed < HEAD_SPEED_END:
                # Parou ou inverteu: chegou ao pico. Só conta se a cabeça
                # terminou LONGE do neutro, no sentido do movimento. Se
                # terminou perto do neutro, era a volta de outro movimento.
                away = (self.angles[self.axis] - self.neutral[self.axis]) * self.sign
                amplitude = min(self.excursion, away)
                if amplitude >= HEAD_MIN_AMPLITUDE:
                    events.append(self._emit(timestamp_ms, amplitude))
                self.state = NEUTRAL

        return events

    def _emit(self, timestamp_ms, amplitude):
        positive, negative = DIRECTIONS[self.axis]
        direction = positive if self.sign > 0 else negative
        self.counts[direction] += 1
        return Event(
            kind="head",
            direction=direction,
            timestamp_ms=self.start_ms,
            duration_ms=timestamp_ms - self.start_ms,
            amplitude=amplitude,
            peak_velocity=self.peak_speed,
        )
