import math

from config import (HEAD_FILTER_BETA, HEAD_FILTER_MIN_CUTOFF, HEAD_MIN_AMPLITUDE,
                    HEAD_RETURN_FRACTION, HEAD_RETURN_TIMEOUT_MS, HEAD_SPEED_END,
                    HEAD_SPEED_START)
from events import Event
from filters import OneEuroFilter

# Estados da cabeça. Um movimento brusco é:
# NEUTRO -> INICIADO -> (pico: conta 1) -> RETORNO -> NEUTRO
NEUTRAL, STARTED, RETURNING = "NEUTRO", "INICIADO", "RETORNO"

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
    def __init__(self):
        self.filters = {axis: OneEuroFilter(HEAD_FILTER_MIN_CUTOFF, HEAD_FILTER_BETA)
                        for axis in DIRECTIONS}
        self.angles = {}                                # ângulos filtrados
        self.speeds = {axis: 0.0 for axis in DIRECTIONS}  # graus por segundo
        self.last_ms = None
        self.state = NEUTRAL
        self.excursion = 0.0
        self.counts = {name: 0 for names in DIRECTIONS.values() for name in names}

    @property
    def moving(self):
        # Verdadeiro durante um movimento brusco já confirmado pela amplitude.
        # Usado para bloquear a contagem de piscadas.
        if self.state == STARTED:
            return self.excursion >= HEAD_MIN_AMPLITUDE
        return self.state == RETURNING

    def update(self, timestamp_ms, raw_angles):
        # 1) Filtra os ângulos e só depois calcula a velocidade.
        previous = self.angles
        self.angles = {axis: self.filters[axis].update(timestamp_ms / 1000, raw_angles[axis])
                       for axis in DIRECTIONS}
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

        if self.state == STARTED:
            # Velocidade e deslocamento no sentido do movimento.
            speed = self.speeds[self.axis] * self.sign
            self.peak_speed = max(self.peak_speed, speed)
            self.excursion = max(self.excursion,
                                 (self.angles[self.axis] - self.start_angle) * self.sign)
            if speed < HEAD_SPEED_END:
                # Parou ou inverteu: chegou ao pico. A amplitude confirma.
                if self.excursion >= HEAD_MIN_AMPLITUDE:
                    events.append(self._emit(timestamp_ms))
                    self.state = RETURNING
                    self.peak_ms = timestamp_ms
                else:
                    self.state = NEUTRAL  # rápido mas curto demais: não conta

        elif self.state == RETURNING:
            # A volta não pode virar um segundo evento na direção oposta.
            # Só aceita movimento novo quando a cabeça já voltou boa parte do
            # caminho E parou, ou quando passou o tempo limite (a pessoa pode
            # ter ficado na posição nova, sem voltar).
            remaining = abs(self.angles[self.axis] - self.start_angle)
            returned = remaining <= self.excursion * HEAD_RETURN_FRACTION
            stopped = abs(self.speeds[self.axis]) < HEAD_SPEED_END
            timed_out = timestamp_ms - self.peak_ms >= HEAD_RETURN_TIMEOUT_MS
            if (returned and stopped) or timed_out:
                self.state = NEUTRAL

        return events

    def _emit(self, timestamp_ms):
        positive, negative = DIRECTIONS[self.axis]
        direction = positive if self.sign > 0 else negative
        self.counts[direction] += 1
        return Event(
            kind="head",
            direction=direction,
            timestamp_ms=self.start_ms,
            duration_ms=timestamp_ms - self.start_ms,
            amplitude=self.excursion,
            peak_velocity=self.peak_speed,
        )
