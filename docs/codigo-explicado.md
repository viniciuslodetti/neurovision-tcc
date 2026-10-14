# NeuroVision — o código explicado

Documento único. Explica todo o código, arquivo por arquivo, na ordem em que
os dados passam por ele. É atualizado sempre que o código muda.

## Em uma frase

O programa abre um vídeo, acha o rosto em cada frame, mede os olhos e a
cabeça, e conta piscadas e movimentos bruscos da cabeça.

## O caminho de um frame

```
vídeo ─► frame + tempo ─► FaceTracker ─► 478 pontos + matriz da cabeça
                                              │
                    ┌─────────────────────────┴───────────────────────┐
                    ▼                                                 ▼
          abertura de cada olho (EAR)                  ângulos da cabeça (yaw, pitch, roll)
                    │                                                 │
       nos primeiros segundos: Calibrator guarda tudo e mede o "normal" da pessoa
                    │                                                 │
                    ▼                                                 ▼
            BlinkDetector  ◄──── bloqueia se a cabeça ────    HeadDetector
            conta piscadas       está em movimento rápido     conta movimentos bruscos
                    │                                                 │
                    └──────────────► tela, terminal e CSV ◄───────────┘
```

## Os arquivos

| Arquivo | Para que serve |
|---|---|
| `src/main.py` | junta tudo: lê o vídeo e chama os outros. Não faz contas |
| `src/config.py` | os números que podem ser ajustados |
| `src/vision/face_tracker.py` | fala com o MediaPipe e devolve os pontos do rosto |
| `src/vision/drawing.py` | desenha os pontos na imagem |
| `src/detectors/blink_detector.py` | mede a abertura dos olhos e conta piscadas |
| `src/detectors/head_detector.py` | mede os ângulos da cabeça e conta movimentos bruscos |
| `src/calibration/calibrator.py` | mede o que é normal para o usuário |
| `src/filters.py` | tira o tremor dos ângulos |
| `src/events.py` | o formato de um evento contado |

## Como rodar

```
.venv\Scripts\python.exe src\main.py "videos\video_teste2.mp4"
```

A tecla `q` fecha. O log sai em `logs\<nome do vídeo>.csv`. As linhas
`WARNING: Logging before InitGoogle()` no terminal são avisos internos do
MediaPipe, não são erro.

## Palavras que aparecem muito

| Palavra | Significado |
|---|---|
| frame | uma imagem do vídeo |
| timestamp | o momento do frame dentro do vídeo, em milissegundos |
| landmark | um dos 478 pontos que o MediaPipe marca no rosto |
| EAR | número que diz o quanto o olho está aberto (altura ÷ largura) |
| yaw, pitch, roll | virar o rosto, levantar/abaixar, inclinar para o ombro |
| máquina de estados | código que lembra em que fase está (aberto, fechando...) e só muda de fase quando uma condição acontece |
| `self.algo` | uma informação que o objeto guarda de um frame para o outro |

---

# 1. `src/config.py`

Só números. Ficam juntos para ajustar sem caçar pelo código.

```python
CALIBRATION_SECONDS = 3
```
Quanto dura a calibração. **Está em 3 temporariamente** (os vídeos de teste
são curtos). O valor real é 20.

```python
BLINK_START_RATIO = 0.70
BLINK_CLOSED_RATIO = 0.60
```
Limites da piscada, como fração do olho aberto do usuário. Abaixo de 70% o
olho começou a fechar; abaixo de 60% está fechado.

```python
BLINK_MIN_SPEED = 2.0
```
Velocidade mínima de fechamento para ser piscada. 2,0 significa "fecharia o
olho inteiro em meio segundo". Fechamento mais lento não conta.

```python
BLINK_PAIR_WINDOW_MS = 100
```
Quanto esperar pelo outro olho antes de decidir que só um piscou.

```python
HEAD_FILTER_MIN_CUTOFF = 1.0
HEAD_FILTER_BETA = 0.05
```
Ajustes do filtro que tira o tremor dos ângulos (seção 6).

```python
HEAD_SPEED_START = 100
HEAD_SPEED_END = 30
```
Em graus por segundo. Acima de 100 o movimento da cabeça é candidato a
brusco; abaixo de 30 ele terminou.

```python
HEAD_MIN_AMPLITUDE = 12
```
Em graus. A cabeça precisa terminar a pelo menos 12° da posição de repouso
para o movimento contar.

```python
HEAD_NEUTRAL_TAU_S = 10
```
Em segundos. Quanto tempo a posição de repouso leva para se ajustar a uma
postura nova. Alto de propósito: ela deve mudar devagar.

```python
HEAD_BLOCK_HOLD_MS = 200
```
As piscadas ficam bloqueadas durante um movimento rápido da cabeça e por
mais 200 ms depois.

---

# 2. `src/vision/face_tracker.py`

O MediaPipe é uma rede neural pronta, do Google. Recebe uma imagem e devolve
478 pontos do rosto. Este arquivo é o único que fala com ele.

```python
MODEL_PATH = Path(__file__).resolve().parents[2] / "models" / "face_landmarker.task"
```
Onde está o arquivo do modelo. `__file__` é este próprio arquivo;
`.parents[2]` sobe três pastas até a raiz do projeto. Assim funciona de
qualquer pasta em que o terminal esteja.

```python
@dataclass
class Face:
    landmarks: list
    blendshapes: dict
    matrix: object
```
Uma caixinha com o resultado de um frame. O `@dataclass` cria a classe só
com a lista dos campos.
- `landmarks`: os 478 pontos. Cada um tem `.x`, `.y`, `.z` de 0 a 1 (fração
  da imagem, não pixels).
- `blendshapes`: 52 valores de expressão facial, de 0 a 1, pelo nome.
- `matrix`: tabela 4×4 de números que diz como a cabeça está girada.

```python
class FaceTracker:
    def __init__(self):
        if not MODEL_PATH.exists():
            raise FileNotFoundError(...)
```
`__init__` roda uma vez, na criação. Primeiro confere se o modelo existe,
para dar um erro claro se faltar.

```python
        options = vision.FaceLandmarkerOptions(
            base_options=BaseOptions(model_asset_path=str(MODEL_PATH)),
            running_mode=vision.RunningMode.VIDEO,
            num_faces=1,
            output_face_blendshapes=True,
            output_facial_transformation_matrixes=True,
        )
        self.landmarker = vision.FaceLandmarker.create_from_options(options)
```
Configura e cria o modelo.
- `VIDEO`: os frames chegam em ordem, e o MediaPipe usa o frame anterior para
  achar o rosto no atual. Fica mais estável.
- `num_faces=1`: procura um rosto só.
- As duas últimas opções pedem os blendshapes e a matriz.

```python
    def process(self, frame_bgr, timestamp_ms):
        frame_rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
        image = mp.Image(image_format=mp.ImageFormat.SRGB, data=frame_rgb)
```
O OpenCV guarda as cores como azul-verde-vermelho (BGR) e o MediaPipe quer
vermelho-verde-azul (RGB). A primeira linha converte; a segunda embrulha a
imagem no formato que o MediaPipe aceita.

```python
        result = self.landmarker.detect_for_video(image, int(timestamp_ms))
```
Aqui a rede neural roda. O tempo precisa ser inteiro e sempre crescente.

```python
        if not result.face_landmarks:
            return None
```
Lista vazia quer dizer que não achou rosto. Devolve `None`.

```python
        blendshapes = {b.category_name: b.score for b in result.face_blendshapes[0]}
        return Face(landmarks=result.face_landmarks[0], blendshapes=blendshapes,
                    matrix=result.facial_transformation_matrixes[0])
```
`[0]` é o primeiro rosto. Os blendshapes vêm como lista e viram um
dicionário `{nome: valor}`. Devolve a caixinha `Face`.

```python
    def close(self):
        self.landmarker.close()
```
Libera a memória do modelo no final.

---

# 3. `src/detectors/blink_detector.py` — parte 1: medir o olho

## O que é o EAR

```
              P2        P3
               •        •                     altura do olho
     P1 •                      • P4    EAR = ────────────────
               •        •                     largura do olho
              P6        P5
```

Olho aberto: perto de 0,25 neste usuário. Olho fechado: 0,10 ou menos.
Dividir pela largura faz o número não depender da distância até a câmera.
A medida vem do artigo de Soukupová e Čech (2016).

```python
OPEN, CLOSING, CLOSED, OPENING = "ABERTO", "FECHANDO", "FECHADO", "ABRINDO"
```
Os nomes das quatro fases de um olho (usados na parte 2).

```python
LEFT_EYE = (362, 385, 387, 263, 373, 380)
RIGHT_EYE = (33, 160, 158, 133, 153, 144)
```
Quais dos 478 pontos são P1 a P6 de cada olho, nessa ordem. "Esquerdo" e
"direito" são os olhos da própria pessoa.

```python
def eye_aspect_ratio(landmarks, eye, width, height):
    points = []
    for index in eye:
        point = landmarks[index]
        points.append((point.x * width, point.y * height, point.z * width))
    p1, p2, p3, p4, p5, p6 = points
```
Pega os 6 pontos do olho e converte para pixels.
- Converter é obrigatório: `x` é fração da largura e `y` da altura, que são
  diferentes (1920 e 1080). Sem converter, as distâncias saem distorcidas.
- `z` é a profundidade. Com ela a distância é em 3D, e muda menos quando a
  cabeça gira.
- A última linha dá um nome a cada um dos 6 pontos.

```python
    eye_height = (math.dist(p2, p6) + math.dist(p3, p5)) / 2
    eye_width = math.dist(p1, p4)
    return eye_height / eye_width
```
`math.dist` é a distância em linha reta entre dois pontos. Mede a altura em
dois lugares e tira a média (treme menos), mede a largura, e divide.

---

# 4. `src/calibration/calibrator.py`

Antes de contar, o programa precisa saber o que é normal **para esta
pessoa**: quanto o olho mede aberto e onde a cabeça fica em repouso. A
pessoa não precisa ficar parada; as contas abaixo aguentam movimento.

```python
MIN_SAMPLES = 30
```
Mínimo de frames com rosto para a calibração valer.

```python
@dataclass
class EyeBaseline:
    open_ear: float
    noise: float
```
O resultado de um olho: o EAR típico aberto e o quanto ele varia.

```python
def summarize(samples):
    values = np.array(samples)
    open_ear = np.percentile(values, 90)
    noise = np.median(np.abs(values - np.median(values)))
    return EyeBaseline(open_ear=float(open_ear), noise=float(noise))
```
- `percentile(values, 90)`: o valor abaixo do qual estão 90% das medidas. A
  pessoa pisca durante a calibração e isso puxaria a média para baixo; o
  percentil 90 olha só para a parte alta, onde o olho está aberto.
- A linha do `noise` é o MAD: a distância típica entre cada medida e o valor
  do meio. Mostra o quanto o EAR varia. Hoje é só informativo.

```python
class Calibrator:
    def __init__(self, duration_s):
        self.duration_ms = duration_s * 1000
        self.start_ms = None
        self.elapsed_ms = 0
        self.left_samples = []
        self.right_samples = []
        self.angle_samples = {"yaw": [], "pitch": [], "roll": []}
        self.done = False
        self.left = None
        self.right = None
        self.neutral = None
```
Prepara tudo vazio: a duração, as listas que vão guardar as medidas, e os
resultados (`left`, `right`, `neutral`), que só existem no fim.

```python
    def update(self, timestamp_ms, ear_left, ear_right, angles):
        if self.start_ms is None:
            self.start_ms = timestamp_ms
        self.elapsed_ms = timestamp_ms - self.start_ms
```
Chamado a cada frame com rosto. O relógio começa no primeiro frame, e
`elapsed_ms` é quanto tempo já passou.

```python
        self.left_samples.append(ear_left)
        self.right_samples.append(ear_right)
        for axis in self.angle_samples:
            self.angle_samples[axis].append(angles[axis])
```
Guarda as medidas deste frame nas listas.

```python
        if self.elapsed_ms >= self.duration_ms and len(self.left_samples) >= MIN_SAMPLES:
            self.left = summarize(self.left_samples)
            self.right = summarize(self.right_samples)
            self.neutral = {axis: float(np.median(samples))
                            for axis, samples in self.angle_samples.items()}
            self.done = True
```
Quando o tempo acabou e há medidas suficientes, calcula os resultados.
`neutral` é a mediana (o valor do meio) de cada ângulo: a posição de repouso
da cabeça. Mediana e não média, para um movimento no meio da calibração não
puxar o resultado.

---

# 5. `src/detectors/blink_detector.py` — parte 2: contar piscadas

## A máquina de estados de um olho

```
ABERTO ──abaixo de 70%──► FECHANDO ──abaixo de 60%──► FECHADO
   ▲                         │                           │
   │                  voltou a 70%                  subiu a 60%
   │                  sem fechar:                        ▼
   │                  não conta                       ABRINDO
   └────────────── subiu a 70%: 1 piscada ◄──────────────┘
```

```python
@dataclass
class Blink:
    start_ms: float
    end_ms: float
    closed_start_ms: float
    closed_end_ms: float
    min_ratio: float
    peak_speed: float
```
A piscada de **um** olho: quando começou e terminou, o trecho em que esteve
fechado de fato, o quanto fechou e a maior velocidade.

```python
class EyeStateMachine:
    def __init__(self, open_ear):
        self.open_ear = open_ear
        self.state = OPEN
        self.ratio = 1.0
        self.last_ms = None
```
Uma máquina para cada olho. Guarda o olho aberto do usuário (da calibração),
a fase atual, e a abertura e o tempo do frame anterior.

```python
    def update(self, timestamp_ms, ear):
        ratio = ear / self.open_ear
```
A abertura em relação ao normal da pessoa: 1,0 = aberto, 0,5 = metade. É
isso que torna o limite individual.

```python
        speed = 0.0
        if self.last_ms is not None and timestamp_ms > self.last_ms:
            speed = (self.ratio - ratio) / ((timestamp_ms - self.last_ms) / 1000)
        self.ratio = ratio
        self.last_ms = timestamp_ms
```
Velocidade de fechamento: quanto a abertura caiu desde o frame anterior,
dividido pelo tempo real entre os dois (em segundos). Depois guarda os
valores atuais para o próximo frame.

```python
        if self.state == OPEN and ratio < BLINK_START_RATIO:
            self.state = CLOSING
            self.start_ms = timestamp_ms
            self.min_ratio = ratio
            self.peak_speed = speed
```
ABERTO → FECHANDO: caiu abaixo de 70%. Anota quando começou.

```python
        if self.state != OPEN:
            self.min_ratio = min(self.min_ratio, ratio)
            self.peak_speed = max(self.peak_speed, speed)
```
Durante a piscada, guarda a menor abertura e a maior velocidade.

```python
        if self.state == CLOSING:
            if ratio < BLINK_CLOSED_RATIO:
                self.state = CLOSED
                self.closed_start_ms = timestamp_ms
            elif ratio >= BLINK_START_RATIO:
                self.state = OPEN
```
FECHANDO → FECHADO se caiu abaixo de 60%. Se voltou a 70% sem ter fechado,
volta para ABERTO e **não conta**. É o que acontece com o olho que só
"acompanha" quando o outro pisca.

```python
        if self.state == CLOSED:
            if ratio >= BLINK_CLOSED_RATIO:
                self.state = OPENING
            else:
                self.closed_end_ms = timestamp_ms
```
FECHADO → ABRINDO quando sobe de 60%. Enquanto continua fechado, atualiza o
último instante fechado.

```python
        if self.state == OPENING:
            if ratio >= BLINK_START_RATIO:
                self.state = OPEN
                if self.peak_speed >= BLINK_MIN_SPEED:
                    return Blink(...)
                return None
            if ratio < BLINK_CLOSED_RATIO:
                self.state = CLOSED
                self.closed_end_ms = timestamp_ms
        return None
```
ABRINDO → ABERTO quando sobe de 70%: a volta está completa. Só devolve a
piscada se foi rápida o bastante; fechamento lento não conta. Se fechar de
novo antes de abrir, volta para FECHADO.

Dois detalhes:
- **Dois limites (70% e 60%)** em vez de um: com um só, um valor oscilando
  perto dele contaria várias piscadas falsas.
- **Os `if` são em sequência, não `elif`**: a 30 frames por segundo o olho
  pode ir de aberto a fechado em um frame, e a máquina precisa passar por
  duas fases na mesma chamada.

## Esquerda, direita ou os dois

```python
class BlinkDetector:
    def __init__(self, left_open_ear, right_open_ear):
        self.left = EyeStateMachine(left_open_ear)
        self.right = EyeStateMachine(right_open_ear)
        self.pending = {}
        self.counts = {"left": 0, "right": 0, "both": 0}
```
Uma máquina por olho, uma lista de espera (`pending`) e os três contadores.

```python
    def update(self, timestamp_ms, ear_left, ear_right, blocked=False):
        if blocked:
            self.left.state = OPEN
            self.right.state = OPEN
            self.pending.clear()
            return []
```
Se a cabeça está em movimento rápido, nada é contado e o que estava em
andamento é descartado. Mexer a cabeça altera o EAR sem o olho ter fechado.

```python
        blink = self.left.update(timestamp_ms, ear_left)
        if blink:
            self.pending["left"] = blink
        blink = self.right.update(timestamp_ms, ear_right)
        if blink:
            self.pending["right"] = blink
```
Atualiza as duas máquinas. Uma piscada terminada **não vira evento na
hora**: vai para a espera, para ver o que o outro olho fez.

```python
        events = []
        if len(self.pending) == 2:
            left, right = self.pending["left"], self.pending["right"]
            if (left.closed_start_ms <= right.closed_end_ms
                    and right.closed_start_ms <= left.closed_end_ms):
                events.append(self._emit("both", [left, right]))
                self.pending.clear()
            else:
                side = "left" if left.closed_start_ms < right.closed_start_ms else "right"
                events.append(self._emit(side, [self.pending.pop(side)]))
```
Os dois olhos têm piscada na espera. Se estiveram **fechados ao mesmo
tempo**, é um evento só (`both`). Se não, sai sozinha a que fechou primeiro.
A comparação usa só o trecho fechado de fato, porque depois de piscar um
olho pode demorar a reabrir enquanto o outro já está piscando.

```python
        elif len(self.pending) == 1:
            side, blink = next(iter(self.pending.items()))
            other = self.right if side == "left" else self.left
            other_busy = other.state in (CLOSED, OPENING)
            if not other_busy and timestamp_ms - blink.end_ms >= BLINK_PAIR_WINDOW_MS:
                events.append(self._emit(side, [blink]))
                self.pending.clear()
        return events
```
Só um olho na espera. Vira evento de um olho só quando o outro não está no
meio de uma piscada e já passaram 100 ms.

```python
    def _emit(self, direction, blinks):
        self.counts[direction] += 1
        start_ms = min(b.start_ms for b in blinks)
        end_ms = max(b.end_ms for b in blinks)
        return Event(kind="blink", direction=direction, timestamp_ms=start_ms,
                     duration_ms=end_ms - start_ms,
                     amplitude=1 - sum(b.min_ratio for b in blinks) / len(blinks),
                     peak_velocity=max(b.peak_speed for b in blinks))
```
Soma 1 no contador certo e monta o evento. A amplitude é o quanto o olho
fechou (0 = nada, 1 = tudo).

---

# 6. `src/filters.py`

Os ângulos da cabeça tremem um pouco mesmo com ela parada. Como velocidade é
a diferença entre frames, esse tremor viraria velocidade falsa. O filtro One
Euro (Casiez, Roussel e Vogel, 2012) suaviza muito quando o sinal está
parado e pouco quando ele muda rápido, para não atrasar o movimento.

```python
def smoothing_factor(dt, cutoff):
    tau = 1 / (2 * math.pi * cutoff)
    return 1 / (1 + tau / dt)
```
Devolve o peso do valor novo, de 0 a 1. Peso baixo suaviza muito. `dt` é o
tempo real entre os frames e `cutoff` controla a força do filtro.

```python
class OneEuroFilter:
    def __init__(self, min_cutoff, beta, d_cutoff=1.0):
        ...
        self.last_time = None
        self.last_value = None
        self.last_speed = 0.0
```
Guarda os ajustes e os valores do frame anterior.

```python
    def update(self, time_s, value):
        if self.last_time is None or time_s <= self.last_time:
            self.last_time = time_s
            self.last_value = value
            return value
```
No primeiro valor não há o que suavizar: só guarda e devolve.

```python
        dt = time_s - self.last_time
        speed = (value - self.last_value) / dt
        a = smoothing_factor(dt, self.d_cutoff)
        speed = a * speed + (1 - a) * self.last_speed
```
Calcula a velocidade do sinal e suaviza um pouco essa velocidade.

```python
        cutoff = self.min_cutoff + self.beta * abs(speed)
        a = smoothing_factor(dt, cutoff)
        filtered = a * value + (1 - a) * self.last_value
```
A ideia central: quanto maior a velocidade, maior o `cutoff` e maior o peso
do valor novo. A última linha mistura o valor novo com o anterior.

```python
        self.last_time = time_s
        self.last_value = filtered
        self.last_speed = speed
        return filtered
```
Guarda para o próximo frame e devolve o valor filtrado.

---

# 7. `src/detectors/head_detector.py`

## Os três ângulos

| Ângulo | Movimento | Positivo | Negativo |
|---|---|---|---|
| `yaw` | virar o rosto para os lados | esquerda da pessoa | direita |
| `pitch` | levantar ou abaixar o rosto | para cima | para baixo |
| `roll` | inclinar para o ombro | ombro direito | ombro esquerdo |

## Como separa leve de brusco

Pela **velocidade**. Cabeça parada: cerca de 1 °/s. Os movimentos lentos dos
vídeos de teste ficaram abaixo de 100 °/s. Os contados: de 110 a 550 °/s. Um movimento rápido que
termina **longe da posição de repouso** conta. Um que termina **no repouso**
é a volta de outro movimento e não conta.

```python
NEUTRAL, STARTED = "NEUTRO", "INICIADO"
```
As duas fases da cabeça.

```python
DIRECTIONS = {
    "yaw": ("left", "right"),
    "pitch": ("up", "down"),
    "roll": ("tilt_right", "tilt_left"),
}
```
Para cada ângulo, o nome da direção quando ele sobe e quando desce.

```python
def head_angles(matrix):
    yaw = math.degrees(math.atan2(-matrix[2][0], math.hypot(matrix[2][1], matrix[2][2])))
    pitch = -math.degrees(math.atan2(matrix[2][1], matrix[2][2]))
    roll = math.degrees(math.atan2(matrix[1][0], matrix[0][0]))
    return {"yaw": yaw, "pitch": pitch, "roll": roll}
```
Transforma a matriz do MediaPipe em três ângulos em graus. São as fórmulas
padrão da matemática para isso; `matrix[2][0]` é o número da linha 2, coluna
0 da tabela. O sinal de menos no `pitch` é só para "para cima" ser positivo.

```python
class HeadDetector:
    def __init__(self, neutral):
        self.filters = {axis: OneEuroFilter(HEAD_FILTER_MIN_CUTOFF, HEAD_FILTER_BETA)
                        for axis in DIRECTIONS}
        self.neutral = dict(neutral)
        self.angles = {}
        self.speeds = {axis: 0.0 for axis in DIRECTIONS}
        self.last_ms = None
        self.state = NEUTRAL
        self.excursion = 0.0
        self.block_until_ms = 0.0
        self.counts = {name: 0 for names in DIRECTIONS.values() for name in names}
```
Cria um filtro para cada ângulo, guarda a posição de repouso (`neutral`, que
vem da calibração) e zera o resto: ângulos, velocidades, fase e os seis
contadores.

```python
    def blocks_blinks(self, timestamp_ms):
        return timestamp_ms <= self.block_until_ms
```
Responde se as piscadas devem ficar bloqueadas agora.

```python
    def update(self, timestamp_ms, raw_angles):
        previous = self.angles
        self.angles = {axis: self.filters[axis].update(timestamp_ms / 1000, raw_angles[axis])
                       for axis in DIRECTIONS}
```
Guarda os ângulos do frame anterior e filtra os novos.

```python
        dt = 0.0
        if previous and timestamp_ms > self.last_ms:
            dt = (timestamp_ms - self.last_ms) / 1000
            self.speeds = {axis: (self.angles[axis] - previous[axis]) / dt
                           for axis in DIRECTIONS}
        else:
            previous = self.angles
        previous_ms = self.last_ms if self.last_ms is not None else timestamp_ms
        self.last_ms = timestamp_ms
```
Velocidade de cada ângulo: quanto mudou, dividido pelo tempo real. É
calculada **depois** do filtro, para o tremor não entrar. O `else` cobre o
primeiro frame, em que ainda não há anterior.

```python
        events = []
        if self.state == NEUTRAL:
            axis = max(self.speeds, key=lambda a: abs(self.speeds[a]))
            if abs(self.speeds[axis]) >= HEAD_SPEED_START:
                self.state = STARTED
                self.axis = axis
                self.sign = 1 if self.speeds[axis] > 0 else -1
                self.start_ms = previous_ms
                self.start_angle = previous[axis]
                self.peak_speed = 0.0
                self.excursion = 0.0
```
NEUTRO → INICIADO. A primeira linha escolhe o ângulo que está mais rápido.
Se ele passou de 100 °/s, começa um movimento: anota qual ângulo, o sentido
(`sign`: +1 ou −1), quando e de onde partiu.

```python
            elif abs(self.speeds[axis]) < HEAD_SPEED_END:
                weight = min(1.0, dt / HEAD_NEUTRAL_TAU_S)
                for a in DIRECTIONS:
                    self.neutral[a] += weight * (self.angles[a] - self.neutral[a])
```
Com a cabeça parada, a posição de repouso anda um pouquinho na direção da
posição atual (0,3% por frame). Serve para acompanhar mudanças de postura
ao longo da sessão.

```python
        if self.state == STARTED:
            speed = self.speeds[self.axis] * self.sign
            self.peak_speed = max(self.peak_speed, speed)
            self.excursion = max(self.excursion,
                                 (self.angles[self.axis] - self.start_angle) * self.sign)
            if self.excursion >= HEAD_MIN_AMPLITUDE:
                self.block_until_ms = timestamp_ms + HEAD_BLOCK_HOLD_MS
```
Durante o movimento. Multiplicar por `sign` deixa os valores positivos
enquanto a cabeça segue no mesmo sentido. Guarda a maior velocidade e o
quanto a cabeça já andou (`excursion`). Se já andou 12°, bloqueia as
piscadas até 200 ms depois.

```python
            if speed < HEAD_SPEED_END:
                away = (self.angles[self.axis] - self.neutral[self.axis]) * self.sign
                amplitude = min(self.excursion, away)
                if amplitude >= HEAD_MIN_AMPLITUDE:
                    events.append(self._emit(timestamp_ms, amplitude))
                self.state = NEUTRAL
        return events
```
A velocidade caiu abaixo de 30 °/s: o movimento chegou ao fim.
- `away` é o quanto a cabeça terminou longe do repouso, no sentido em que ia.
- A amplitude é o menor entre "quanto andou" e "quanto ficou longe".
- Se deu 12° ou mais, conta. Uma volta ao repouso tem `away` perto de zero e
  não conta.
- Em qualquer caso, volta para NEUTRO.

```python
    def _emit(self, timestamp_ms, amplitude):
        positive, negative = DIRECTIONS[self.axis]
        direction = positive if self.sign > 0 else negative
        self.counts[direction] += 1
        return Event(kind="head", direction=direction, timestamp_ms=self.start_ms,
                     duration_ms=timestamp_ms - self.start_ms,
                     amplitude=amplitude, peak_velocity=self.peak_speed)
```
Escolhe o nome da direção pelo ângulo e pelo sentido, soma 1 no contador e
monta o evento.

---

# 8. `src/events.py`

```python
@dataclass
class Event:
    kind: str
    direction: str
    timestamp_ms: float
    duration_ms: float
    amplitude: float
    peak_velocity: float
```
O formato de tudo o que é contado. Os dois detectores devolvem o mesmo tipo,
então o resto do sistema (e depois banco de dados e relatórios) trata todos
do mesmo jeito.

| Campo | Piscada | Cabeça |
|---|---|---|
| `kind` | `blink` | `head` |
| `direction` | `left`, `right`, `both` | `left`, `right`, `up`, `down`, `tilt_left`, `tilt_right` |
| `timestamp_ms` | início | início |
| `duration_ms` | do fechar ao abrir | do início ao pico |
| `amplitude` | fração que o olho fechou | graus |
| `peak_velocity` | fração por segundo | graus por segundo |

---

# 9. `src/vision/drawing.py`

Só desenha. Nenhuma medida é feita aqui.

```python
def draw_face_points(frame, landmarks):
    height, width = frame.shape[:2]
    for point in landmarks:
        x = int(point.x * width)
        y = int(point.y * height)
        cv2.circle(frame, (x, y), 2, (0, 255, 0), -1)
```
`frame.shape[:2]` é a altura e a largura da imagem. Para cada ponto,
converte de fração para pixel e desenha um círculo verde de raio 2. O `-1`
significa preenchido.

```python
def draw_eye_points(frame, landmarks, eye):
    height, width = frame.shape[:2]
    for index in eye:
        x = int(landmarks[index].x * width)
        y = int(landmarks[index].y * height)
        cv2.circle(frame, (x, y), 4, (0, 255, 255), -1)
```
Igual, mas só para os 6 pontos de um olho, em amarelo e maiores.

---

# 10. `src/main.py`

Junta todas as peças. Não faz contas: chama as funções e guarda os
resultados.

```python
def main():
    if len(sys.argv) < 2:
        print("Uso: python src/main.py caminho/do/video.mp4")
        return
```
`sys.argv` é o que foi digitado no terminal. Se faltou o caminho do vídeo,
explica como usar e sai.

```python
    video_path = sys.argv[1]
    video = cv2.VideoCapture(video_path)
    if not video.isOpened():
        print(f"Não consegui abrir o vídeo: {video_path}")
        return
```
Abre o vídeo. O OpenCV não dá erro se o arquivo não existe, por isso a
conferência com `isOpened()`.

```python
    fps = video.get(cv2.CAP_PROP_FPS)
    wait_ms = int(1000 / fps) if fps > 0 else 33
```
Calcula a pausa entre frames para a janela tocar em velocidade parecida com
a real. Só serve para a exibição; nenhuma conta usa o FPS.

```python
    log_path = Path("logs") / (Path(video_path).stem + ".csv")
    log_path.parent.mkdir(exist_ok=True)
    log_file = open(log_path, "w", newline="")
    log = csv.writer(log_file)
    log.writerow(["frame", "timestamp_ms", ...])
```
Cria o arquivo de log com o nome do vídeo e escreve o cabeçalho. `.stem` é
o nome sem extensão; `"w"` apaga o log anterior; `newline=""` evita linhas
em branco no Windows.

```python
    face_tracker = FaceTracker()
    calibrator = Calibrator(CALIBRATION_SECONDS)
    blink_detector = None
    head_detector = None
```
Cria o rastreador e o calibrador. Os detectores começam vazios (`None`)
porque só nascem quando a calibração termina.

```python
    cv2.namedWindow("NeuroVision", cv2.WINDOW_NORMAL)
    cv2.resizeWindow("NeuroVision", 960, 540)
```
Cria a janela num tamanho que cabe na tela. Só muda a exibição.

```python
    frame_count = 0
    while True:
        ok, frame = video.read()
        if not ok:
            break
        frame_count += 1
```
O laço principal: lê um frame por volta. `ok` vira falso quando o vídeo
acaba, e o `break` sai do laço.

```python
        timestamp_ms = video.get(cv2.CAP_PROP_POS_MSEC)
        face = face_tracker.process(frame, timestamp_ms)
```
Pega o tempo real do frame e procura o rosto. Isso vem **antes** de qualquer
desenho, para o MediaPipe ver a imagem limpa.

```python
        text = f"t = {timestamp_ms / 1000:.2f} s   frame {frame_count}"
        cv2.putText(frame, text, (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 0), 2)
```
Escreve o tempo na imagem. A ordem é: imagem, texto, posição, fonte,
tamanho, cor, espessura.

```python
        if face is None:
            log.writerow([frame_count, f"{timestamp_ms:.1f}", 0, "", "", ...])
```
Sem rosto: grava a linha com as medidas **vazias**. Vazio e não zero, porque
zero pareceria um olho fechado.

```python
        else:
            height, width = frame.shape[:2]
            ear_left = eye_aspect_ratio(face.landmarks, LEFT_EYE, width, height)
            ear_right = eye_aspect_ratio(face.landmarks, RIGHT_EYE, width, height)
            blink_left = face.blendshapes["eyeBlinkLeft"]
            blink_right = face.blendshapes["eyeBlinkRight"]
            angles = head_angles(face.matrix)
            calibrating = not calibrator.done
```
Com rosto: mede a abertura dos dois olhos, lê os blendshapes (só para o
log), calcula os ângulos da cabeça e vê se ainda está calibrando.

```python
            state_left = state_right = event_name = ""
            head_speed = head_state = head_event = ""
```
Começam vazios, para a linha do CSV ter sempre o mesmo número de colunas.

```python
            if calibrating:
                calibrator.update(timestamp_ms, ear_left, ear_right, angles)
                if calibrator.done:
                    print("Calibrado. ...")
                    blink_detector = BlinkDetector(calibrator.left.open_ear,
                                                   calibrator.right.open_ear)
                    head_detector = HeadDetector(calibrator.neutral)
```
Calibrando: entrega as medidas ao calibrador. No frame em que ele termina,
cria os dois detectores com o que foi medido.

```python
            else:
                for event in head_detector.update(timestamp_ms, angles):
                    head_event = event.direction
                    print("Cabeça ...")
                head_speed = f"{max(abs(s) for s in head_detector.speeds.values()):.1f}"
                head_state = head_detector.state
```
Depois da calibração: a cabeça vem **primeiro**. `update` devolve uma lista
de eventos novos, quase sempre vazia. `head_speed` é a velocidade do ângulo
mais rápido, para o log.

```python
                blocked = head_detector.blocks_blinks(timestamp_ms)
                for event in blink_detector.update(timestamp_ms, ear_left, ear_right,
                                                   blocked=blocked):
                    event_name = event.direction
                    print("Piscada ...")
                state_left = blink_detector.left.state
                state_right = blink_detector.right.state
```
Pergunta à cabeça se as piscadas estão bloqueadas e só então atualiza o
detector de piscadas.

```python
            log.writerow([frame_count, f"{timestamp_ms:.1f}", 1, f"{ear_left:.4f}", ...])
```
Grava a linha do frame no CSV. `:.4f` significa quatro casas decimais.

```python
            draw_face_points(frame, face.landmarks)
            draw_eye_points(frame, face.landmarks, LEFT_EYE)
            draw_eye_points(frame, face.landmarks, RIGHT_EYE)
            text = f"EAR esq {ear_left:.2f} {state_left}   dir {ear_right:.2f} {state_right}"
            cv2.putText(frame, text, (10, 65), ...)
```
Desenha os pontos e a segunda linha de texto (EAR e fase de cada olho).

```python
        if blink_detector is None:
            text = f"Calibrando {calibrator.elapsed_ms / 1000:.0f}/{CALIBRATION_SECONDS} s"
        else:
            counts = blink_detector.counts
            text = f"Piscadas: esq {counts['left']}  dir {counts['right']}  ambos {counts['both']}"
        cv2.putText(frame, text, (10, 100), ...)
```
Terceira linha: "Calibrando" ou os três contadores de piscadas.

```python
        if head_detector is not None:
            counts = head_detector.counts
            text = (f"Cabeca {head_detector.state}: esq {counts['left']} ...")
            cv2.putText(frame, text, (10, 135), ...)
```
Quarta linha: a fase e os seis contadores da cabeça.

```python
        cv2.imshow("NeuroVision", frame)
        if cv2.waitKey(wait_ms) & 0xFF == ord("q"):
            break
```
Mostra a imagem. `waitKey` faz a janela atualizar, espera a pausa e devolve
a tecla apertada; se foi `q`, sai. O `& 0xFF` é um ajuste para a comparação
funcionar em qualquer sistema.

```python
    video.release()
    face_tracker.close()
    log_file.close()
    cv2.destroyAllWindows()
    print(f"Fim. ...")
```
Fecha tudo e imprime os totais. Sem o `log_file.close()` o final do CSV
pode não ser gravado.

```python
if __name__ == "__main__":
    main()
```
Faz o `main()` rodar quando o arquivo é executado direto.

## Colunas do CSV

| Coluna | Significado |
|---|---|
| `frame`, `timestamp_ms` | número e tempo do frame |
| `face_detected` | 1 se achou rosto, 0 se não |
| `ear_left`, `ear_right` | abertura de cada olho; cai quando fecha |
| `blink_left`, `blink_right` | blendshape do MediaPipe; sobe quando fecha |
| `calibrating` | 1 durante a calibração |
| `state_left`, `state_right` | fase de cada olho |
| `event` | `left`, `right` ou `both` no frame em que a piscada foi decidida |
| `yaw`, `pitch`, `roll` | ângulos da cabeça em graus, sem filtro |
| `head_speed` | velocidade do ângulo mais rápido, em °/s |
| `head_state` | fase da cabeça |
| `head_event` | direção do movimento, no frame em que foi contado |

---

# Por que foi feito assim

| Decisão | Motivo, com o que foi medido |
|---|---|
| Tempo real de cada frame, não FPS fixo | no primeiro vídeo o intervalo variou de 25 a 42 ms; assumir 33 ms erraria a velocidade em até 25% |
| EAR em 3D | mesmo tremor do 2D e menos afetado quando a cabeça gira |
| EAR e não blendshape | mexer a cabeça desloca o blendshape mais do que uma piscada |
| Limite como fração do olho aberto | o olho aberto deste usuário é 0,25; um limite fixo de 0,2 dispararia à toa |
| Percentil 90 e mediana na calibração | o percentil 90 do EAR mudou no máximo 6% mesmo com muito movimento; a pessoa não precisa ficar parada |
| Limite de fechado em 60% | piscadas descem a 20–54%; o olho que só acompanha fica em 73–82% |
| Velocidade para a cabeça | parada ≈ 1 °/s, movimentos lentos abaixo de 100 °/s, contados de 110 a 550 °/s |
| Posição de repouso da cabeça | sem ela, a volta ao centro era contada como movimento e uma ida seguida de outra se perdia |
| Bloquear piscadas com a cabeça em movimento | mexer a cabeça gerava piscadas falsas |

# O que os testes mostraram

**Primeiro vídeo** (`video teste.mp4`, 17 s): 9 piscadas dos dois olhos e
7 movimentos de cabeça (3 inclinações, 1 para baixo, 3 para cima).

**Segundo vídeo** (`video_teste2.mp4`, 41 s): 16 piscadas (9 dos dois olhos,
4 do esquerdo, 3 do direito) e 12 movimentos de cabeça.

Conferência do segundo vídeo olhando os frames um a um:

- **Cabeça**: os 12 movimentos contados existem e a direção está certa. Os
  10 movimentos rápidos descartados eram voltas ao centro. Os lentos não
  foram contados.
- **Piscadas**: 15 corretas com o olho certo, 1 discutível (3,7 s: os dois
  fecham, mas o direito fica fechado bem mais tempo), nenhuma falsa.
- **Não contadas**: um fechamento pela metade do olho esquerdo (4,8 s), dois
  fechamentos durante inclinação da cabeça (28,1 e 38,4 s, bloqueados), e
  uma piscada dentro da calibração (2,3 s).

**Limites desses testes:**

- São só dois vídeos, e o detector foi ajustado olhando para eles.
- A conferência foi por inspeção das imagens, não por anotação do usuário.
- Quatro movimentos de cabeça contados têm velocidade moderada (110 a
  135 °/s). Se eram movimentos normais, o limite de 100 °/s precisa subir.
- A 30 frames por segundo, uma piscada de 100 a 150 ms ocupa só 3 a 5
  frames. É limite da captura e deve ser citado no TCC.
- O rosto some no auge dos movimentos maiores da cabeça (17 frames no
  segundo vídeo), e a amplitude desses eventos sai subestimada.

# Pendências

- **Gravar um vídeo novo**, com os ombros inteiros aparecendo e uns 25 s
  iniciais agindo normalmente, e anotar o que foi feito, em ordem.
- **Calibração**: voltar `CALIBRATION_SECONDS` de 3 para 20.
- **Ombros**: ainda não existe.
- **Webcam ao vivo**: hoje só abre arquivo de vídeo.
- Confirmar se os quatro movimentos de velocidade moderada do segundo vídeo
  (8,5 s, 12,7 s, 36,1 s e 38,4 s) eram bruscos ou normais.
