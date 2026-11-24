# Robô TBR 2026 — rotina C (cor) do menu
# =====================================
# Separada de rotinas_cal.py para ir também na build de competição
# (`tbr gravar --competicao`): a luz do pavilhão muda o preto e o branco, e a
# equipe tem de poder recalibrar o sensor na mesa. rotinas_cal.py importa
# daqui a rotina e os auxiliares de botão.
#
# Roda NO HUB. Dialeto do hub: formatação com %, sem f-strings, sem anotações.

from pybricks.parameters import Button, Color
from pybricks.tools import wait

import calibracao
import config
import tbr


def _soltar_botoes():
    while tbr.hub.buttons.pressed():
        wait(10)


def _esperar_central():
    _soltar_botoes()
    while Button.CENTER not in tbr.hub.buttons.pressed():
        wait(10)
    _soltar_botoes()


def _ok(gravou):
    if gravou:
        tbr.hub.light.on(Color.GREEN)
        tbr.hub.speaker.beep(900, 200)
        print("Gravado. Reinicie o programa para usar os novos valores.")
    else:
        tbr.hub.light.on(Color.RED)
        tbr.hub.speaker.beep(200, 400)
        print("NAO gravado (valor fora da faixa ou falha no storage).")
    wait(1000)


def cor():
    """Passa os sensores sobre uma linha e grava o mínimo (preto) e o máximo
    (branco) de cada um."""
    print("=== Cor ===")
    nomes = [n for n, _ in config.SENSORES if n in tbr._sensores]
    if not nomes:
        print("Nenhum sensor de cor conectado.")
        _ok(False)
        return
    print("Coloque o robo ~5 cm ANTES de uma linha preta/branca, de frente para")
    print("ela. Central para comecar.")
    tbr.hub.display.char("C")
    _esperar_central()
    minimos = {}
    maximos = {}
    for n in nomes:
        minimos[n] = 100
        maximos[n] = 0
    tbr.zerar_rumo()
    tbr._ajustar(80, config.ACEL_RETA, None, None)
    tbr.db.straight(150, wait=False)
    try:
        while not tbr.db.done():
            for n in nomes:
                r = tbr.reflexao_crua(n)
                minimos[n] = min(minimos[n], r)
                maximos[n] = max(maximos[n], r)
            wait(5)
    finally:
        tbr.parar_tudo()
    pares = []
    for n, _ in config.SENSORES:
        if n in minimos:
            print("%s preto=%d branco=%d" % (n, minimos[n], maximos[n]))
            pares.append((minimos[n], maximos[n]))
        else:
            pares.append(tbr._cal_cor[n])       # ausente: mantém o que havia
    _ok(calibracao.salvar(tbr.hub, "cor", pares))
