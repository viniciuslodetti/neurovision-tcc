# NeuroVision

TCC de Ciência da Computação. Sistema de monitoramento pessoal que usa visão
computacional para identificar e contar movimentos repetitivos do próprio
usuário pela webcam.

O sistema **não tem finalidade médica** e não realiza diagnóstico. Ele apenas
registra e conta movimentos observáveis, para o usuário comparar as próprias
sessões ao longo do tempo.

## O que o código faz

O programa abre um vídeo, acha o rosto em cada frame com o MediaPipe Face
Landmarker, mede os olhos e a cabeça, e conta piscadas e movimentos rápidos
da cabeça.

```
vídeo ─► frame + tempo ─► FaceTracker ─► 478 pontos + matriz da cabeça
                                              │
                    ┌─────────────────────────┴───────────────────────┐
                    ▼                                                 ▼
          abertura de cada olho (EAR)                  ângulos da cabeça (yaw, pitch, roll)
                    │                                                 │
       nos primeiros segundos: Calibrator mede o comportamento normal do usuário
                    │                                                 │
                    ▼                                                 ▼
            BlinkDetector  ◄──── bloqueia se a cabeça ────    HeadDetector
            conta piscadas       está em movimento rápido     conta movimentos rápidos
                    │                                                 │
                    └──────────────► tela, terminal e CSV ◄───────────┘
```

- **Calibração:** nos primeiros segundos o programa só observa. Guarda a
  abertura normal de cada olho (percentil 90 do EAR) e a posição de repouso
  da cabeça (mediana dos ângulos). Os limites dos detectores partem desses
  valores, e não de números fixos iguais para todo mundo.
- **Piscadas:** cada olho passa por uma máquina de estados (aberto → fechando
  → fechado → abrindo → aberto). Fechamentos lentos não contam. Se os dois
  olhos estiveram fechados ao mesmo tempo, conta **uma** piscada simultânea;
  senão, conta a do olho esquerdo ou a do direito.
- **Cabeça:** os ângulos passam por um One Euro Filter e a velocidade é
  calculada com o tempo real de cada frame. O movimento começa quando a
  velocidade passa de um limite e só é contado se a cabeça terminar longe da
  posição de repouso. Por isso a volta ao centro não vira um segundo evento.
- **Saída:** contadores na tela, eventos no terminal e um CSV com uma linha
  por frame em `logs/`, para análise e gráficos.

| Arquivo | Para que serve |
|---|---|
| `src/main.py` | junta tudo: lê o vídeo e chama os outros. Não faz contas |
| `src/config.py` | os números que podem ser ajustados |
| `src/vision/face_tracker.py` | fala com o MediaPipe e devolve os pontos do rosto |
| `src/vision/drawing.py` | desenha os pontos na imagem |
| `src/detectors/blink_detector.py` | mede a abertura dos olhos e conta piscadas |
| `src/detectors/head_detector.py` | mede os ângulos da cabeça e conta movimentos rápidos |
| `src/calibration/calibrator.py` | mede o que é normal para o usuário |
| `src/filters.py` | One Euro Filter, que tira o tremor dos ângulos |
| `src/events.py` | o formato comum de um evento contado |

## Instalação

Requer Python 3.11.

```
py -3.11 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### Modelo do MediaPipe

Os arquivos `.task` não ficam no git. Baixe o Face Landmarker e salve em
`models/face_landmarker.task`:

https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/latest/face_landmarker.task

## Uso

```
.venv\Scripts\python.exe src\main.py "videos\meu_video.mp4"
```

Tecla `q` encerra. O log por frame é salvo em `logs/`.
