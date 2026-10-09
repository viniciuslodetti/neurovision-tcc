import math


def smoothing_factor(dt, cutoff):
    # Peso da amostra nova (0 a 1). Corte alto = peso alto = suaviza pouco.
    tau = 1 / (2 * math.pi * cutoff)
    return 1 / (1 + tau / dt)


class OneEuroFilter:
    # Filtro One Euro (Casiez, Roussel e Vogel, 2012). Suaviza muito quando o
    # sinal está quase parado (tira o tremor) e pouco quando ele muda rápido
    # (não atrasa o movimento).
    def __init__(self, min_cutoff, beta, d_cutoff=1.0):
        self.min_cutoff = min_cutoff  # suavização com o sinal parado (Hz)
        self.beta = beta              # quanto a suavização diminui com a velocidade
        self.d_cutoff = d_cutoff      # suavização da própria velocidade (Hz)
        self.last_time = None
        self.last_value = None
        self.last_speed = 0.0

    def update(self, time_s, value):
        if self.last_time is None or time_s <= self.last_time:
            self.last_time = time_s
            self.last_value = value
            return value

        dt = time_s - self.last_time

        # Velocidade bruta, suavizada com corte fixo.
        speed = (value - self.last_value) / dt
        a = smoothing_factor(dt, self.d_cutoff)
        speed = a * speed + (1 - a) * self.last_speed

        # Quanto mais rápido, maior o corte e menor a suavização.
        cutoff = self.min_cutoff + self.beta * abs(speed)
        a = smoothing_factor(dt, cutoff)
        filtered = a * value + (1 - a) * self.last_value

        self.last_time = time_s
        self.last_value = filtered
        self.last_speed = speed
        return filtered
