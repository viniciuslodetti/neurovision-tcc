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
  calibração, usado para a duração e os movimentos por minuto.

| Arquivo | Para que serve |
|---|---|
| `src/main.py` | lê o vídeo, chama o núcleo, desenha na janela e grava o CSV. Não faz contas |
| `src/monitor.py` | o núcleo: recebe frame + timestamp e devolve os eventos. Não depende de interface |
| `src/app.py` | a entrada da tela no navegador (Streamlit): mostra o login ou, já logado, o menu lateral com as páginas |
| `src/ui/auth.py` | telas de login e cadastro (com o aceite obrigatório do termo) |
| `src/ui/terms.py` | o Termo de uso e privacidade (LGPD), mostrado no cadastro e no Perfil |
| `src/ui/new_session.py` | página Nova Sessão: escolhe entre câmera ao vivo e vídeo enviado; no vídeo, roda o núcleo mostrando a prévia e os contadores, e salva a sessão no banco |
| `src/ui/camera.py` | câmera ao vivo (streamlit-webrtc): cada frame da webcam passa pelo núcleo numa thread separada, a página mostra os contadores e, ao encerrar, salva a sessão |
| `src/ui/live_panel.py` | o painel ao lado da imagem na Nova Sessão (status, tempo, taxa, contagem por tipo e últimos movimentos), igual nos dois modos |
| `src/ui/overlay.py` | desenha sobre o frame os pontos do rosto, dos olhos e os ombros, com tamanho proporcional ao vídeo (usado nos dois modos) |
| `src/ui/history.py` | página Histórico: lista as sessões salvas, mostra os detalhes de uma e exclui |
| `src/ui/session_view.py` | mostra uma sessão (cartões, gráfico ao longo do tempo e tabela de movimentos); usado pela Nova Sessão e pelo Histórico |
| `src/ui/dashboard.py` | página Dashboard (inicial): filtro de período, cartões de resumo, movimentos por dia e por tipo, distribuição, movimentos por minuto em cada sessão e exportação em PDF/CSV |
| `src/ui/report_pdf.py` | monta o relatório em PDF baixado no Dashboard (biblioteca fpdf2) |
| `src/ui/profile.py` | página Perfil: altera nome, e-mail e senha, mostra o termo e exclui a conta |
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
| `iniciar_servidor.bat` | liga o app e o Cloudflare Tunnel, que dá um endereço público para acessar de qualquer lugar |
| `src/ui/access.py` | descobre se a página foi aberta no localhost ou pelo link público, para deixar a imagem mais leve pelo link |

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

- **Dashboard** (página inicial).
  - **Filtro de período**: últimos 7 dias, 30 dias, tudo, ou personalizado (calendário). Vale para todo o resto.
  - **Cartões**: sessões, movimentos, média por sessão e tempo monitorado.
  - **Gráficos**:
    - movimentos por dia separados por tipo (por semana em períodos acima de 31 dias);
    - distribuição entre piscadas, cabeça e ombros;
    - movimentos por minuto em cada sessão.
  - **Exportação** do período (PDF e CSV lado a lado, ao lado do filtro):
    - PDF: resumo, tipos e sessões;
    - CSV: um movimento por linha, para o Excel.

  Antes havia uma página Relatórios, que repetia os cartões e os gráficos. Ela foi juntada ao Dashboard.
- **Nova Sessão**, em dois modos. Nos dois, a sessão só é salva se a
  calibração terminou.
  - **Câmera ao vivo** (padrão): em "Iniciar sessão" o navegador pede acesso
    à webcam. A imagem volta com os pontos desenhados (espelhada, como um
    espelho) e os contadores se atualizam a cada meio segundo. Em "Encerrar
    sessão" ela vai para o banco. O vídeo não é gravado.
  - **Enviar vídeo**: recebe um arquivo, mostra a prévia e os contadores
    enquanto processa, e no fim salva a sessão. Pelo link público a prévia é
    menor e atualizada 4 vezes por segundo (no localhost, até 15): cada
    imagem sai do computador pela internet, e imagens demais travariam a
    prévia. A análise usa todos os quadros nos dois casos.

  Nos dois modos, a imagem ocupa a largura da coluna (vídeo em pé fica com
  faixas escuras dos lados) e o painel ao lado tem a mesma altura. O painel
  mostra o status, os movimentos detectados, o tempo, a taxa por minuto, uma
  barra por tipo e os últimos movimentos. Em telas menores ele fica compacto e
  esconde os últimos movimentos.

  Ao vivo, o núcleo processa cerca de 17 a 20 quadros por segundo neste
  computador (o MediaPipe leva ~45 ms por quadro); os quadros que chegam
  enquanto ele ainda trabalha são pulados. No vídeo de teste 3, isso mudou
  pouco a contagem (13 a 15 piscadas, contra 14 processando todos os
  quadros). A câmera só funciona em `localhost` ou em um endereço `https`,
  que é uma exigência dos navegadores.

  A imagem ao vivo é comprimida duas vezes. Na ida, o Chrome a comprime ao
  mandar para o Python, e às vezes reduz a resolução (ex.: 640x360 para
  480x270) quando falta processador; o componente não deixa controlar isso.
  Na volta para a tela, a taxa do codificador (VP8 da aiortc) foi aumentada:
  começa em 2 Mbps em vez de 250-500 kbps, e a imagem fica nítida já no
  início. A volta não muda a contagem, porque o núcleo analisa a imagem que
  chega.

  **Limitação: a câmera precisa ficar parada.** A cabeça e os ombros são
  medidos em relação à câmera (e a calibração guarda o repouso nessa mesma
  referência). Se a câmera se mexe (ex.: celular na mão), o sistema conta isso
  como movimento do usuário. As piscadas quase não são afetadas, porque a
  medida compara o olho com ele mesmo, mas podem ser bloqueadas quando o
  movimento da câmera parece um movimento rápido de cabeça. A Nova Sessão
  mostra um aviso para apoiar a câmera. Uma melhoria futura seria detectar o
  movimento do fundo da imagem e pausar a contagem enquanto a câmera se mexe.

  O desenho é feito depois da análise e também não muda a contagem. São os
  mesmos pontos do `main.py`, mas com o tamanho proporcional à largura do
  vídeo: em Full HD ficam iguais aos de lá; na webcam (640 px) ficam com 1 px
  de raio, para não virarem uma mancha sobre o rosto.
- **Histórico**: lista as sessões salvas; clicar numa linha mostra os
  detalhes e permite excluí-la.
- **Perfil**: em duas colunas. À esquerda, um cartão com as iniciais, o
  e-mail, a data de criação da conta e o total de sessões e movimentos, e
  abaixo dele a privacidade. À direita, os formulários. Altera nome, e-mail e
  senha (pedindo a senha atual). Também
  mostra o termo e permite **excluir a conta**, pedindo a senha. A exclusão
  apaga a conta, todas as sessões e todos os movimentos, e é definitiva.

**LGPD.**
- Os dados de movimentos podem ser ligados à saúde, então a LGPD os trata
  como dado sensível (art. 11), que pede consentimento específico. Por isso o
  cadastro só é concluído com o aceite do **Termo de uso e privacidade**
  (`src/ui/terms.py`). O termo fica dentro do formulário, num bloco
  recolhível logo acima da caixa de aceite, para a pessoa ler onde aceita.
- Não há coluna nova no banco: como não dá para criar conta sem aceitar, a
  data de criação da conta é também a data do aceite.
- O termo diz quem é o responsável pelos dados e como falar com ele (art. 9º)
  e que o uso é para maiores de 18 anos (art. 14, dados de menores). A caixa
  de aceite confirma a idade.
- O termo diz o que é guardado, para quê, onde e por quanto tempo. Ele também
  diz onde, no sistema, ficam os direitos do art. 18:
  - baixar os dados (Dashboard);
  - corrigir (Perfil);
  - excluir uma sessão (Histórico);
  - excluir a conta (Perfil).
- Se o sistema mudar o que faz com os dados, o termo precisa mudar junto.

Os gráficos comparam sessões por **movimentos por minuto**, e não pelo total,
porque sessões de durações diferentes não são comparáveis pelo total. As
cores dos tipos (roxo, laranja, verde-água) foram escolhidas para continuar
distinguíveis por pessoas com daltonismo.

## Usar o seu computador como servidor

O app roda neste computador, com o banco SQLite local, e o **Cloudflare
Tunnel** (gratuito, sem conta) cria um endereço público com HTTPS. O HTTPS é
necessário porque o navegador só libera a câmera nele. O túnel se conecta ao
servidor da Cloudflare em São Paulo (Guarulhos).

1. Uma vez só: baixe o `cloudflared-windows-amd64.exe` do GitHub oficial
   (github.com/cloudflare/cloudflared, em *Releases*) e salve como
   `tools\cloudflared.exe`. A pasta `tools/` fica fora do git.
2. Dê dois cliques em `iniciar_servidor.bat`. Ele abre o app numa janela e o
   túnel em outra.
3. Na janela do túnel aparece, num quadro, um endereço terminando em
   `.trycloudflare.com`. É esse que você abre e compartilha.

Cuidados:

- O endereço muda cada vez que o `.bat` é aberto. O sistema só funciona com
  o computador ligado e as duas janelas abertas; para desligar, feche as duas.
- O túnel gratuito aceita arquivos de até 100 MB por envio.
- Pelo link, a imagem da câmera que volta para a tela se ajusta à velocidade
  da rede (de 0,25 a 1,5 Mbps). No localhost ela fica sempre nítida (de 1,5
  a 4 Mbps). Um mínimo alto pelo link entupia o upload e a imagem atrasava.
- A câmera ao vivo de quem acessa de outra rede (por exemplo, 4G) pode não
  conectar, porque o vídeo dela vai direto até este computador, fora do túnel.
- O termo avisa que, pelo link público, o tráfego passa pela Cloudflare, que
  só o repassa.
