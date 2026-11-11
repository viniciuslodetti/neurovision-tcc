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
- **Ombros:** o Pose Landmarker acha os dois ombros. A altura de cada um é
  medida em relação à própria posição de repouso, em fração da largura entre
  os ombros. Funciona como a cabeça (velocidade dispara, amplitude confirma)
  e conta esquerdo, direito ou os dois juntos como um evento só. Fica
  bloqueado durante movimento rápido da cabeça.
- **Saída:** contadores na tela, eventos no terminal e um CSV com uma linha
  por frame em `logs/`, para análise e gráficos.
- **Banco:** SQLite em `data/neurovision.db` (fora do git), seguindo a
  modelagem em `banco_img/`. Um **usuário** inicia várias **sessões** e cada
  sessão registra vários **eventos**. A senha é guardada como hash (PBKDF2
  com sal), nunca em texto. Só se salva a sessão cuja calibração terminou.
  A sessão guarda também `duracao_s`, o tempo monitorado depois da
  calibração, usado para a duração e os movimentos por minuto (a coluna é
  acrescentada sozinha em bancos criados antes dela).

| Arquivo | Para que serve |
|---|---|
| `src/main.py` | lê o vídeo, chama o núcleo, desenha na janela e grava o CSV. Não faz contas |
| `src/monitor.py` | o núcleo: recebe frame + timestamp e devolve os eventos. Não depende de interface |
| `src/app.py` | a entrada da tela no navegador (Streamlit): mostra o login ou, já logado, o menu lateral com as páginas |
| `src/ui/auth.py` | telas de login e cadastro |
| `src/ui/new_session.py` | página Nova Sessão: envia um vídeo, roda o núcleo mostrando a prévia e os contadores, e salva a sessão no banco |
| `src/ui/history.py` | página Histórico: lista as sessões salvas, mostra os detalhes de uma e exclui |
| `src/ui/session_view.py` | mostra uma sessão (cartões, gráfico ao longo do tempo e tabela de movimentos); usado pela Nova Sessão e pelo Histórico |
| `src/ui/dashboard.py` | página Dashboard (inicial): cartões de resumo, movimentos por dia e por minuto em cada sessão, com filtro de período |
| `src/ui/reports.py` | página Relatórios: escolhe o período, mostra resumo e gráficos, exporta PDF e CSV |
| `src/ui/report_pdf.py` | monta o relatório em PDF (biblioteca fpdf2) |
| `src/ui/profile.py` | página Perfil: altera nome, e-mail e senha |
| `src/ui/stats.py` | as contas das telas: agrupa sessões e movimentos por dia, sessão e tipo |
| `src/ui/charts.py` | os gráficos (Altair), com as mesmas cores em todas as telas |
| `src/ui/images.py` | lê os desenhos de `assets/` no formato que o Streamlit aceita |
| `.streamlit/config.toml` | o tema da tela (cores roxas, bordas, fonte) |
| `src/assets/` | os desenhos da tela (logo, ícones do cérebro e ilustração do cadastro), em SVG |
| `src/database.py` | cria o banco e salva/lê usuários, sessões e eventos |
| `src/config.py` | os números que podem ser ajustados |
| `src/vision/face_tracker.py` | fala com o MediaPipe e devolve os pontos do rosto |
| `src/vision/pose_tracker.py` | fala com o MediaPipe e devolve os pontos do corpo |
| `src/vision/drawing.py` | desenha os pontos na imagem |
| `src/detectors/blink_detector.py` | mede a abertura dos olhos e conta piscadas |
| `src/detectors/head_detector.py` | mede os ângulos da cabeça e conta movimentos rápidos |
| `src/detectors/shoulder_detector.py` | mede a altura dos ombros e conta quando sobem |
| `src/calibration/calibrator.py` | mede o que é normal para o usuário |
| `src/filters.py` | One Euro Filter, que tira o tremor dos ângulos |
| `src/events.py` | o formato comum de um evento contado |

## Instalação

Requer Python 3.11.

```
py -3.11 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

### Modelos do MediaPipe

Os arquivos `.task` não ficam no git. Baixe os dois e salve em `models/`
com estes nomes:

- `models/face_landmarker.task`:
  https://storage.googleapis.com/mediapipe-models/face_landmarker/face_landmarker/float16/latest/face_landmarker.task
- `models/pose_landmarker.task` (variante *full*):
  https://storage.googleapis.com/mediapipe-models/pose_landmarker/pose_landmarker_full/float16/latest/pose_landmarker_full.task

## Uso

```
.venv\Scripts\python.exe src\main.py "videos\meu_video.mp4"
```

Tecla `q` encerra. O log por frame é salvo em `logs/`.

Tela no navegador (abre em http://localhost:8501):

```
.venv\Scripts\python.exe -m streamlit run src\app.py
```

Depois do login, o menu lateral tem:

- **Dashboard** (página inicial): sessões, movimentos, média por sessão e
  tempo monitorado, com os gráficos de movimentos por dia e de movimentos
  por minuto em cada sessão. Filtro: últimos 7 dias, 30 dias ou tudo.
- **Nova Sessão**: recebe um vídeo, mostra a prévia com os pontos e os
  contadores enquanto processa, e no fim salva a sessão no banco (só se a
  calibração terminou).
- **Histórico**: lista as sessões salvas; clicar numa linha mostra os
  detalhes e permite excluí-la.
- **Relatórios**: escolhe um período, mostra o resumo e os gráficos e exporta
  em PDF (resumo, tipos e sessões) ou CSV (um movimento por linha, para o Excel).
- **Perfil**: altera nome, e-mail e senha (pedindo a senha atual).

Os gráficos comparam sessões por **movimentos por minuto**, e não pelo total,
porque sessões de durações diferentes não são comparáveis pelo total. As
cores dos tipos (roxo, laranja, verde-água) foram escolhidas para continuar
distinguíveis por pessoas com daltonismo.
