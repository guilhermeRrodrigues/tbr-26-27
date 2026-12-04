# Robô TBR 2026 — música no buzzer (tema de Super Mario Bros.)
# =============================================================
# Começa com a PRIMEIRA saída de cada partida (main.py chama comecar()) e para
# sozinha aos TEMPO_MUSICA_MS (2 min).
#
# Não bloqueia: o tom é indefinido (beep com duração negativa retorna na hora)
# e tick() troca de nota a cada colcheia. tick() roda dentro de tbr._checar(),
# que todo laço de saída chama, e no laço do menu. Por isso a melodia avança
# só enquanto o robô está em algum desses laços.
#
# Silêncio: um beep de 1 ms troca o tom indefinido por um som que acaba
# logo. Não verificado no hub: se a música não parar, é isso.
#
# Roda NO HUB. Dialeto do hub: formatação com %, sem f-strings, sem anotações.

import tbr
from pybricks.tools import StopWatch

TEMPO_MUSICA_MS = 120000            # 2 min, contados desde comecar()
COLCHEIA_MS = 150                   # 200 BPM: colcheia = meia batida

# Tema de abertura em frequências (Hz), uma por colcheia; 0 = pausa. Números
# em vez de nomes de nota: o programa do hub está no limite de tamanho.
# Transcrição de cabeça: confira de ouvido e corrija as notas erradas.
_T1 = (659, 659, 0, 659, 0, 523, 659, 0, 784, 0, 0, 392, 0, 0)
_T2 = (523, 0, 0, 392, 0, 0, 330, 0, 440, 0, 494, 0, 466, 440, 0)
_T3 = (392, 659, 784, 880, 698, 784, 0, 659, 0, 523, 587, 494, 0, 0)
MELODIA = _T1 + _T2 + _T3 + _T2

_cron = None
_ultima = -1


def comecar():
    # Começa (ou recomeça) a música. Chamado na primeira saída da partida.
    global _cron, _ultima
    _cron = StopWatch()
    _ultima = -1
    tbr._gancho = tick


def tick():
    # Chamado em todo laço: troca a nota quando a colcheia muda.
    global _cron, _ultima
    if _cron is None:
        return
    t = _cron.time()
    if t >= TEMPO_MUSICA_MS:
        _cron = None
        tbr.hub.speaker.beep(440, 1)        # encerra o tom indefinido
        return
    i = t // COLCHEIA_MS
    if i == _ultima:
        return
    _ultima = i
    f = MELODIA[i % len(MELODIA)]
    if f == 0:
        tbr.hub.speaker.beep(440, 1)        # pausa: encerra o tom anterior
    else:
        tbr.hub.speaker.beep(f, -1)         # tom indefinido até a próxima nota

