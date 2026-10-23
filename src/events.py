from dataclasses import dataclass


@dataclass
class Event:
    kind: str             # "blink", "head" ou "shoulder"
    direction: str        # piscada e ombro: left, right, both
                          # cabeça: left, right, up, down, tilt_left, tilt_right
    timestamp_ms: float   # início do movimento
    duration_ms: float    # piscada: do fechar ao abrir; cabeça e ombro: do início ao pico
    amplitude: float      # piscada: fração que o olho fechou (0 a 1); cabeça: graus;
                          # ombro: subida em fração da largura dos ombros
    peak_velocity: float  # piscada: fração por segundo; cabeça: graus por segundo;
                          # ombro: larguras de ombro por segundo
