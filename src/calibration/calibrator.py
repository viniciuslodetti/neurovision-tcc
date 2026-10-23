from dataclasses import dataclass
import numpy as np

# Mínimo de frames com rosto para a calibração valer (cerca de 1 s a 30 FPS).
MIN_SAMPLES = 30


@dataclass
class EyeBaseline:
    open_ear: float  # EAR típico do olho aberto (percentil 90)
    noise: float     # variação natural do EAR (MAD)


def summarize(samples):
    values = np.array(samples)
    # P90 e não a média: a pessoa pisca durante a calibração, e as piscadas
    # puxariam a média para baixo. O P90 ignora esses valores baixos.
    open_ear = np.percentile(values, 90)
    # MAD = mediana das distâncias até a mediana. Faz o papel do desvio
    # padrão, mas quase não é afetado por valores extremos (as piscadas).
    noise = np.median(np.abs(values - np.median(values)))
    return EyeBaseline(open_ear=float(open_ear), noise=float(noise))


class Calibrator:
    def __init__(self, duration_s):
        self.duration_ms = duration_s * 1000
        self.start_ms = None
        self.elapsed_ms = 0
        self.left_samples = []
        self.right_samples = []
        self.angle_samples = {"yaw": [], "pitch": [], "roll": []}
        self.shoulder_samples = ([], [])
        self.done = False
        self.left = None     # EyeBaseline do olho esquerdo, quando terminar
        self.right = None    # EyeBaseline do olho direito, quando terminar
        self.neutral = None  # posição de repouso da cabeça, quando terminar
        # Altura de repouso (y em pixels) do ombro esquerdo e do direito.
        # Fica None se os ombros não apareceram; o detector usa então a
        # primeira medida.
        self.shoulder_neutral = (None, None)

    def update(self, timestamp_ms, ear_left, ear_right, angles, shoulders):
        # O relógio começa no primeiro frame com rosto.
        if self.start_ms is None:
            self.start_ms = timestamp_ms
        self.elapsed_ms = timestamp_ms - self.start_ms

        self.left_samples.append(ear_left)
        self.right_samples.append(ear_right)
        for axis in self.angle_samples:
            self.angle_samples[axis].append(angles[axis])
        if shoulders is not None:  # o corpo pode não estar visível neste frame
            self.shoulder_samples[0].append(shoulders[0])
            self.shoulder_samples[1].append(shoulders[1])

        if self.elapsed_ms >= self.duration_ms and len(self.left_samples) >= MIN_SAMPLES:
            self.left = summarize(self.left_samples)
            self.right = summarize(self.right_samples)
            # Mediana e não média: se a cabeça se mexer durante a calibração,
            # esses momentos não puxam o neutro para o lado.
            self.neutral = {axis: float(np.median(samples))
                            for axis, samples in self.angle_samples.items()}
            if self.shoulder_samples[0]:
                # Mediana pelo mesmo motivo: um movimento durante a
                # calibração não desloca o repouso.
                self.shoulder_neutral = tuple(float(np.median(samples))
                                              for samples in self.shoulder_samples)
            self.done = True
