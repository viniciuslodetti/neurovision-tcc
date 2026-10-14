# NeuroVision

TCC de Ciência da Computação. Sistema de monitoramento pessoal que usa visão computacional para identificar e contar movimentos repetitivos do próprio usuário pela webcam.

## Regra inegociável

O sistema **não tem finalidade médica** e **não diagnostica** Síndrome de Tourette nem qualquer outra condição. Ele apenas registra e conta movimentos observáveis para o usuário comparar as próprias sessões ao longo do tempo. Em código, comentários, textos de interface e documentação, use "movimentos repetitivos" ou "eventos", nunca "tiques" ou linguagem de diagnóstico.

## Como trabalhar comigo

- Estou recomeçando o projeto do zero para **entender tudo**. Explique o porquê de cada passo e avance em etapas pequenas, em vez de entregar muito código de uma vez.
- Quando eu enviar código, **analise primeiro o que já existe**. Preserve o que funciona e altere só o necessário.
- Prefiro solução simples, estável e explicável para a banca a algo complexo e difícil de validar.
- Não invente APIs antigas do MediaPipe. Uso a **MediaPipe Tasks API** atual (não `mp.solutions`).
- Responda em português.

## Prioridades (em ordem)

1. Funcionamento real
2. Precisão razoável
3. Poucos falsos positivos
4. Calibração individual
5. Detectar movimentos curtos e rápidos
6. Código limpo
7. Facilidade de explicar na banca
8. Terminar o TCC

## Escopo atual

Foco exclusivo no **núcleo de visão computacional**. Ainda não trabalhar com login, banco de dados, Streamlit ou relatórios.

Ordem de trabalho:

1. Captura (webcam ou arquivo de vídeo) + gravação + log em CSV
2. Piscadas
3. Cabeça
4. Ombros

Futuro, fora do escopo agora: Streamlit (interface), SQLite (armazenamento), histórico e relatórios de sessões.

## Tecnologias

- Python 3.11
- OpenCV
- MediaPipe Tasks API: Face Landmarker (`face_landmarker.task`) e, depois, Pose Landmarker (`pose_landmarker.task`)

## Estrutura planejada

```
NeuroVision/
├── src/
│   ├── main.py              # webcam/vídeo → MediaPipe → calibração → detectores → contadores → visualização
│   ├── config.py
│   ├── filters.py           # One Euro Filter etc.
│   ├── events.py            # tipo Event comum aos detectores
│   ├── vision/
│   │   ├── face_tracker.py
│   │   ├── pose_tracker.py
│   │   └── drawing.py
│   ├── detectors/
│   │   ├── blink_detector.py
│   │   ├── head_detector.py
│   │   └── shoulder_detector.py
│   └── calibration/
│       └── calibrator.py
└── models/                  # arquivos .task (fora do git)
```

Pode ser ajustada se houver solução melhor, mas sem dezenas de arquivos desnecessários. O `main.py` não deve conter cálculos: só orquestra. O núcleo deve ser independente da interface (recebe frame + timestamp, devolve eventos) para facilitar a troca para Streamlit depois.

## O que detectar

### Piscadas
- Contadores separados: olho esquerdo, olho direito, simultânea.
- Uma piscada simultânea é **um único evento** (não +1 esquerda, +1 direita, +1 simultânea).
- Cada olho é analisado separadamente, com máquina de estados (ABERTO → FECHANDO → FECHADO → ABRINDO → ABERTO = 1 evento).

### Cabeça
- Movimentos rápidos para esquerda, direita, cima, baixo e inclinações rápidas.
- Trabalhar com orientação: yaw (esquerda/direita), pitch (cima/baixo), roll (inclinação).
- Considerar amplitude, velocidade angular, duração, direção, retorno ao neutro e variação natural do usuário.
- Movimentos pequenos mas muito rápidos também devem ser detectados.
- Máquina de estados: NEUTRO → INICIADO → PICO → RETORNO → NEUTRO → +1 evento → COOLDOWN.

### Ombros (depois)
- Esquerdo, direito, ambos; elevação/jogada do ombro.
- Medidas normalizadas para não depender da distância até a câmera.

## Decisões técnicas já tomadas

**Geral**
- `main.py` aceita webcam **ou** arquivo de vídeo, para ajustar thresholds de forma reproduzível.
- Log por frame em CSV (timestamp, EAR, yaw/pitch/roll, velocidade, estados) para análise e gráficos.
- Validação: vídeos anotados manualmente → precisão, recall e F1.
- Velocidades calculadas com **timestamps reais**, não assumindo FPS fixo. MediaPipe em modo `VIDEO` ou `LIVE_STREAM` com timestamp em ms.
- Tentar 60 FPS com MJPG na câmera; a 30 FPS um movimento de 100–150 ms tem só 3–5 frames (limitação a citar no texto).
- Tipo `Event` comum: tipo, direção, timestamp, amplitude, velocidade de pico.

**Calibração (~20 s)**
- Serve para conhecer o comportamento natural do usuário (baseline), não para "aprender" movimentos.
- Estatística robusta: **mediana e MAD**, não média e desvio padrão.
- Baseline do olho aberto por percentil alto (ex.: P90) do EAR, pois a pessoa pisca durante a calibração.
- Thresholds adaptativos ao usuário (`k × ruído medido`), evitando valores universais fixos.
- DTW/templates/ML ficam como **trabalhos futuros**.

**Piscadas**
- Não emitir o evento no fechamento: aguardar janela de ~80–100 ms para decidir entre esquerda, direita ou simultânea.
- Comparar EAR com os blendshapes `eyeBlinkLeft`/`eyeBlinkRight` (`output_face_blendshapes=True`) e ficar com o melhor.
- Bloquear contagem de piscada durante movimento rápido da cabeça (mudança de pitch derruba o EAR).
- Conferir esquerda/direita se a imagem for espelhada com `cv2.flip`.

**Cabeça**
- Avaliar `output_facial_transformation_matrixes=True` do Face Landmarker para obter yaw/pitch/roll, antes de recorrer a `solvePnP`.
- Gatilho por **velocidade angular**; a amplitude confirma. Nada de "se ângulo > X então conta".
- Histerese: limite de entrada maior que o de saída.
- Direção definida pelo primeiro pico; período refratário para o retorno não virar um segundo evento na direção oposta.
- Não exigir retorno ao neutro para contar; neutro atualizado por EMA lenta apenas com a cabeça parada.
- **One Euro Filter** nos ângulos; velocidade derivada depois do filtro.

**Ombros**
- Normalizar pela largura entre os ombros.
- Elevação pela distância vertical ombro–orelha, cruzando com o detector de cabeça para evitar contaminação.
- Pose Landmarker é mais ruidoso que o Face: thresholds mais folgados.

## Visualização (desenvolvimento)

Duas janelas:

1. **NeuroVision**: imagem limpa da webcam com tempo, contadores e estado da calibração.
2. **NeuroVision Debug**: landmarks (rosto, olhos, ombros), EAR esquerdo/direito, thresholds, yaw/pitch/roll, velocidade, estados dos detectores e eventos detectados.

## Git

Não versionar: vídeos gravados (pesados e com o rosto do usuário), `venv/`/`.venv/`, `__pycache__/`, arquivos `.task` em `models/` (documentar no README de onde baixar) e os CSVs de log.
