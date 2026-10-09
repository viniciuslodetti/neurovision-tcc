# NeuroVision — o código explicado

Documento único, atualizado a cada mudança no código.

## Onde estamos

| Etapa | Situação |
|---|---|
| Abrir vídeo, timestamp real, log em CSV | pronto |
| Pontos do rosto (MediaPipe) | pronto |
| Medir a abertura de cada olho (EAR) | pronto |
| Calibração (olho aberto e variação natural) | pronto |
| Contar piscadas (máquina de estados) | pronto, falta validar com vídeo anotado |
| Movimentos bruscos da cabeça | pronto, falta validar (giro para os lados nunca foi testado) |
| Bloqueio de piscada durante movimento da cabeça | pronto |
| Ombros | próximo |

## Pendências para a próxima sessão

- Gravar um vídeo novo: 25 s agindo normalmente, depois piscadas (normais e
  de cada olho), movimentos de cabeça lentos e normais, giros rápidos para a
  esquerda e a direita, e os bruscos. Anotar quantos de cada. Enquadrar mais
  de longe, com os ombros aparecendo.
- Confirmar se foram 7 movimentos de cabeça no vídeo de teste.
- Voltar `CALIBRATION_SECONDS` para 20 quando houver o vídeo novo.
- Depois: ombros.

## Como rodar

```
.venv\Scripts\python.exe src\main.py "videos\video teste.mp4"
```

Tecla `q` encerra. O log sai em `logs\<nome do vídeo>.csv`. As linhas
`WARNING: Logging before InitGoogle()` no terminal são mensagens internas do
MediaPipe, não são erro.

## Mapa dos arquivos

| Arquivo | Papel |
|---|---|
| `src/main.py` | orquestra: lê o vídeo e chama os outros. Não faz contas |
| `src/config.py` | valores ajustáveis do projeto |
| `src/events.py` | formato comum de um evento detectado |
| `src/filters.py` | filtro One Euro, que tira o tremor dos ângulos |
| `src/detectors/head_detector.py` | ângulos da cabeça e contagem dos movimentos bruscos |
| `src/vision/face_tracker.py` | única parte que fala com o MediaPipe |
| `src/vision/drawing.py` | desenha na imagem. Não mede nada |
| `src/detectors/blink_detector.py` | calcula a abertura do olho (EAR) e conta as piscadas |
| `src/calibration/calibrator.py` | aprende os valores normais do usuário |

## O que acontece a cada frame

```
lê o frame e o timestamp
        │
FaceTracker procura o rosto ── não achou ─► grava linha vazia no CSV
        │ achou
calcula EAR esquerdo e direito, lê os blendshapes
calcula os ângulos da cabeça (yaw, pitch, roll)
        │
calibrando? ── sim ─► entrega os EAR ao Calibrator
        │ não            (ao terminar, cria os dois detectores)
HeadDetector recebe os ângulos e devolve os movimentos bruscos
BlinkDetector recebe os EAR (bloqueado se a cabeça está em movimento)
        │
grava a linha no CSV
desenha pontos e textos, mostra a janela
```

---

## `src/main.py`

**Abertura do vídeo**

```python
video = cv2.VideoCapture(video_path)
if not video.isOpened(): ...
```

O `VideoCapture` não dá erro se o arquivo não existir, só fica "fechado". Por
isso o `isOpened()` é obrigatório. A mesma classe abre a webcam trocando o
caminho por `0`.

**FPS só para exibição**

```python
fps = video.get(cv2.CAP_PROP_FPS)
wait_ms = int(1000 / fps) if fps > 0 else 33
```

`wait_ms` é a pausa entre frames para a janela tocar em velocidade parecida
com a real. Nenhum cálculo usa o FPS (ver "Por que timestamp real").

**Log**

```python
log_path = Path("logs") / (Path(video_path).stem + ".csv")
log_file = open(log_path, "w", newline="")
log = csv.writer(log_file)
```

`.stem` é o nome do vídeo sem extensão. `"w"` apaga o log anterior a cada
execução. `newline=""` evita linhas em branco no Windows.

| Coluna | Significado |
|---|---|
| `frame`, `timestamp_ms` | número e tempo do frame |
| `face_detected` | 1 se achou rosto, 0 se não |
| `ear_left`, `ear_right` | abertura de cada olho; **cai** quando fecha |
| `blink_left`, `blink_right` | blendshape do MediaPipe; **sobe** quando fecha |
| `calibrating` | 1 enquanto a calibração não terminou |
| `state_left`, `state_right` | estado de cada olho (ABERTO, FECHANDO, FECHADO, ABRINDO) |
| `event` | `left`, `right` ou `both` no frame em que a piscada foi decidida |
| `yaw`, `pitch`, `roll` | ângulos da cabeça em graus, sem filtro |
| `head_speed` | velocidade do eixo mais rápido, em graus por segundo |
| `head_state` | estado da cabeça (NEUTRO, INICIADO, RETORNO) |
| `head_event` | direção do movimento brusco, no frame em que foi contado |

Os eventos aparecem no frame da **decisão**, um pouco depois do movimento. O
momento real do início está no próprio evento (`timestamp_ms`) e é o que sai
no terminal.

**Objetos criados uma vez, fora do laço**

```python
face_tracker = FaceTracker()
calibrator = Calibrator(CALIBRATION_SECONDS)
blink_detector = None
head_detector = None
```

Carregar o modelo é lento, então é feito uma vez só. Os detectores começam
como `None` porque só são criados depois da calibração: o de piscadas precisa
dos valores do usuário, e nada é contado enquanto se calibra.

**O laço**

```python
ok, frame = video.read()
if not ok: break
timestamp_ms = video.get(cv2.CAP_PROP_POS_MSEC)
face = face_tracker.process(frame, timestamp_ms)
```

- `frame` é uma matriz `(1080, 1920, 3)` em **BGR** (azul, verde, vermelho).
- `timestamp_ms` é o tempo real do frame dentro do vídeo.
- `process` vem **antes** de qualquer desenho: os desenhos alteram os pixels
  e atrapalhariam o MediaPipe.
- `face` é um objeto `Face` ou `None` (sem rosto).

**Sem rosto**

```python
if face is None:
    log.writerow([frame_count, f"{timestamp_ms:.1f}", 0, "", "", "", "", ...])
```

As medidas ficam **vazias**, não zero. Zero é um EAR possível (olho fechado) e
faria o frame parecer uma piscada.

**Com rosto**

```python
height, width = frame.shape[:2]
ear_left = eye_aspect_ratio(face.landmarks, LEFT_EYE, width, height)
ear_right = eye_aspect_ratio(face.landmarks, RIGHT_EYE, width, height)
blink_left = face.blendshapes["eyeBlinkLeft"]
```

`frame.shape[:2]` devolve altura e largura, nessa ordem. O `main.py` só chama
as funções e guarda os resultados.

**Calibração ou detecção**

```python
angles = head_angles(face.matrix)
calibrating = not calibrator.done
if calibrating:
    calibrator.update(timestamp_ms, ear_left, ear_right)
    if calibrator.done:
        blink_detector = BlinkDetector(calibrator.left.open_ear,
                                       calibrator.right.open_ear)
        head_detector = HeadDetector()
else:
    for event in head_detector.update(timestamp_ms, angles):
        print("Cabeça ...")
    for event in blink_detector.update(timestamp_ms, ear_left, ear_right,
                                       blocked=head_detector.moving):
        print("Piscada ...")
```

Cada frame com rosto vai para o calibrador, enquanto ele não terminou, ou
para os detectores, depois.

- No frame em que a calibração termina, os dois detectores são criados.
- **A cabeça é processada primeiro**, porque o resultado dela
  (`head_detector.moving`) decide se as piscadas ficam bloqueadas no frame.
- Cada `update(...)` devolve uma **lista** de eventos novos. Na maioria dos
  frames ela vem vazia e o `for` não roda.
- As variáveis de estado e evento começam como texto vazio, para a linha do
  CSV ter sempre o mesmo número de colunas.

**Desenho e janela**

```python
draw_face_points(frame, face.landmarks)
draw_eye_points(frame, face.landmarks, LEFT_EYE)
cv2.putText(frame, text, (10, 65), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 255), 2)
cv2.imshow("NeuroVision", frame)
if cv2.waitKey(wait_ms) & 0xFF == ord("q"): break
```

- `putText(imagem, texto, posição, fonte, escala, cor BGR, espessura)`.
- Quatro linhas de texto: tempo (verde), EAR e estado de cada olho (amarelo),
  "Calibrando 2/3 s" ou os contadores de piscadas (laranja), e o estado e os
  seis contadores da cabeça (azul). Os contadores vêm do `counts` de cada
  detector.
- `waitKey` faz a janela atualizar, espera `wait_ms` e devolve a tecla.
  O `& 0xFF` garante a comparação com `q` em qualquer sistema.

**Encerramento**

```python
video.release(); face_tracker.close(); log_file.close(); cv2.destroyAllWindows()
```

Sem o `log_file.close()` o final do CSV pode não ser gravado. No fim o
programa imprime os três contadores, ou avisa se o vídeo acabou antes da
calibração.

---

## `src/config.py`

Um lugar só para os valores que podem ser ajustados.

```python
CALIBRATION_SECONDS = 3
BLINK_START_RATIO = 0.70
BLINK_CLOSED_RATIO = 0.60
BLINK_MIN_SPEED = 2.0
BLINK_PAIR_WINDOW_MS = 100
HEAD_FILTER_MIN_CUTOFF = 1.0
HEAD_FILTER_BETA = 0.05
HEAD_SPEED_START = 100
HEAD_SPEED_END = 30
HEAD_MIN_AMPLITUDE = 8
HEAD_RETURN_FRACTION = 0.3
HEAD_RETURN_TIMEOUT_MS = 1000
```

| Valor | Significado |
|---|---|
| `HEAD_FILTER_*` | ajuste do filtro One Euro dos ângulos |
| `HEAD_SPEED_START` | acima de 100 °/s o movimento é candidato a brusco |
| `HEAD_SPEED_END` | abaixo de 30 °/s o movimento terminou |
| `HEAD_MIN_AMPLITUDE` | precisa ter deslocado pelo menos 8° para contar |
| `HEAD_RETURN_FRACTION` | a cabeça precisa voltar até sobrar 30% do deslocamento antes de aceitar outro movimento |
| `HEAD_RETURN_TIMEOUT_MS` | se não voltar em 1 s, aceita outro movimento mesmo assim |
| `CALIBRATION_SECONDS` | duração da calibração. **Está em 3 temporariamente**, por causa do vídeo de teste de 17 s. O valor real é 20 |
| `BLINK_START_RATIO` | abaixo de 70% do olho aberto, o olho começou a fechar |
| `BLINK_CLOSED_RATIO` | abaixo de 60%, está fechado |
| `BLINK_MIN_SPEED` | velocidade mínima de fechamento para contar. 2,0 = fecharia o olho inteiro em meio segundo |
| `BLINK_PAIR_WINDOW_MS` | quanto esperar pelo outro olho antes de decidir que só um piscou |

Os três limites de piscada são **frações do olho aberto do próprio usuário**,
não valores fixos de EAR. Foram escolhidos olhando o vídeo de teste (ver a
seção do detector).

---

## `src/events.py`

```python
@dataclass
class Event:
    kind: str             # "blink" ou "head"
    direction: str
    timestamp_ms: float   # início do movimento
    duration_ms: float
    amplitude: float
    peak_velocity: float
```

O formato que **todo detector** devolve. Com isso, o que vier depois
(contadores, banco de dados, relatórios) trata todos os eventos do mesmo
jeito.

| | Piscada | Cabeça |
|---|---|---|
| `direction` | `left`, `right`, `both` | `left`, `right`, `up`, `down`, `tilt_left`, `tilt_right` |
| `duration_ms` | do fechar ao abrir | do início ao pico |
| `amplitude` | fração que o olho fechou (0 a 1) | graus |
| `peak_velocity` | fração por segundo | graus por segundo |

Como amplitude e velocidade ficam guardadas em cada evento, depois dá para
separar os movimentos por intensidade nos relatórios, sem mudar o detector.

---

## `src/filters.py`

**O problema:** os ângulos da cabeça tremem um pouco de um frame para o outro,
mesmo com a cabeça parada. Como velocidade é a diferença entre frames, esse
tremor vira velocidade falsa.

**A solução:** o filtro One Euro (Casiez, Roussel e Vogel, 2012). Ele mistura
o valor novo com o anterior:

```python
filtered = a * value + (1 - a) * self.last_value
```

`a` vai de 0 a 1. Perto de 0, o valor novo pesa pouco (suaviza muito). Perto
de 1, pesa muito (quase não suaviza). A ideia do One Euro é **mudar `a`
conforme a velocidade**:

```python
cutoff = self.min_cutoff + self.beta * abs(speed)
a = smoothing_factor(dt, cutoff)
```

- Sinal parado: `cutoff` baixo → suaviza muito → tira o tremor.
- Sinal rápido: `cutoff` alto → suaviza pouco → não atrasa o movimento.

Um filtro comum teria que escolher entre tirar o tremor e não atrasar. Este
faz os dois. `smoothing_factor` usa o `dt` real entre os frames, então
funciona com intervalos irregulares.

Medido no vídeo de teste, com a cabeça parada: o tremor da velocidade caiu
mais ou menos pela metade (por exemplo, de 1,1 para 0,5 °/s no giro), e os
picos dos movimentos rápidos foram preservados (437 °/s filtrado contra
423 °/s bruto na inclinação).

---

## `src/detectors/head_detector.py`

### Os três ângulos

| Ângulo | Movimento | Positivo | Negativo |
|---|---|---|---|
| `yaw` | virar o rosto para os lados ("não") | esquerda do usuário | direita |
| `pitch` | levantar ou abaixar o rosto ("sim") | para cima | para baixo |
| `roll` | inclinar a cabeça para o ombro | ombro direito | ombro esquerdo |

```python
def head_angles(matrix):
    yaw = math.degrees(math.atan2(-matrix[2][0], math.hypot(matrix[2][1], matrix[2][2])))
    pitch = -math.degrees(math.atan2(matrix[2][1], matrix[2][2]))
    roll = math.degrees(math.atan2(matrix[1][0], matrix[0][0]))
```

O MediaPipe devolve uma matriz 4×4 que descreve como a cabeça está girada e
onde ela está. A parte 3×3 é a rotação, e essas são as fórmulas padrão para
separar uma rotação em três ângulos. `math.degrees` converte para graus. O
sinal do `pitch` é trocado para que "para cima" seja positivo.

Usar a matriz pronta do MediaPipe dispensou o `solvePnP`, que era a
alternativa mais trabalhosa prevista no projeto.

**Conferido com imagens do vídeo:** pitch (para baixo e para trás) e roll (os
dois lados). **Não conferido:** o sinal do yaw, porque o vídeo de teste não
tem nenhum giro para os lados. Foi deduzido pela geometria.

### Como separar movimento leve de brusco

Pela **velocidade angular**, em graus por segundo. Medido no vídeo de teste:

| Situação | Velocidade |
|---|---|
| Cabeça parada (tremor da medição) | cerca de 1 °/s, raramente acima de 11 °/s |
| Movimentos bruscos feitos no vídeo | 150 a 500 °/s |

A regra tem duas partes:

1. **A velocidade dispara**: passar de 100 °/s abre um candidato.
2. **A amplitude confirma**: o deslocamento precisa chegar a 8°. Um
   movimento rápido mas minúsculo é descartado.

Não existe "se o ângulo passar de X, conta". Virar a cabeça devagar para
olhar para o lado muda muito o ângulo, mas nunca atinge a velocidade, e por
isso não é contado.

### A máquina de estados (`HeadDetector`)

```
NEUTRO ──velocidade ≥ 100──► INICIADO ──velocidade < 30──► amplitude ≥ 8°?
   ▲                                                          │        │
   │                                                         sim      não
   │                                                          ▼        │
   └──── voltou e parou, ou passou 1 s ◄──── RETORNO (conta 1)         │
   ▲                                                                   │
   └───────────────────────────────────────────────────────────────────┘
```

**Filtrar, depois derivar**

```python
self.angles = {axis: self.filters[axis].update(timestamp_ms / 1000, raw_angles[axis]) ...}
dt = (timestamp_ms - self.last_ms) / 1000
self.speeds = {axis: (self.angles[axis] - previous[axis]) / dt ...}
```

Cada ângulo tem o seu filtro. A velocidade é calculada **depois** do filtro,
com o tempo real entre os frames. Na ordem inversa, o tremor entraria na
velocidade.

**NEUTRO → INICIADO**

```python
axis = max(self.speeds, key=lambda a: abs(self.speeds[a]))
if abs(self.speeds[axis]) >= HEAD_SPEED_START:
    self.state = STARTED
    self.axis = axis
    self.sign = 1 if self.speeds[axis] > 0 else -1
    self.start_angle = previous[axis]
```

- Olha o eixo **mais rápido**. Um movimento real mexe um pouco nos três
  ângulos ao mesmo tempo; escolhendo o dominante, ele vira um evento só.
- `sign` guarda o sentido. É o **primeiro pico** que define a direção.
- `start_angle` é o ângulo de onde o movimento partiu. A amplitude é medida
  a partir dele, e não de uma posição "neutra" fixa. Por isso não é preciso
  saber qual é a posição de repouso do usuário.

**INICIADO → pico**

```python
speed = self.speeds[self.axis] * self.sign
self.excursion = max(self.excursion, (self.angles[self.axis] - self.start_angle) * self.sign)
if speed < HEAD_SPEED_END:
    if self.excursion >= HEAD_MIN_AMPLITUDE:
        events.append(self._emit(timestamp_ms))
        self.state = RETURNING
    else:
        self.state = NEUTRAL
```

- Multiplicar por `sign` deixa velocidade e deslocamento positivos enquanto
  o movimento continua no mesmo sentido.
- `excursion` guarda o maior deslocamento atingido.
- Quando a velocidade cai abaixo de 30 °/s (parou ou inverteu), o movimento
  chegou ao pico. Se deslocou o bastante, **conta na hora**, sem esperar a
  cabeça voltar.
- **Histerese:** entra com 100, sai com 30. Com um limite só, uma velocidade
  oscilando perto dele abriria e fecharia o movimento várias vezes.

**RETORNO → NEUTRO**

```python
returned = remaining <= self.excursion * HEAD_RETURN_FRACTION
stopped = abs(self.speeds[self.axis]) < HEAD_SPEED_END
timed_out = timestamp_ms - self.peak_ms >= HEAD_RETURN_TIMEOUT_MS
if (returned and stopped) or timed_out:
    self.state = NEUTRAL
```

Depois de jogar a cabeça para um lado, ela volta, e essa volta também é
rápida. Sem este estado, a volta seria contada como um segundo movimento na
direção oposta. Enquanto está em RETORNO, nada é contado. Sai quando a cabeça
já voltou a maior parte do caminho e parou, ou depois de 1 s (a pessoa pode
ter ficado na posição nova).

### Bloqueio das piscadas

```python
@property
def moving(self):
    if self.state == STARTED:
        return self.excursion >= HEAD_MIN_AMPLITUDE
    return self.state == RETURNING
```

Verdadeiro durante um movimento brusco **já confirmado pela amplitude**. O
`main.py` passa esse valor ao detector de piscadas:

```python
if blocked:
    self.left.state = OPEN
    self.right.state = OPEN
    self.pending.clear()
    return []
```

Mexer a cabeça altera o EAR sem o olho ter fechado. Enquanto o movimento
dura, nenhuma piscada é contada e o que estava em andamento é descartado.

Só bloqueia depois de confirmada a amplitude porque, no vídeo de teste, duas
piscadas fortes (10,9 e 11,4 s) mexeram o pitch em cerca de 7° a 110 °/s. Se
qualquer candidato bloqueasse, essas duas piscadas reais seriam perdidas.

### Resultado no vídeo de teste

| Início | Direção | Amplitude | Pico |
|---|---|---|---|
| 3,81 s | inclinação à esquerda | 30° | 152 °/s |
| 4,77 s | inclinação à direita | 47° | 437 °/s |
| 5,58 s | inclinação à esquerda | 48° | 375 °/s |
| 6,71 s | para baixo | 34° | 329 °/s |
| 7,48 s | para cima (para trás) | 34° | 505 °/s |
| 8,45 s | para cima | 19° | 340 °/s |
| 9,15 s | para cima | 16° | 290 °/s |

Um candidato foi descartado: 10,88 s, pitch, 7° a 111 °/s (junto de uma
piscada forte).

**Efeito nas piscadas:** os dois eventos falsos de antes (4,97 s e 7,81 s)
deixaram de ser contados, e as 9 piscadas da sequência continuam.

**Sensibilidade aos limites:** variando o limite de início de 60 a 100 °/s o
resultado é o mesmo (7 eventos). Com 150 °/s perde-se um. Com amplitude
mínima de 5° entra o candidato de 10,88 s.

**O que ainda falta:**

- O vídeo de teste **não tem movimentos leves e naturais** (olhar para o
  lado, ajeitar a postura). A separação foi medida entre "parado" e "brusco".
  Falta gravar movimentos normais para confirmar que não são contados.
- Giro para os lados (yaw) nunca foi testado.
- Os limites são fixos, em graus por segundo. Ainda não se adaptam ao
  usuário pela calibração.
- Uma ida e volta sem pausa (direita e logo esquerda, sem parar no meio)
  conta como um movimento só.
- A amplitude do movimento de 7,48 s está subestimada: o rosto sumiu no
  auge do movimento.

---

## `src/vision/face_tracker.py`

O MediaPipe Face Landmarker é uma rede neural já treinada pelo Google. Recebe
uma imagem e devolve **478 pontos** do rosto. Nós não treinamos nada.

**Caminho do modelo**

```python
MODEL_PATH = Path(__file__).resolve().parents[2] / "models" / "face_landmarker.task"
```

Parte do próprio arquivo e sobe três pastas até a raiz do projeto. Assim
funciona de qualquer pasta em que o terminal esteja.

**A classe `Face`**

```python
@dataclass
class Face:
    landmarks: list
    blendshapes: dict
    matrix: object
```

Uma caixinha com o resultado de um frame.

- `matrix`: matriz 4×4 que diz como a cabeça está girada e onde está. Vem
  da opção `output_facial_transformation_matrixes=True` e é usada pelo
  detector de cabeça.

- `landmarks`: 478 pontos com `.x`, `.y`, `.z` **normalizados**: `x` de 0 a 1
  na largura, `y` de 0 a 1 na altura, `z` (profundidade estimada) na escala
  de `x`.
- `blendshapes`: 52 valores de expressão de 0 a 1, consultados pelo nome.

**Opções do modelo**

```python
options = vision.FaceLandmarkerOptions(
    base_options=BaseOptions(model_asset_path=str(MODEL_PATH)),
    running_mode=vision.RunningMode.VIDEO,
    num_faces=1,
    output_face_blendshapes=True,
)
```

- `VIDEO`: os frames chegam em ordem e o MediaPipe usa o frame anterior para
  rastrear o rosto. Mais estável que tratar cada frame como foto.
- `num_faces=1`: uso pessoal, um rosto só.

**Processar**

```python
frame_rgb = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2RGB)
image = mp.Image(image_format=mp.ImageFormat.SRGB, data=frame_rgb)
result = self.landmarker.detect_for_video(image, int(timestamp_ms))
if not result.face_landmarks:
    return None
blendshapes = {b.category_name: b.score for b in result.face_blendshapes[0]}
return Face(landmarks=result.face_landmarks[0], blendshapes=blendshapes)
```

- O OpenCV entrega BGR e o MediaPipe espera RGB, daí a conversão.
- O timestamp precisa ser **inteiro** e **sempre crescente**.
- Lista vazia = nenhum rosto = `None`.
- `[0]` é o primeiro rosto. Os blendshapes viram dicionário `{nome: valor}`.

---

## `src/vision/drawing.py`

```python
x = int(point.x * width)
y = int(point.y * height)
cv2.circle(frame, (x, y), 2, (0, 255, 0), -1)
```

Converte o ponto normalizado em posição de pixel e desenha um círculo
preenchido (`-1`). `draw_face_points` desenha os 478 em verde;
`draw_eye_points` desenha em amarelo só os 6 pontos de um olho.

---

## `src/detectors/blink_detector.py`

**O que é o EAR** (*Eye Aspect Ratio*, Soukupová e Čech, 2016):

```
              P2        P3
               •        •                     dist(P2,P6) + dist(P3,P5)
     P1 •                      • P4    EAR = ───────────────────────────
               •        •                         2 × dist(P1,P4)
              P6        P5
```

Altura do olho dividida pela largura. Olho aberto: perto de 0,25 neste
usuário. Olho fechado: 0,10 ou menos.

- **Dividir pela largura** faz a medida não depender da distância até a câmera.
- **Duas alturas** em vez de uma: a média treme menos.

**Os pontos**

```python
LEFT_EYE = (362, 385, 387, 263, 373, 380)
RIGHT_EYE = (33, 160, 158, 133, 153, 144)
```

Índices na lista de 478 landmarks, na ordem P1 a P6. "Esquerdo" e "direito"
são os olhos da própria pessoa. **Conferido** no vídeo de teste: o usuário
fechou primeiro o direito e depois o esquerdo, e foi o que o programa mediu.

**A função**

```python
points.append((point.x * width, point.y * height, point.z * width))
...
eye_height = (math.dist(p2, p6) + math.dist(p3, p5)) / 2
eye_width = math.dist(p1, p4)
return eye_height / eye_width
```

- **Converter para pixels é obrigatório**: `x` é fração da largura e `y` da
  altura. Em 1920×1080, 0,01 em x são 19 px e 0,01 em y são 11 px. Sem
  converter, as distâncias sairiam distorcidas.
- **Distância em 3D** (com `z`): quando a cabeça gira, as distâncias na imagem
  encolhem sem o olho ter mexido. Com a profundidade, mede-se a distância
  real entre os pontos.

**Por que EAR em 3D** (medido no vídeo de teste):

| Medida | Ruído parado | Piscada ÷ ruído | Efeito da cabeça ÷ piscada |
|---|---|---|---|
| EAR 2D | 0,004 | ~30 | ~1,0 |
| EAR 3D | 0,004 | ~30 | 0,65 a 0,88 |
| Blendshape | 0,010 | ~36 | ~1,6 |

O EAR 3D foi o menos afetado pelo movimento da cabeça. No blendshape, mexer a
cabeça desloca a medida mais do que piscar. É um vídeo só de 17 s e a vantagem
do 3D foi pequena; a confirmação virá com vídeos anotados.

### A máquina de estados de um olho (`EyeStateMachine`)

Cada olho tem a sua, independente da outra. Uma piscada é a volta completa:

```
ABERTO ──abaixo de 70%──► FECHANDO ──abaixo de 60%──► FECHADO
   ▲                         │                           │
   │                  voltou a 70%                  subiu a 60%
   │                  sem fechar:                        ▼
   │                  não conta                       ABRINDO
   └────────────── subiu a 70%: 1 piscada ◄──────────────┘
```

**A medida usada**

```python
ratio = ear / self.open_ear
```

Abertura relativa ao olho aberto **deste usuário**, vinda da calibração:
1,0 = aberto, 0,5 = metade. É isso que torna o limite individual.

**Velocidade**

```python
speed = (self.ratio - ratio) / ((timestamp_ms - self.last_ms) / 1000)
```

O quanto a abertura caiu desde o frame anterior, dividido pelo tempo real
entre os dois frames (em segundos). Positiva quando o olho está fechando.

**As transições**

```python
if self.state == OPEN and ratio < BLINK_START_RATIO:
    self.state = CLOSING
    ...
if self.state == CLOSING:
    if ratio < BLINK_CLOSED_RATIO:
        self.state = CLOSED
    elif ratio >= BLINK_START_RATIO:
        self.state = OPEN
if self.state == CLOSED and ratio >= BLINK_CLOSED_RATIO:
    self.state = OPENING
if self.state == OPENING:
    if ratio >= BLINK_START_RATIO:
        self.state = OPEN
        if self.peak_speed >= BLINK_MIN_SPEED:
            return Blink(...)
        return None
    if ratio < BLINK_CLOSED_RATIO:
        self.state = CLOSED
```

- **Dois limites (histerese).** Com um limite só, um valor oscilando perto
  dele faria o estado trocar várias vezes e contar piscadas falsas. Com dois,
  é preciso descer até 60% **e** voltar até 70%.
- **FECHANDO que volta sem fechar não conta.** É o que acontece com o olho
  que "acompanha" quando só o outro fecha: ele cai para 73% a 82% e nunca
  chega a 60%. Por isso a piscada de um olho só é classificada certo.
- **Os `if` são em sequência, não `elif`.** A 30 FPS o olho pode ir de aberto
  a fechado em um único frame. Em sequência, a máquina consegue passar por
  dois estados na mesma chamada e não perde a piscada.
- **Velocidade mínima.** Enquanto não está ABERTO, a máquina guarda a menor
  abertura (`min_ratio`) e a maior velocidade (`peak_speed`). Se a maior
  velocidade ficou abaixo de 2,0, foi um fechamento lento (apertar os olhos,
  olhar para baixo): a volta se completa, mas não conta.
- O resultado é um `Blink`: início, fim, menor abertura e velocidade de pico
  de **um** olho.

### Esquerda, direita ou os dois (`BlinkDetector`)

Tem uma máquina para cada olho e decide o tipo do evento.

```python
blink = self.left.update(timestamp_ms, ear_left)
if blink:
    self.pending["left"] = blink
```

Uma piscada terminada **não vira evento na hora**. Fica em `pending`,
aguardando para ver o que o outro olho fez.

```python
if len(self.pending) == 2:
    if left.start_ms <= right.end_ms and right.start_ms <= left.end_ms:
        events.append(self._emit("both", [left, right]))
```

Os dois olhos têm piscada pendente. Se os períodos se sobrepõem no tempo, foi
**uma** piscada dos dois olhos: um evento `both`, e não +1 esquerda, +1
direita. Se não se sobrepõem, sai a mais antiga sozinha.

```python
elif len(self.pending) == 1:
    other_busy = other.state in (CLOSED, OPENING)
    if not other_busy and timestamp_ms - blink.end_ms >= BLINK_PAIR_WINDOW_MS:
        events.append(self._emit(side, [blink]))
```

Só um olho tem piscada pendente. Vira evento de um olho só quando o outro
**não** está no meio de uma piscada e já passaram 100 ms. Os dois olhos nunca
abrem exatamente no mesmo frame, e essa espera evita contar errado.

`_emit` soma 1 no contador certo (`counts`) e monta o `Event`.

### Como os limites foram escolhidos

Medindo no vídeo de teste até onde a abertura desce em cada situação:

| Situação | Abertura mínima |
|---|---|
| Piscada dos dois olhos | 20% a 54% |
| Olho que fecha sozinho | 37% a 40% |
| O outro olho, que só acompanha | 73% a 82% |
| Variação normal com o olho aberto | 84% a 108% |

O limite de fechado em **60%** fica entre as piscadas (até 54%) e o olho que
só acompanha (a partir de 73%). O de início em **70%** fica abaixo da
variação normal. Com 75% no lugar de 70%, duas piscadas coladas (13,0 e
13,3 s) foram contadas como uma, porque o olho só reabriu até 74%.

### Resultado no vídeo de teste

Simulando o vídeo inteiro com o olho aberto medido no próprio vídeo:

| Trecho | O que o usuário fez | O que foi contado |
|---|---|---|
| 1,0 e 1,5 s | 2 piscadas | 2 `both` |
| 2,1 s | fechou o olho direito | 1 `right` |
| 2,8 s | fechou o olho esquerdo | 1 `left` |
| 10,4 a 14,8 s | sequência de piscadas | 9 `both` |
| 15,3 s | fechamento lento do olho esquerdo | nada (barrado pela velocidade) |
| 4,97 s | cabeça em movimento | 1 `left` de 67 ms, **provável falso** |
| 7,81 s | cabeça voltando de trás | 1 `right` de 67 ms, **provável falso** |

Rodando o programa de verdade, os 3 primeiros segundos são gastos na
calibração curta, então a contagem começa depois: 9 `both`, 1 `left`,
1 `right`.

**O que ainda falta:**

- Os dois eventos duvidosos aconteciam com a cabeça em movimento. **Foram
  resolvidos** pelo bloqueio de piscadas durante movimento brusco (ver a
  seção do detector de cabeça).
- A coluna "o que o usuário fez" foi deduzida do gráfico, não de anotação.
  Para medir precisão e recall é preciso um vídeo com as contagens anotadas.
- Não há duração máxima: fechar os olhos por vários segundos conta como uma
  piscada longa.

---

## `src/calibration/calibrator.py`

**Para que serve:** descobrir os valores normais **deste usuário**. Um limite
fixo como "EAR < 0,2 = fechado" não serve: o olho aberto deste usuário fica
perto de 0,25, e em outra pessoa pode ser 0,35.

**O resultado**

```python
@dataclass
class EyeBaseline:
    open_ear: float  # EAR típico do olho aberto
    noise: float     # variação natural do EAR
```

Um para cada olho.

**A estatística**

```python
open_ear = np.percentile(values, 90)
noise = np.median(np.abs(values - np.median(values)))
```

- **`open_ear` = percentil 90**: o valor abaixo do qual estão 90% das
  amostras. A pessoa pisca durante a calibração, e as piscadas puxariam a
  média para baixo. O P90 olha para a parte alta, onde o olho está aberto.
- **`noise` = MAD** (desvio absoluto mediano): calcula a mediana, mede a
  distância de cada amostra até ela, e tira a mediana dessas distâncias. Faz
  o papel do desvio padrão, mas quase não é afetado pelas piscadas.

**Coleta**

```python
def update(self, timestamp_ms, ear_left, ear_right):
    if self.start_ms is None:
        self.start_ms = timestamp_ms
    self.elapsed_ms = timestamp_ms - self.start_ms
    self.left_samples.append(ear_left)
    self.right_samples.append(ear_right)
    if self.elapsed_ms >= self.duration_ms and len(self.left_samples) >= MIN_SAMPLES:
        self.left = summarize(self.left_samples)
        self.right = summarize(self.right_samples)
        self.done = True
```

- O relógio começa no **primeiro frame com rosto** e usa o timestamp real.
- Cada chamada guarda uma amostra de cada olho.
- Termina quando passou o tempo **e** há pelo menos 30 amostras
  (`MIN_SAMPLES`), para não calcular estatística com quase nada.
- Depois de `done = True` o `main.py` para de chamar `update`.

**Situação atual:** o vídeo de teste tem 17 s, menos que os 20 s de uma
calibração real. Por isso `CALIBRATION_SECONDS` está em 3 por enquanto.
Resultado da calibração com várias durações sobre os dados do vídeo:

| Duração | Aberto esq | Aberto dir | Variação esq | Variação dir |
|---|---|---|---|---|
| 3 s | 0,235 | 0,251 | 0,020 | 0,037 |
| 10 s | 0,254 | 0,259 | 0,025 | 0,020 |
| 17 s | 0,249 | 0,253 | 0,022 | 0,022 |

**A calibração não pode exigir que a pessoa fique parada.** Quem usa o
sistema tem movimentos involuntários e não consegue segurá-los por 20 s. Por
isso foi medido o que acontece com cada número quando há movimento:

| Trecho do vídeo de teste | Olho aberto (P90) | Variação (MAD) |
|---|---|---|
| Parado (16,3 a 17,2 s) | 0,24 a 0,25 | 0,0025 |
| Piscadas seguidas (10 a 15,5 s) | 0,23 | 0,017 a 0,021 |
| Cabeça mexendo (4 a 9 s) | 0,26 | 0,014 a 0,015 |
| Vídeo inteiro | 0,25 | 0,023 |

- **Olho aberto (P90) aguenta movimento**: variou no máximo uns 6% entre o
  trecho parado e os trechos agitados.
- **Variação (MAD) não aguenta**: fica de 6 a 9 vezes maior quando há muito
  movimento. Um limite baseado só nela ficaria frouxo justamente para quem
  mais se mexe, e o sistema perderia eventos.

Consequência para a próxima etapa: o limite de piscada vai se apoiar no valor
de **olho aberto**, que é confiável, e não só na variação.

---

## Decisões e observações

**Por que timestamp real.** O arquivo declara 29,95 FPS (33,4 ms por frame),
mas o intervalo medido varia de 25,1 a 41,6 ms. Assumir FPS fixo erraria a
velocidade em até 25%.

**Limitação dos 30 FPS.** Uma piscada de 100 a 150 ms ocupa só 3 a 5 frames.
É limite da captura e deve ser declarado no TCC.

**Frames sem rosto.** 6 de 519 no vídeo de teste: um por borrão de movimento
(6,8 s) e cinco com a cabeça toda para trás (7,6 a 7,7 s). O rosto some
justamente nos movimentos rápidos, então os detectores precisam tolerar
frames sem dado.

**Um olho influencia o outro.** Ao fechar só um olho, o EAR do outro também
cai (29% a 47% do tanto). Para decidir entre esquerdo, direito ou os dois, é
preciso comparar o quanto cada um caiu.

**Desempenho.** O MediaPipe leva cerca de 12 ms por frame; a 30 FPS há 33 ms.
