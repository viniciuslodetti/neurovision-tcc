# Duração da calibração, em segundos. Nesse período a pessoa fica de frente
# para a câmera, parada e olhando para ela (como pede a tela da câmera ao vivo).
# Piscar é normal: o calibrador ignora as piscadas.
# 5 s: dá umas 80 a 150 amostras (bem acima do mínimo do calibrador) e cabe
# no vídeo de teste (17 s), sem deixar a pessoa esperando muito ao vivo.
CALIBRATION_SECONDS = 5

# Limites da piscada, como fração do EAR de olho aberto do usuário.
# Abaixo de START o olho começou a fechar; abaixo de CLOSED está fechado.
# Dois limites diferentes dão histerese: o estado não fica trocando quando o
# valor oscila perto de um limite.
BLINK_START_RATIO = 0.70
BLINK_CLOSED_RATIO = 0.60

# Velocidade mínima de fechamento para contar como piscada, em fração da
# abertura por segundo. 2.0 = fecharia o olho inteiro em meio segundo.
BLINK_MIN_SPEED = 2.0

# Tempo de espera, em ms, antes de decidir que só um olho piscou.
BLINK_PAIR_WINDOW_MS = 100

# Filtro One Euro dos ângulos da cabeça.
HEAD_FILTER_MIN_CUTOFF = 1.0
HEAD_FILTER_BETA = 0.05

# Movimento brusco da cabeça. Velocidades em graus por segundo, ângulos em graus.
# Começa quando a velocidade passa de START e termina quando cai abaixo de END.
HEAD_SPEED_START = 100
HEAD_SPEED_END = 30
# Deslocamento mínimo, em relação ao neutro, para contar. Abaixo disso é
# rápido mas pequeno demais.
HEAD_MIN_AMPLITUDE = 12

# Tempo, em segundos, que o neutro leva para se ajustar a uma posição nova
# com a cabeça parada. Alto de propósito: o neutro deve mudar devagar.
HEAD_NEUTRAL_TAU_S = 10

# As piscadas ficam bloqueadas durante um movimento rápido e por este tempo
# depois dele, em ms.
HEAD_BLOCK_HOLD_MS = 200

# Ombros: visibilidade mínima (0 a 1) que o Pose Landmarker precisa dar aos
# ombros para a medida valer. Abaixo disso o ponto pode estar fora da imagem
# ou escondido, e a posição é um palpite do modelo.
POSE_MIN_VISIBILITY = 0.5

# Filtro One Euro da altura dos ombros. O beta é maior que o da cabeça porque
# aqui a velocidade é medida em larguras de ombro por segundo (perto de 1),
# e não em graus por segundo (centenas).
SHOULDER_FILTER_MIN_CUTOFF = 1.0
SHOULDER_FILTER_BETA = 5.0

# Subida do ombro, em larguras de ombro por segundo. Começa acima de START e
# termina abaixo de END. No vídeo 3, o ombro parado ficou abaixo de 0,07 e os
# movimentos reais subiram a 0,4–1,6.
SHOULDER_SPEED_START = 0.3
SHOULDER_SPEED_END = 0.1
# Subida mínima, em fração da largura dos ombros, para contar. Com o ombro
# parado, o tremor do Pose chegou a 0,023; 0,035 deixa uma margem de 1,5x e
# ainda pega movimentos curtos (no vídeo 3, um de 0,039 em 11,7 s).
SHOULDER_MIN_AMPLITUDE = 0.035

# Tempo, em segundos, que o repouso do ombro leva para se ajustar a uma
# postura nova.
SHOULDER_NEUTRAL_TAU_S = 10

# Tempo de espera, em ms, antes de decidir que só um ombro subiu.
SHOULDER_PAIR_WINDOW_MS = 150
