# Robô TBR 2026 — menu da partida (v3)
# ====================================
# Um único programa no hub. Na matriz aparece o item escolhido:
#   1, 2, 3...   saídas (saidas.py)
#   N            nova partida: zera o cronômetro de 120 s
#   letras       rotinas de calibração, medida e teste (rotinas_cal.py)
#
# Com uma SAÍDA selecionada, a luz é a MIRA da largada (config.LARGADA_MIRA):
#   verde     robô na direção da saída e giroscópio parado (pode apertar)
#   amarela   perto: acerte o robô à mão (numa saída com leitura esperada,
#             4º item de saidas.SAIDAS: o robô vai girar sozinho ao largar)
#   vermelha  torto (no gabarito: robô fora do gabarito)
# Os limites estão em config.py (LARGADA_MIRA_OK/PERTO, LARGADA_MAX_DESVIO).
# Antes da 1ª saída não há referência da mesa e a luz fica verde.
#
#   ◀ ▶       escolhem o item
#   central    roda a SAÍDA ao ser APERTADO (sem esperar soltar e sem bipe);
#              N e as letras só rodam com o central SEGURADO
#              config.MENU_SEGURAR_MS (bipa ao valer). Durante uma saída, um NOVO toque no
#              central ABORTA e volta ao menu.
#   Bluetooth  encerra o programa
#
# Depois de uma saída completa o menu avança sozinho para a próxima. O
# cronômetro da partida (120 s) começa na primeira saída e só zera com o N.
#
# Um ERRO dentro de uma saída, inclusive na largada (nome errado, argumento
# impossível, sensor desligado) não derruba o programa: o robô para, a luz fica vermelha, o erro
# aparece no console e o menu volta. Entre as saídas as RODAS ficam soltas
# (coast): é assim que o firmware reestima o bias do giroscópio. Os anexos
# seguram a posição (hold), menos depois de um erro.
#
# Roda NO HUB. Dialeto do hub: formatação com %, sem f-strings, sem anotações.

import gc
import usys

from pybricks.parameters import Button, Color
from pybricks.tools import wait, StopWatch

import config
import tbr
import saidas
import rotinas_cal
import musica

# Assinatura impressa no boot: no `tbr rodar` ela confirma qual programa subiu.
print("%s menu" % config.NOME_PROGRAMA)


def _bateria():
    try:
        return tbr.hub.battery.voltage()
    except Exception:
        return 0


def _avisar(texto, letra="!"):
    print("AVISO: " + texto)
    tbr.hub.display.char(letra)
    tbr.hub.light.on(Color.ORANGE)
    tbr.hub.speaker.beep(300, 300)
    wait(700)


# --- Diagnóstico de boot: o que este hub está usando DE VERDADE ----------------
try:
    from pybricks import version as _versao
    print("DIAG firmware", _versao)
except ImportError:
    print("DIAG firmware: desconhecido")
print("DIAG build: %s" % getattr(rotinas_cal, "BUILD", "completa"))
print("DIAG calibracao gravada: %s" % (", ".join(tbr.cal_gravada) or "NADA (padroes do config.py)"))
print("DIAG roda=%.2f bitola=%.2f (gravada %.2f)" % (tbr.cal["roda"], tbr.config.BITOLA_MM, tbr.cal["bitola"]))
for _a in tbr._anexos:
    print("DIAG anexo %s (porta %s) %s" % (_a.nome, tbr._letra(_a.porta),
                                           "ok" if _a.motor is not None else "AUSENTE"))
print("DIAG perfil preciso", tbr._perfis[tbr.PRECISO])
print("DIAG perfil relampago", tbr._perfis[tbr.RELAMPAGO])
print("DIAG pid padrao do rumo", tbr._PID0)
print("DIAG imu", tbr.hub.imu.settings())
print("DIAG bateria %d mV, memoria livre %d" % (_bateria(), gc.mem_free()))

# Cada item: (rótulo na matriz, nome, função, é_saida, direção nominal,
# leitura esperada do giroscópio na largada)
ITENS = []
for _i in range(len(saidas.SAIDAS)):
    _entrada = tuple(saidas.SAIDAS[_i]) + (None, None)
    ITENS.append((str(_i + 1), _entrada[0], _entrada[1], True, _entrada[2], _entrada[3]))

# Rótulo da saída cuja largada fixou a referência da mesa em vigor.
_dono = None



def _nova_partida():
    tbr.zerar_partida()
    print("Nova partida: cronometro zerado (comeca na proxima saida)")


ITENS.append(("N", "Nova partida", _nova_partida, False, None, None))
for _letra_r, _nome_r, _funcao_r in rotinas_cal.ROTINAS:
    ITENS.append((_letra_r, _nome_r, _funcao_r, False, None, None))


def _soltar():
    while tbr.hub.buttons.pressed():
        wait(10)


def _segurou():
    # N e as rotinas só valem com o central SEGURADO: um toque sem querer
    # (◀ a partir da saída 1 cai nas letras) não põe o robô a girar na mesa.
    tbr.hub.light.on(Color.ORANGE)
    cron = StopWatch()
    while Button.CENTER in tbr.hub.buttons.pressed():
        if cron.time() >= config.MENU_SEGURAR_MS:
            return True
        wait(10)
    tbr.hub.speaker.beep(200, 80)       # soltou cedo: não roda
    return False


def _esperado(item):
    # Leitura esperada na largada desta saída (None = não corrige). Na
    # relargada da saída que fixou a referência, a conta é contra a própria
    # colocação anterior: 0.
    e = item[5]
    if e is not None and item[0] == _dono:
        return 0
    return e


def _cor_mira(nominal, esp):
    # Mira da largada: verde só com o robô na direção E o giroscópio parado.
    if not config.LARGADA_MIRA:
        return Color.GREEN
    r = tbr.desvio_largada(nominal)
    if r is None:
        return Color.GREEN
    d = abs(r[0])
    if config.LARGADA_COMPENSADA:
        ok, perto = config.LARGADA_MIRA_OK, config.LARGADA_MIRA_PERTO
    else:
        # No gabarito a deriva desde a última largada entra no desvio: a
        # mira só acusa o robô fora do gabarito.
        ok, perto = config.LARGADA_MIRA_PERTO, config.LARGADA_MAX_DESVIO
        if esp is not None and config.LARGADA_CORRIGE:
            # Saída com leitura esperada: amarela = o robô corrige sozinho.
            d = abs(r[0] - esp)
            ok = config.LARGADA_CORRIGE
    if d <= ok and tbr.hub.imu.stationary():
        return Color.GREEN
    if d <= perto:
        return Color.YELLOW
    return Color.RED


def _mostrar_item(item):
    rotulo = item[0]
    if item[3]:
        tbr.hub.display.number(int(rotulo))
    else:
        tbr.hub.display.char(rotulo)
    tbr.hub.light.on(_cor_mira(item[4], _esperado(item)) if item[3] else Color.MAGENTA)


def _executar(item):
    global _dono
    rotulo, nome, funcao, e_saida, nominal, _ = item
    if e_saida:
        # Larga ao APERTAR (10/12): esperar o dedo soltar e o bipe de 80 ms
        # gastavam ~0,2 s do cronômetro por saída. O toque que disparou não
        # aborta: o tbr só volta a abortar depois de ver o central solto.
        tbr._solto = 0
    else:
        _soltar()                   # rotinas: o central que disparou não pode abortar
        tbr.hub.speaker.beep(800, 80)
    tbr.hub.light.on(Color.YELLOW)
    bat = _bateria()
    print(">>> %s %s (partida em %.1f s)" % (rotulo, nome, tbr.tempo_partida()))
    print("@S,ini,%s,%s,%.1f,%d,%d" % (rotulo, nome, tbr.tempo_partida(), bat, gc.mem_free()))
    cron = StopWatch()
    completa = False
    erro = False
    motivo = "ok"
    try:
        # A largada fica dentro do try: um erro nela também volta ao menu.
        if e_saida:
            if tbr.tempo_partida() == 0:
                tbr.iniciar_partida()
                musica.comecar()
            # A largada renova a referência antes de girar para corrigir:
            # o dono vale mesmo se o giro for abortado.
            esp = _esperado(item)
            antes = _dono
            _dono = rotulo
            if not tbr.largar(nominal, esp):
                _dono = antes
            tbr.zerar_anexos()
        funcao()
        completa = True
    except (tbr.SaidaAbortada, tbr.Desvio) as e:
        # Botão central, ou um desvio de rota com exigir_rota() que a saída
        # não capturou: para ali, os anexos seguram e o menu não avança.
        tbr.hub.light.on(Color.RED)
        tbr.hub.speaker.beep(200, 300)
        if isinstance(e, tbr.Desvio):
            motivo = "desvio"
            print("DESVIO na saida %s: %s" % (rotulo, e))
        else:
            motivo = "abortada"
            print("ABORTADA pelo botao central")
        _soltar()
    except Exception as e:
        # Erro na saída: para tudo e volta ao menu (o Bluetooth continua
        # encerrando o programa: SystemExit não é Exception). Os anexos
        # ficam SOLTOS: um motor preso segurando esquenta.
        erro = True
        motivo = "erro"
        tbr.parar_tudo()
        tbr.hub.light.on(Color.RED)
        tbr.hub.speaker.beep(150, 700)
        print("ERRO na saida %s (%s):" % (rotulo, nome))
        usys.print_exception(e)
        _soltar()
    finally:
        tbr.parar_tudo(segurar_anexos=not erro)     # rodas soltas: o bias reestima
        tbr.modo_giro(tbr.PRECISO)          # modo_giro() vale só na saída
        tbr.usar_giroscopio(True)           # usar_giroscopio() também
        tbr.exigir_rota(False)              # e exigir_rota()
        tbr._despejar()
        gc.collect()
    mem = gc.mem_free()
    # Os dois últimos campos (motivo e sinais de desvio) vieram depois: os
    # anteriores não mudam de lugar, o `tbr analisar` lê pelo índice.
    print("@S,fim,%s,%s,%.1f,%d,%d,%d,%s,%d"
          % (rotulo, nome, cron.time() / 1000.0, 1 if completa else 0, _bateria(), mem,
             motivo, tbr.desvios()))
    print("<<< %s levou %.1f s | partida %.1f s | restam %.1f s"
          % (rotulo, cron.time() / 1000.0, tbr.tempo_partida(), tbr.tempo_restante()))
    if mem < config.MEMORIA_AVISO:
        print("AVISO: memoria livre baixa (%d bytes)" % mem)
    if 0 < _bateria() < config.BATERIA_AVISO_MV:
        print("AVISO: bateria baixa (%d mV)" % _bateria())
    _soltar()                       # acabou com o dedo no botão: não larga a próxima
    return completa


def _avisos_de_boot():
    calibrado_3d, rotina_g = tbr._estado_imu()
    if not calibrado_3d:
        _avisar("IMU SEM CALIBRACAO 3D: rode `import _imu_calibrate` (docs/giroscopio.md)")
    if not rotina_g:
        _avisar("giroscopio sem a rotina G (heading_correction de fabrica)", "G")
    if not tbr.cal_gravada:
        _avisar("sem calibracao gravada, usando os padroes do config.py")
    faltando = [a.nome for a in tbr._anexos if a.motor is None]
    if faltando:
        _avisar("portas vazias: %s" % ", ".join(faltando), "?")
    bat = _bateria()
    if 0 < bat < config.BATERIA_AVISO_MV:
        _avisar("bateria baixa: %d mV (carregue antes da partida)" % bat, "B")


def menu():
    _avisos_de_boot()
    i = 0
    while True:
        _mostrar_item(ITENS[i])
        b = tbr.hub.buttons.pressed()
        if Button.RIGHT in b:
            i = (i + 1) % len(ITENS)
            _soltar()
        elif Button.LEFT in b:
            i = (i - 1) % len(ITENS)
            _soltar()
        elif Button.CENTER in b:
            if not ITENS[i][3] and not _segurou():
                continue
            completa = _executar(ITENS[i])
            # Saída completa avança para a próxima saída (nunca para as rotinas).
            if completa and ITENS[i][3] and i + 1 < len(saidas.SAIDAS):
                i += 1
        musica.tick()
        wait(20)


menu()
