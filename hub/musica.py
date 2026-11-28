# Robô TBR 2026 — música no buzzer (menu, letra M)
# ================================================
# Toca o tema de Super Mario Bros. pelo alto-falante do hub, repetido até
# completar TEMPO_MUSICA_S segundos (2 min). A notação é a do Pybricks
# (play_notes): nota + oitava + /duração, R para pausa.
#
# play_notes BLOQUEIA até a música acabar: enquanto toca, o central NÃO aborta
# (o menu só volta ao fim). Não toque no meio de uma saída.
#
# Roda NO HUB. Dialeto do hub: formatação com %, sem f-strings, sem anotações.

import tbr

TEMPO_BPM = 200                     # BPM com a semínima como batida
TEMPO_MUSICA_S = 120                # tempo total aproximado da música

# Tema de abertura, em colcheias (/8). Transcrição de cabeça: confira de
# ouvido na primeira vez e corrija as notas que saírem erradas.
MELODIA = (
    "E5 E5 R E5 R C5 E5 R G5 R R G4 R R "
    "C5 R R G4 R R E4 R A4 R B4 R Bb4 A4 R "
    "G4 E5 G5 A5 F5 G5 R E5 R C5 D5 B4 R R "
    "C5 R R G4 R R E4 R A4 R B4 R Bb4 A4 R"
)


def tocar_tema():
    notas = MELODIA.split()
    # Colcheia = meia batida: 60 / BPM / 2 segundos.
    colcheia_s = 30.0 / TEMPO_BPM
    passadas = int(TEMPO_MUSICA_S / (len(notas) * colcheia_s) + 0.5)
    if passadas < 1:
        passadas = 1
    # Gerador: não monta a lista repetida na memória (o hub tem pouca RAM).
    sequencia = (("%s/8" % n) for _ in range(passadas) for n in notas)
    tbr.hub.speaker.play_notes(sequencia, tempo=TEMPO_BPM)
