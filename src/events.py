from dataclasses import dataclass


@dataclass
class Event:
    kind: str             # "blink" ou "head"
    direction: str        # piscada: left, right, both
                          # cabeça: left, right, up, down, tilt_left, tilt_right
    timestamp_ms: float   # início do movimento
    duration_ms: float    # piscada: do fechar ao abrir; cabeça: do início ao pico
    amplitude: float      # piscada: fração que o olho fechou (0 a 1); cabeça: graus
    peak_velocity: float  # piscada: fração por segundo; cabeça: graus por segundo
