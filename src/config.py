# Duração da calibração, em segundos. Nesse período a pessoa age normalmente,
# de frente para a câmera; não precisa ficar parada.
# TEMPORÁRIO: 3 s para desenvolver com o vídeo de teste (17 s). Valor real: 20.
CALIBRATION_SECONDS = 3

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
