# Robô TBR 2026 — a linguagem das missões (v3)
# ============================================
# Funções em português por cima do Pybricks. Uma missão é só uma sequência
# delas:
#
#     from tbr import *
#
#     def m7():
#         andar_no_rumo(40, 0)
#         virar_para(90)
#         anexo("garra", -90)
#         voltar_base()
#
# Convenções:
#   - Distância em CENTÍMETROS, ângulo em GRAUS, tempo em MILISSEGUNDOS.
#   - Rumo 0 = a direção da saída (para onde o robô aponta na base). Positivo
#     = horário (direita). O rumo é ABSOLUTO: girar(90) duas vezes dá 180
#     exato, sem o erro de um giro passar para o próximo.
#   - Os rumos são GRAUS INTEIROS: o firmware só gira para graus inteiros
#     (virar_para(89.7) vira 90, com um aviso).
#   - Posição (x, y) em cm a partir do ponto de partida da saída. x cresce para
#     a frente, y cresce para a esquerda.
#   - Movimento devolve True se terminou, False se abortou (travou ou estourou
#     o tempo). A missão pode reagir: `if not andar(20): voltar_base()`.
#   - Entre um comando e outro o robô SEGURA a pose (rumo e posição): se for
#     empurrado, volta. parar=False emenda no próximo movimento sem frear.
#   - Botão CENTRAL durante uma saída = abortar tudo e voltar ao menu.
#
# O controle do giro e das retas é o do firmware (DriveBase com giroscópio, em
# C a cada 5 ms), afinado pelos perfis PRECISO e RELAMPAGO (config.py e
# rotina K). Laços em Python só onde um sensor manda parar.
#
# Roda NO HUB. Dialeto do hub: formatação com %, sem f-strings, sem anotações.
# Nomes que começam com _ são internos e não são exportados pelo import *.

from pybricks.hubs import PrimeHub
from pybricks.pupdevices import Motor
from pybricks.parameters import Button, Color, Stop
from pybricks.robotics import DriveBase
from pybricks.tools import wait, StopWatch
from umath import sin, cos, atan2, sqrt, pi

import config
import calibracao

# --- Constantes da linguagem -------------------------------------------------
LENTO = config.VEL_LENTO
NORMAL = config.VEL_NORMAL
RAPIDO = config.VEL_RAPIDO
# Velocidade e força máximas: andar(30, MAXIMO) ou anexo("anexo1", 90, MAXIMO).
MAXIMO = "maximo"

# Perfis do giro: virar_para(90, RELAMPAGO) ou modo_giro(RELAMPAGO).
PRECISO = "preciso"
RELAMPAGO = "relampago"

HORARIO = 1
ANTI_HORARIO = -1


class SaidaAbortada(Exception):
    """Levantada quando o botão central é apertado durante uma saída."""
    pass


class Desvio(Exception):
    """Levantada num desvio de rota quando a saída pediu exigir_rota()."""
    pass


# ===================================================================================
# BOOT
# ===================================================================================
hub = PrimeHub()
# O botão central fica livre para o menu e para abortar. Quem ENCERRA o
# programa é o botão Bluetooth.
hub.system.set_stop_button(Button.BLUETOOTH)

# O giroscópio calibra sozinho no boot, mas SÓ se o robô estiver imóvel. Até
# ficar pronto, nada anda (luz amarela).
hub.light.on(Color.YELLOW)
while not hub.imu.ready():
    wait(50)


def _letra(porta):
    return str(porta)[-1]


def _abrir(classe, porta, sentido, obrigatorio, rotulo):
    # Porta vazia: as rodas travam o boot com a letra piscando (não há robô sem
    # elas); sensores e anexos só avisam e ficam None.
    try:
        if sentido is None:
            return classe(porta)
        return classe(porta, sentido)
    except OSError:
        print("AVISO: %s: nada conectado (ou dispositivo errado) na porta %s"
              % (rotulo, _letra(porta)))
        if not obrigatorio:
            return None
        hub.light.on(Color.RED)
        while True:
            hub.display.char(_letra(porta))
            hub.speaker.beep(200, 150)
            wait(600)
            hub.display.off()
            wait(300)


_roda_dir = _abrir(Motor, config.PORTA_RODA_DIR, config.SENTIDO_RODA_DIR, True, "roda direita")
_roda_esq = _abrir(Motor, config.PORTA_RODA_ESQ, config.SENTIDO_RODA_ESQ, True, "roda esquerda")
# Zera os encoders ANTES de criar o DriveBase (lição do Baymax: o DriveBase
# captura o ângulo inicial dos motores ao nascer).
_roda_dir.reset_angle(0)
_roda_esq.reset_angle(0)

cal, cal_gravada = calibracao.carregar(hub)

# Bitola GEOMÉTRICA (config), não a "efetiva" da rotina B. Com use_gyro o
# firmware converte rumo em graus de roda pela bitola, e isso escala o controle
# do giro. Logs de 14/11: com 112 mm o giro de 90° passava 0°; com os 153,77 mm
# gravados pela B, passava 15 a 20° e voltava devagar.
db = DriveBase(_roda_esq, _roda_dir, cal["roda"], config.BITOLA_MM)
db.use_gyro(True)
# Graus de rumo por grau de diferença entre as rodas (esquerda - direita): o
# rumo "das rodas", que a vigia de derrapagem compara com o do giroscópio.
_KR = cal["roda"] / (2.0 * config.BITOLA_MM)
_DP = config.DERRAPA
# PID padrão do rumo, lido do firmware: os perfis são % dele.
_PID0 = db.heading_control.pid()
_TORQUE_DIST = db.distance_control.limits()[2]
db.distance_control.target_tolerances(speed=config.TOL_RETA_VEL, position=config.TOL_RETA_MM)

_perfis = {PRECISO: cal["preciso"], RELAMPAGO: cal["relampago"]}
_modo = PRECISO             # perfil da saída (modo_giro muda; o menu volta)
_aplicado = None            # perfil aplicado agora no controlador
_cfg = [config.VEL_NORMAL, config.ACEL_RETA, _perfis[PRECISO][7], _perfis[PRECISO][8]]
db.settings(_cfg[0], _cfg[1], _cfg[2], _cfg[3])


class _Anexo:
    def __init__(self, nome, porta, motor, tipo, graus_cm, curso):
        self.nome = nome
        self.porta = porta
        self.motor = motor
        self.tipo = tipo
        self.graus_cm = graus_cm
        self.curso = curso
        self.tarefa = None      # [modo, cron, teto, desde, zerar, sentido, acao]
        self.resultado = True
        self.torque_max = motor.control.limits()[2] if motor is not None else 0
        self.forca = 100
        self.segurando = False  # parado em hold pelo parar_tudo (fim de saída)
        self.solto = False      # soltar_anexo(): fica solto até a próxima saída


_anexos = []                # _Anexo, na ordem de config.ANEXOS


def _montar():
    for item in config.ANEXOS:
        nome, porta, sentido, tipo, graus_cm, curso = item
        m = _abrir(Motor, porta, sentido, False, "anexo %s" % nome)
        _anexos.append(_Anexo(nome, porta, m, tipo, graus_cm, curso))


_montar()

# --- Estado ------------------------------------------------------------------------
# Referencial do DriveBase = o da MESA (depois da referência). O rumo da saída é
# db.angle() - _base, com _base INTEIRO (a direção nominal da saída): a fração
# de quanto o robô foi solto torto fica dentro do db.angle(), e os alvos que
# vão ao firmware continuam inteiros.
_base = 0
_alvo = 0                   # rumo desejado, inteiro, no referencial do db
_segura = False             # o DriveBase está segurando o rumo _alvo (HOLD)
_passando = False           # o último movimento terminou com parar=False
# Uma CURVA com parar=False deixa a referência de rumo do firmware solta: o
# próximo comando parte do rumo em que o robô ESTÁ quando chega, não do alvo
# da curva (medido em 26/11: 25 graus adiante numa curva de 90). Enquanto
# estiver solta, o comando emendado calcula o giro pelo rumo medido, e o fim
# da emenda (ou o próximo movimento parado) crava o rumo com um giro absoluto.
_ref_solta = False
_desvios = 0                # sinais de desvio de rota desde a largada (ver _desvio)
_exigir = False             # exigir_rota(): um desvio levanta Desvio
_mesa = None                # StopWatch da referência da mesa (None = sem)
_x = 0.0
_y = 0.0
_dist_ant = db.distance()
_cron_partida = None
_buf = []                   # telemetria guardada até o fim do comando
_nivel = 0                  # profundidade de comandos cronometrados
# Rastro dos giros (rotina T): com uma lista aqui, _esperar guarda (ms, erro em
# centésimos de grau, taxa em décimos de grau/s) a cada _RASTRO_MS. None = desligado.
_rastro = None
_RASTRO_MS = 20
_RASTRO_MAX = 150


# ===================================================================================
# UTILIDADES INTERNAS
# ===================================================================================
_DICA = " (virgula em vez de ponto, ou argumentos trocados?)"


def _clamp(v, a, b):
    return max(a, min(b, v))


def _inteiro(v):
    # Arredonda para o inteiro mais perto (meio para longe do zero). O firmware
    # TRUNCA (89.7 viraria 89): a conta é feita aqui.
    if v >= 0:
        return int(v + 0.5)
    return -int(-v + 0.5)


def _norm180(a):
    while a > 180:
        a -= 360
    while a <= -180:
        a += 360
    return a


def _perto(alvo, ref):
    # O equivalente de `alvo` (mais ou menos voltas inteiras) a até 180 de `ref`.
    while alvo - ref > 180:
        alvo -= 360
    while alvo - ref <= -180:
        alvo += 360
    return alvo




def _rumo_txt(a):
    # Rumo da saída para imprimir: -180 a 180 (o db.angle() acumula voltas).
    return _norm180(a - _base)


def _tele(linha):
    if config.TELEMETRIA and len(_buf) < 60:
        _buf.append(linha)


def _aviso(texto):
    # Aviso vai junto com a telemetria: impresso no fim do comando.
    _buf.append("@W," + texto)


def _despejar():
    for linha in _buf:
        print(linha)
    del _buf[:]


def _teto(ms_teorico):
    return int(config.TETO_FATOR * ms_teorico) + config.TETO_MIN_MS


def _numero(nome, campo, v):
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        raise ValueError("%s: %s=%r nao e um numero%s" % (nome, campo, v, _DICA))


def _conferir_reta(nome, cm, vel, parar=True):
    # Compila e roda, mas o robô não faria o que a equipe escreveu. Casos
    # reais: andar_no_rumo(24, 358,5, LENTO) virou vel=5 e parar=150;
    # andar_no_rumo(32, RAPIDO, -21) virou rumo=450 e vel=-21.
    _numero(nome, "cm", cm)
    _numero(nome, "vel", vel)
    if not isinstance(parar, bool):
        raise ValueError("%s: parar=%r nao e True/False%s" % (nome, parar, _DICA))
    if vel < 0:
        raise ValueError("%s: vel=%r negativa; a re vem do sinal de cm%s" % (nome, vel, _DICA))
    if vel < config.VEL_MIN:
        raise ValueError("%s: vel=%r mm/s e baixa demais (minimo %d)%s"
                         % (nome, vel, config.VEL_MIN, _DICA))


def _conferir_giro(nome, rumo, vel):
    _numero(nome, "rumo", rumo)
    if vel == PRECISO or vel == RELAMPAGO:
        return
    _numero(nome, "vel", vel)
    if abs(vel) < 10:
        raise ValueError("%s: vel=%r graus/s e baixa demais%s" % (nome, vel, _DICA))


def _centro_cm(nome, centro):
    # centro= do virar_para -> cm do meio do eixo das rodas até o ponto em
    # torno do qual o robô gira (0 = o próprio eixo).
    if centro is False or centro is None:
        return 0.0
    if centro is True:
        if not config.GIRO_CENTRO_CM:
            _aviso("%s: GIRO_CENTRO_CM = 0: girou no eixo" % nome)
        return float(config.GIRO_CENTRO_CM)
    _numero(nome, "centro", centro)
    if abs(centro) > 30:
        raise ValueError("%s: centro=%r cm e longe demais do eixo%s" % (nome, centro, _DICA))
    return float(centro)


def _rumo_db(nome, rumo):
    # Rumo da saída (pode ter fração) -> alvo inteiro no referencial do db.
    r = _inteiro(rumo)
    if abs(rumo - r) > 0.01:
        _aviso("%s: rumo %s arredondado para %d" % (nome, rumo, r))
    return r + _base


def _ajustar(vel_reta, acel_reta, taxa_giro, acel_giro):
    # db.settings só quando muda (None = mantém). Pode mudar segurando a pose:
    # vale para o próximo movimento.
    novo = [vel_reta, acel_reta, taxa_giro, acel_giro]
    for i in range(4):
        if novo[i] is None:
            novo[i] = _cfg[i]
        novo[i] = int(abs(novo[i]))
    if novo != _cfg:
        db.settings(novo[0], novo[1], novo[2], novo[3])
        for i in range(4):
            _cfg[i] = novo[i]


def _aplicar_perfil(nome):
    global _aplicado
    if nome == _aplicado:
        return
    p = _perfis[nome]
    kp0 = _PID0[0]
    kd0 = _PID0[2]
    db.heading_control.pid(kp=kp0 * p[0] // 100, ki=kp0 * p[1] // 100,
                           kd=kd0 * p[2] // 100, integral_deadzone=p[3],
                           integral_rate=max(1, p[4]))
    db.heading_control.target_tolerances(speed=max(1, p[6]), position=max(1, p[5]))
    _aplicado = nome


def _perfil_vel(vel):
    # vel de giro -> (perfil, graus/s, graus/s^2)
    if vel == PRECISO or vel == RELAMPAGO:
        p = _perfis[vel]
        return vel, p[7], p[8]
    p = _perfis[_modo]
    if vel == LENTO:
        return _modo, min(config.GIRO_LENTO, p[7]), p[8]
    if vel == NORMAL or vel == RAPIDO:
        return _modo, p[7], p[8]
    return _modo, abs(vel), p[8]


def _atualizar_pose():
    # Odometria: integra cada pedacinho de distância na direção do giroscópio.
    global _x, _y, _dist_ant
    d = db.distance()
    dd = d - _dist_ant
    _dist_ant = d
    if dd:
        h = (db.angle() - _base) * pi / 180.0
        _x += dd * cos(h) / 10.0
        _y -= dd * sin(h) / 10.0      # rumo horário-positivo => y para a esquerda


def _manter():
    # Pose em dia e anexos vigiados: o que não pode parar nem numa pausa.
    _atualizar_pose()
    _vigiar_anexos()


_gancho = None                          # musica.tick, ligado por musica.comecar()


# Laços seguidos com o central SOLTO (5 = armado: o central aborta). O menu
# zera ao largar uma saída, que sai com o dedo ainda no botão: esse toque não
# aborta, e o abortar só volta a valer com o botão solto por 5 laços (50 ms,
# o repique do botão).
_solto = 5


def _checar():
    # Chamado em TODO laço: abortar, manter a pose e vigiar os anexos.
    global _solto
    _manter()
    if _gancho is not None:
        _gancho()
    if Button.CENTER in hub.buttons.pressed():
        if _solto > 4:
            parar_tudo()
            raise SaidaAbortada()
        _solto = 0
    elif _solto < 5:
        _solto += 1


def _emendado():
    # Veio de um movimento com parar=False e o robô ainda anda. Pergunta uma
    # vez por comando: a resposta consome o parar=False. Não dá para decidir
    # só pela velocidade: o firmware dá a reta por feita ainda a até
    # TOL_RETA_VEL mm/s, e o próximo comando viraria um arco em vez de girar.
    global _passando
    e = _passando and _segura and abs(db.state()[1]) >= 5
    _passando = False
    return e


def _soltar_rodas():
    global _segura, _passando
    db.stop()
    _segura = False
    _passando = False


def _parar_onde_esta():
    # Para e segura a pose MEDIDA (não empurra o que encostou). O rumo segurado
    # não é o _alvo: o próximo movimento firma.
    global _segura, _passando
    db.stop()
    db.hold()
    _segura = False
    _passando = False


def _esperar(teto_ms, alvo=None, progresso=0, minimo=0, fim=None, margem=15, preso=False,
             passa=0, passa_rumo=None, curto=0, derrapa=False):
    """Espera o DriveBase terminar: a vigia única de todo movimento nativo.

    alvo:      rumo (referencial do db) de um GIRO: liga o pouso, a medida de
               quanto passou do alvo e a vigia de giro invertido. Três faixas:
               - ASSENTOU: a até POUSO_TOL do alvo, girando a menos de
                 POUSO_PARADO_VEL, por POUSO_PARADO_MS (a rotina K mede o
                 mesmo assentar);
               - PERTO (até `tol`, POUSO_PERTO) sem assentar (atrito, integral
                 fraca): sai depois de POUSO_MS parado ou feito pelo
                 firmware, com um @W do resíduo;
               - LONGE e sem progresso: não é chegar (ver `preso`).
    progresso: ms sem avançar `minimo` (mm de distância, ou graus num giro)
               que contam como "encostou". Num giro, a até `tol` do alvo é
               sempre progresso (assentar não é encostar).
    preso:     sem progresso sai como "travado" (rodas soltas), não
               "encostou": é o giro comum preso longe do alvo.
    fim:       distância final (mm) de uma reta: a menos de `margem` mm dela,
               parar de andar é assentar, não "encostou".
    passa:     reta com parar=False (Stop.NONE): sentido da reta (+1/-1). Sai
               "ok" ao passar de `fim`. O db.done() do firmware também exige o
               RUMO a position_tolerance (1 grau no PRECISO), e com o rumo fora
               disso o robô seguia sem frear até o teto (saída 4, 14/11).
    passa_rumo: curva com parar=False: (rumo final, sentido +1/-1). Sai "ok"
               também quando o rumo MEDIDO chega nele: o rumo costuma chegar
               antes da distância, e esperar a distância era seguir girando.
    curto:     giro curto (GIRO_SEM_ESPERA): sai "ok" nesse ms, quando a
               trajetória do firmware já chegou ao alvo, assentado ou não.
    derrapa:   liga a vigia de DERRAPAGEM (config.DERRAPA), só nos giros
               parados: a cada janela compara quanto as rodas viraram o rumo
               (encoders) com quanto o robô virou (giroscópio). Rodas virando
               e o robô menos que a fração combinada disso, ainda longe do
               alvo: sai "derrapou", com as rodas já agarradas de novo, e o
               _virar reemite o resto mais devagar (_derrapou).
    → (motivo, ms, passou). motivo: "ok", "encostou", "teto", "travado",
    "invertido", "derrapou". Nos quatro últimos as rodas ficam soltas.
    """
    cron = StopWatch()
    e0 = 0.0
    s = 1.0
    tol = 2.0
    if alvo is not None:
        e0 = alvo - db.angle()
        s = 1.0 if e0 >= 0 else -1.0
        tol = max(config.POUSO_PERTO, _perfis[_aplicado][5] + 1.0)
    passou = 0.0
    feito = None
    parado = None
    assentou = None
    stall = None
    ref_t = 0
    ref_v = db.angle() if (alvo is not None and progresso) else db.distance()
    teorico = (teto_ms - config.TETO_MIN_MS) / config.TETO_FATOR
    motivo = "ok"
    rastro_t = -_RASTRO_MS
    dp_t = 0
    dp_r = (_roda_esq.angle() - _roda_dir.angle()) * _KR
    dp_g = db.angle()
    while True:
        _checar()
        t = cron.time()
        st = db.state()
        if derrapa and t - dp_t >= _DP[1]:
            r = (_roda_esq.angle() - _roda_dir.angle()) * _KR
            g = db.angle()
            a = r - dp_r
            # (g - dp_g) / a = a fração do giro das rodas que virou giro do robô.
            # Só ANTES do alvo e longe dele: perto, o robô passa do alvo e
            # volta, e na inversão as rodas andam sem o rumo mudar; já além
            # do alvo, as rodas freiam de volta e soltá-las deixava o robô
            # seguir girando (M5, 09/12 17h24: foi a 99 graus além).
            if (abs(a) >= _DP[2] and (alvo - g) * s > _DP[7]
                    and (g - dp_g) * a < _DP[3] * a * a):
                motivo = "derrapou"
                break
            dp_t = t
            dp_r = r
            dp_g = g
        if alvo is not None:
            e = alvo - db.angle()
            if (_rastro is not None and t - rastro_t >= _RASTRO_MS
                    and len(_rastro) < _RASTRO_MAX):
                # Inteiros (centésimos de grau, décimos de grau/s): não alocam.
                _rastro.append((t, int(e * 100), int(st[3] * 10)))
                rastro_t = t
            if -e * s > passou:
                passou = -e * s
            if abs(e) > abs(e0) + config.GIRO_INVERTIDO:
                motivo = "invertido"
                break
            taxa = abs(st[3])
            if abs(e) <= config.POUSO_TOL and taxa <= config.POUSO_PARADO_VEL:
                if assentou is None:
                    assentou = t
                elif t - assentou >= config.POUSO_PARADO_MS:
                    return "ok", t, passou
            else:
                assentou = None
            if curto and t >= curto:
                return "ok", t, passou
            if feito is None and db.done():
                feito = t
            if t > teorico and taxa <= config.POUSO_PARADO_VEL and abs(e) <= tol:
                if parado is None:
                    parado = t
            else:
                parado = None
            if t > teorico + config.POUSO_LONGE_MS and abs(e) <= tol:
                # Caçando perto do alvo (sem parar abaixo de POUSO_PARADO_VEL):
                # ia até o teto, 2,7 a 3,5 s (07/12). Segue segurando.
                _aviso("giro oscilando a %.2f grau do alvo" % e)
                return "ok", t, passou
            if ((feito is not None and t - feito >= config.POUSO_MS)
                    or (parado is not None and t - parado >= config.POUSO_MS)):
                # Não assentou no alvo: segue (o HOLD continua puxando) e avisa.
                if abs(e) > config.POUSO_TOL:
                    _aviso("giro assentou a %.2f grau do alvo" % e)
                return "ok", t, passou
        else:
            if db.done():
                return "ok", t, 0.0
            if passa and fim is not None and (db.distance() - fim) * passa >= 0:
                return "ok", t, 0.0
            if passa_rumo is not None and (db.angle() - passa_rumo[0]) * passa_rumo[1] >= 0:
                return "ok", t, 0.0
            # O critério de distância do db.done() (TOL_RETA_*) sem o do RUMO:
            # o done() também exige o rumo a 1 grau, e parado o HOLD não vence
            # o atrito; a reta esperava teorico + 300 ms (~150 ms a mais em 30%
            # das retas, 7-8/12).
            if (not passa and fim is not None and abs(st[1]) < config.TOL_RETA_VEL
                    and abs(db.distance() - fim) <= config.TOL_RETA_MM):
                return "ok", t, 0.0
            if t > teorico + 300 and abs(st[1]) < 5 and abs(st[3]) < 2:
                if parado is None:
                    parado = t
                elif t - parado >= config.POUSO_PARADO_MS:
                    return "ok", t, 0.0
            else:
                parado = None
        if progresso:
            v = db.angle() if alvo is not None else db.distance()
            if alvo is not None:
                perto = feito is not None or abs(alvo - v) <= tol
            else:
                perto = fim is not None and abs(fim - v) <= margem
            if abs(v - ref_v) >= minimo or perto:
                # Andou, ou chegou perto do fim (assentar não é encostar).
                ref_v = v
                ref_t = t
            elif t - ref_t > progresso:
                if preso:
                    if alvo is not None and e * s < 0 and -e * s <= config.POUSO_PASSOU_MAX:
                        # PASSOU do alvo e parou: é atrito (o HOLD não vence a
                        # estática), não encosto, porque o caminho de volta é o
                        # que ele acabou de girar. Segue SEGURANDO o rumo: a reta
                        # seguinte corrige andando. Soltar aqui fazia o próximo
                        # andar regirar o resíduo parado, falhar igual e não andar.
                        _aviso("giro passou %.2f grau do alvo e parou (atrito)" % (-e * s))
                        return "ok", t, passou
                    motivo = "travado"
                    break
                return "encostou", t, passou
        if t > teto_ms:
            motivo = "teto"
            break
        if db.stalled():
            if stall is None:
                stall = t
            elif t - stall > config.STALL_ABORTA_MS:
                motivo = "travado"
                break
        else:
            stall = None
        wait(config.PERIODO_MS)
    _soltar_rodas()
    if motivo == "derrapou":
        # Soltas, as rodas perdem o giro a mais e voltam a agarrar no piso:
        # espera o giro delas igualar o do robô (ou o tempo máximo).
        while (cron.time() - t < _DP[5]
               and abs((_roda_esq.speed() - _roda_dir.speed()) * _KR - db.state()[3]) > _DP[6]):
            _checar()
            wait(config.PERIODO_MS)
    return motivo, cron.time(), passou


def _derrapou(n, taxa, acel):
    # DERRAPOU (motivo do _esperar) num giro parado: as rodas giravam e o robô
    # não acompanhava. Elas já foram soltas e voltaram a agarrar; aqui entra a
    # n-ésima redução para o que falta do giro, que o _virar reemite: taxa x
    # fator^n, aceleração do giro x fator^2n (é ela que arranca a roda do
    # piso) e os ganhos do PRECISO (os do RELAMPAGO puxam as rodas com mais
    # força pelo mesmo erro). A trajetória nova parte do rumo MEDIDO, sem o
    # erro acumulado que fazia o firmware acelerar ainda mais as rodas.
    f = _DP[4] ** n
    _aviso("derrapou a %.1f do rumo: segue a %d%%" % (_alvo - db.angle(), f * 100))
    _ajustar(None, None, taxa * f, acel * f * f)
    _aplicar_perfil(PRECISO)


def _girar_ao_contrario():
    hub.light.on(Color.RED)
    # Rodas trocadas (PORTA_RODA_DIR/ESQ ou SENTIDO_RODA_* no config.py: a
    # rotina P confere) ou, com a P já aprovada, uma batida que empurrou o rumo
    # (07/12: na M7). Mensagem curta: cada letra ocupa o hub.
    print("ERRO: girou AO CONTRARIO do giroscopio: BATIDA ou rodas trocadas (rotina P)")


def _virar(alvo, vel, rel=None, travar_ms=0, curto=False):
    """Gira até o rumo `alvo` (referencial do db, inteiro) e SEGURA.

    rel: giro relativo exato (inteiro) a partir do alvo segurado; usado quando
    o DriveBase já segura um rumo (o firmware soma ao alvo anterior, sem erro).
    travar_ms: para se o rumo não andar 1 grau nesse tempo (virar_ate_travar).
    curto: trata como giro curto mesmo acima de GIRO_SEM_ESPERA (_cravar).
    → motivo de _esperar().
    """
    global _alvo, _segura, _passando, _ref_solta
    _passando = False
    if _ref_solta:
        # Referência solta (curva emendada): só o giro absoluto crava o rumo.
        rel = None
        _ref_solta = False
    perfil, taxa, acel = _perfil_vel(vel)
    _aplicar_perfil(perfil)
    _ajustar(None, None, taxa, acel)
    a0 = db.angle()
    # Quanto a trajetória do firmware gira: segurando, ela parte do rumo
    # segurado (rel); solto, do medido.
    curso = abs(alvo - a0)
    if rel is not None and _segura:
        curso = abs(rel)
        alvo = _alvo + rel
        db.turn(rel, then=Stop.HOLD, wait=False)
    else:
        # No turn(absolute=True) o firmware (drivebase.c) põe o alvo a até
        # 180 do rumo medido convertido para inteiro, aceitando ±180. Aqui o
        # alvo inteiro fica em (a0-180, a0+180]; como a conversão erra menos
        # de 1 grau (truncar, floor ou round), ele cai em [cur-180, cur+180]
        # e o firmware gira para o mesmo lado que esperamos. Vale com o robô
        # parado (coast assentado); ainda girando, uma meia-volta pode ir pelo
        # outro lado e a vigia acusar "girou AO CONTRARIO".
        alvo = _perto(alvo, a0)
        db.turn(alvo, then=Stop.HOLD, wait=False, absolute=True)
    _alvo = alvo
    _segura = True
    giro = abs(alvo - a0)
    teto = _teto(giro / taxa * 1000.0 + taxa * 1000.0 / acel)
    if travar_ms:
        motivo, ms, passou = _esperar(teto, alvo=alvo, progresso=travar_ms, minimo=1.0)
    elif curto or giro <= config.GIRO_SEM_ESPERA:
        # Parado, o HOLD não vence o atrito de poucos graus: esperar assentar
        # só gastava tempo. Espera a trajetória (triangular, 2 x raiz(curso /
        # acel)) chegar ao alvo, para o rumo segurado ser o alvo.
        ms = 2000.0 * sqrt(curso / acel) + config.GIRO_CURTO_MARGEM_MS
        motivo, ms, passou = _esperar(teto, alvo=alvo, curto=ms)
    else:
        # Giro comum: preso longe do alvo (encostado) desiste em vez de esperar o teto.
        ms = 0
        n = 0
        while True:
            motivo, t, passou = _esperar(teto, alvo=alvo, progresso=config.POUSO_LONGE_MS,
                                         minimo=config.POUSO_LONGE_MIN, preso=True,
                                         derrapa=n < _DP[0])
            ms += t
            if motivo != "derrapou":
                break
            n += 1
            _derrapou(n, taxa, acel)
            db.turn(alvo, then=Stop.HOLD, wait=False, absolute=True)
            _segura = True
        if n:
            _ajustar(None, None, taxa, acel)
    erro = alvo - db.angle()
    _tele("@G,%s,%d,%.1f,%d,%.2f,%.2f,%d"
          % (perfil, _rumo_txt(alvo), alvo - a0, ms, erro, passou, 1 if motivo == "ok" else 0))
    _aplicar_perfil(_modo)
    if motivo == "invertido":
        _girar_ao_contrario()
    if motivo != "ok" and motivo != "encostou":
        _aviso("giro para %d: %s, erro %.1f" % (_rumo_txt(alvo), motivo, erro))
        # "encostou" fica de fora: é o virar_ate_travar achando o que procurava.
        _desvio("giro " + motivo)
    return motivo


def _firmar():
    # Antes de um movimento relativo, o DriveBase tem de segurar o rumo _alvo.
    # Depois de um coast (início da saída, laço de sensor, abortar), um giro
    # absoluto curto devolve o robô a ele; já alinhado, não gasta nada.
    if _segura and not _ref_solta:
        return True
    return _virar(_alvo, NORMAL) == "ok"


def _cravar():
    # Fim de uma emenda que passou por curva: o firmware segura o rumo em que
    # o robô chegou, não o _alvo. Um giro absoluto curto acerta os dois.
    global _sem_cravar
    if not _ref_solta:
        return True
    if _sem_cravar:
        # Pedido por sem_cravar(): a referência fica solta e o próximo giro,
        # que é absoluto, crava o rumo sozinho.
        _sem_cravar = False
        return True
    # Resíduo de até 3 x POUSO_PERTO (12 graus): giro CURTO, que não espera
    # assentar nem dá "travado". Encostado numa missão o robô não gira (M3 na
    # M8, 09/12: 0,4 a 0,9 s parado e, com mais de 4 graus, "travado": as
    # rodas soltavam e os 3 comandos seguintes não andavam, 2 de 5 corridas).
    # O rumo segurado passa a ser o alvo e o movimento seguinte corrige
    # andando. Resíduo maior continua um giro comum.
    return _virar(_alvo, NORMAL,
                  curto=abs(_alvo - db.angle()) <= 3 * config.POUSO_PERTO) == "ok"


_sem_cravar = False


def sem_cravar():
    """A emenda (andar/curva com parar=False) que terminar em seguida NÃO faz
    o giro curto que acerta o rumo no fim. Use só quando o comando seguinte
    for um giro (virar_para, virar_ate_travar): ele já crava o rumo, e o giro
    do fim da emenda só gastaria tempo (encostado numa missão, ~1 s travado).
    Vale para UMA emenda."""
    global _sem_cravar
    _sem_cravar = True


def _nao_andou(nome):
    # O giro antes do movimento falhou (travado/teto): o movimento NÃO anda e
    # devolve False. Avisa com todas as letras para o log não parecer um
    # comando que "não fez nada" sem motivo.
    _aviso("%s NAO andou: o giro antes dele falhou" % nome)
    return False


def _desvio(texto):
    # VIGIA DE DESVIO: um sinal de que o robô saiu da rota (bateu, travou ou
    # teve o rumo empurrado). Conferido UMA vez no fim de cada movimento, nunca
    # no laço. Só conta e avisa (@W,desvio ...): a saída decide o que fazer,
    # com desvios() ou exigir_rota(). Os limiares (config.DESVIO_*) saíram dos
    # logs de 07 e 08/12: nas rodadas boas nenhum passo chega neles.
    global _desvios, _sem_cravar
    if not config.DESVIO_VIGIA:
        return
    _desvios += 1
    _aviso("desvio " + texto)
    if _exigir:
        if _segura:
            # Reta que deu "ok": o robô ainda anda (parar=False) ou empurra o
            # que encostou (HOLD). Para e segura onde está.
            _parar_onde_esta()
        _sem_cravar = False
        raise Desvio(texto)


# --- Cronômetro e caixa-preta por comando -----------------------------------------
def _fmt(v):
    if isinstance(v, float):
        return "%g" % v
    return str(v)


def _cronometrado(nome):
    def envolver(f):
        def w(*args, **kw):
            global _nivel
            _nivel += 1
            cron = StopWatch()
            try:
                return f(*args, **kw)
            finally:
                _nivel -= 1
                if _nivel == 0:
                    _despejar()
                    if config.CRONOMETRO:
                        partes = [_fmt(a) for a in args]
                        for k in kw:
                            partes.append("%s=%s" % (k, _fmt(kw[k])))
                        x, y, r = posicao()
                        print("T %6d ms  %s(%s)  x=%.1f y=%.1f rumo=%.1f erro=%.1f"
                              % (cron.time(), nome, ", ".join(partes), x, y, r,
                                 _alvo - db.angle()))
        return w
    return envolver


# ===================================================================================
# MOVIMENTO
# ===================================================================================
def _andar(nome, alvo, cm, vel, parar, tipo):
    global _alvo, _segura, _passando
    mm = _inteiro(cm * 10)
    emenda = _emendado()
    # Emenda depois de curva solta: o rumo de chegada varia até uns 19 graus
    # numa rodada boa, e a vigia do rumo não vale.
    solta = emenda and _ref_solta
    giro = 0
    if emenda:
        # Já andando (parar=False): não gira no lugar. Se o rumo pedido for
        # outro, muda em ARCO ao longo da reta.
        alvo = _perto(alvo, _alvo)
        # Depois de uma curva emendada (_ref_solta) a reta segue no rumo em
        # que o robô chegou; a diferença é acertada pela curva seguinte, que
        # mede o rumo, ou pelo giro que crava o fim da emenda.
        giro = alvo - _alvo
    elif _ref_solta or not (_segura and _perto(alvo, _alvo) == _alvo):
        if _virar(alvo, NORMAL, rel=_perto(alvo, _alvo) - _alvo) != "ok":
            return _nao_andou(nome)
    _aplicar_perfil(_modo)
    _ajustar(vel, config.ACEL_RETA, None, None)
    then = Stop.HOLD if parar else Stop.NONE
    d0 = db.distance()
    if mm == 0:
        return True
    if giro:
        # curve(raio, ângulo): de ré, raio e ângulo negativos mudam o rumo em +giro.
        raio = _inteiro(abs(mm) * 57.29578 / abs(giro))
        if mm > 0:
            db.curve(raio, giro, then=then, wait=False)
        else:
            db.curve(-raio, -giro, then=then, wait=False)
        _alvo = alvo
        tipo = "emendada"
    else:
        db.straight(mm, then=then, wait=False)
        if emenda:
            tipo = "emendada"
    _segura = True
    teto = _teto(abs(mm) / float(vel) * 1000.0)
    motivo, ms, _ = _esperar(teto, progresso=config.STALL_ABORTA_MS,
                             minimo=config.PROGRESSO_MIN_MM, fim=d0 + mm,
                             passa=0 if parar else (1 if mm > 0 else -1))
    if motivo == "encostou":
        _soltar_rodas()
        _aviso("%s: sem progresso (encostado?), abortado" % nome)
    elif motivo != "ok":
        _aviso("%s: %s" % (nome, motivo))
    _atualizar_pose()
    andou = db.distance() - d0
    e = _alvo - db.angle()
    _tele("@R,%s,%.1f,%d,%d,%d,%.1f,%.2f,%d,%s"
          % (_modo, cm, _rumo_txt(_alvo), vel, ms, andou / 10.0, e,
             1 if motivo == "ok" else 0, tipo))
    _passando = not parar and motivo == "ok"
    if motivo != "ok":
        _desvio("%s %s" % (nome, motivo))
    elif parar:
        # Parou "ok" antes do fim: encostou devagar (M5, 08/12: 11,2 de 13,55 cm).
        if tipo != "centro" and abs(mm) - abs(andou) > max(config.DESVIO_CM * 10,
                                                          config.DESVIO_PCT * abs(mm)):
            _desvio("%s andou %.1f de %.1f cm" % (nome, andou / 10.0, cm))
    elif not giro and not solta and abs(e) > config.DESVIO_RUMO:
        # Reta que passa (parar=False) no mesmo rumo: só um empurrão tira o
        # rumo tanto assim (M3 sob o arco, 08/12: 15,8 graus com ok=1).
        _desvio("%s com o rumo %.1f fora" % (nome, e))
    if parar and motivo == "ok" and not _cravar():
        return False
    return motivo == "ok"


def _andar_tempo(segundos, vel, parar, alvo=None, acel=config.ACEL_RETA, forca=None):
    # Anda por TEMPO, sem distância: as rodas giram `segundos` (negativo = de
    # ré) no rumo desejado (ou no `alvo`, referencial do db) e param. Não
    # aborta se travar: encostar na parede por tempo (alinhar) é o uso normal.
    # forca: % do torque (andar_com_forca).
    global _segura, _passando
    if alvo is None:
        if not _emendado() and not _firmar():
            return _nao_andou("reta por tempo")
    elif not _emendado() and (_ref_solta or not (_segura and _perto(alvo, _alvo) == _alvo)):
        if _virar(alvo, NORMAL, rel=_perto(alvo, _alvo) - _alvo) != "ok":
            return _nao_andou("reta por tempo")
    _aplicar_perfil(_modo)
    _ajustar(vel, acel, None, None)
    d0 = db.distance()
    v = vel if segundos >= 0 else -vel
    ms = int(abs(segundos) * 1000)
    cron = StopWatch()
    if forca is not None:
        db.distance_control.limits(torque=int(_TORQUE_DIST * forca / 100))
    try:
        # drive com guinada 0, partindo do rumo segurado: o firmware mantém o rumo.
        db.drive(v, 0)
        while cron.time() < ms:
            _checar()
            wait(config.PERIODO_MS)
    finally:
        if forca is not None:
            db.distance_control.limits(torque=_TORQUE_DIST)
    if parar:
        _parar_na_referencia()
        _passando = False
    else:
        _segura = True
        _passando = True
    _atualizar_pose()
    _tele("@R,%s,%.1f,%d,%d,%d,%.1f,%.2f,%d,tempo"
          % (_modo, segundos, _rumo_txt(_alvo), vel, cron.time(), (db.distance() - d0) / 10.0,
             _alvo - db.angle(), 1))
    return True


@_cronometrado("andar")
def andar(cm=None, vel=NORMAL, parar=True, segundos=None):
    """Anda `cm` centímetros no rumo desejado (negativo = de ré).

    O rumo desejado é o do último giro: se o robô foi empurrado, ele volta ao
    rumo antes de sair. parar=False emenda no próximo movimento sem frear; o
    próximo comando TEM de ser um movimento, ou o robô continua andando.

    andar(segundos=2) anda por TEMPO em vez de distância: gira as rodas 2 s
    na velocidade `vel` (segundos negativo = de ré). Não para se encostar:
    serve para alinhar na parede. Use cm OU segundos, não os dois.
    """
    if vel == MAXIMO:
        vel = config.VEL_FORCA
    if segundos is not None:
        if cm is not None:
            raise ValueError("andar: use cm OU segundos, nao os dois%s" % _DICA)
        _conferir_reta("andar", segundos, vel, parar)
        if segundos == 0:
            return True
        return _andar_tempo(segundos, vel, parar)
    if cm is None:
        raise ValueError("andar: falta cm (ou segundos=)%s" % _DICA)
    _conferir_reta("andar", cm, vel, parar)
    return _andar("andar", _alvo, cm, vel, parar, "livre")


@_cronometrado("andar_no_rumo")
def andar_no_rumo(cm, rumo, vel=NORMAL, parar=True):
    """Anda `cm` centímetros no rumo ABSOLUTO `rumo` (negativo = de ré, com a
    frente apontando para `rumo`). Parado, vira para o rumo antes de sair;
    emendado num movimento com parar=False, muda o rumo em arco andando.
    """
    if vel == MAXIMO:
        vel = config.VEL_FORCA
    _conferir_reta("andar_no_rumo", cm, vel, parar)
    _numero("andar_no_rumo", "rumo", rumo)
    return _andar("andar_no_rumo", _rumo_db("andar_no_rumo", rumo), cm, vel, parar, "livre")


@_cronometrado("andar_com_forca")
def andar_com_forca(cm=None, rumo=None, forca=100, ms=config.FORCA_TRAVOU_MS, segundos=None):
    """Anda `cm` centímetros o mais forte e rápido possível (config.VEL_FORCA,
    ACEL_FORCA), com `forca`% do torque. Para empurrar peso ou cruzar a mesa.
    `rumo` = rumo absoluto; sem ele, segue o rumo desejado. Desiste se não
    andar em `ms` milissegundos e devolve False.

    andar_com_forca(segundos=2) empurra por TEMPO (segundos negativo = de
    ré): não desiste se travar, empurra até o tempo acabar. Use cm OU
    segundos, não os dois."""
    global _segura
    if isinstance(forca, bool) or not isinstance(forca, (int, float)) or not 10 <= forca <= 100:
        raise ValueError("andar_com_forca: forca=%r fora de 10 a 100%s" % (forca, _DICA))
    if segundos is not None:
        if cm is not None:
            raise ValueError("andar_com_forca: use cm OU segundos, nao os dois%s" % _DICA)
        _numero("andar_com_forca", "segundos", segundos)
        if segundos == 0:
            return True
        alvo = None if rumo is None else _rumo_db("andar_com_forca", rumo)
        return _andar_tempo(segundos, config.VEL_FORCA, True, alvo, config.ACEL_FORCA, forca)
    if cm is None:
        raise ValueError("andar_com_forca: falta cm (ou segundos=)%s" % _DICA)
    _numero("andar_com_forca", "cm", cm)
    alvo = _alvo if rumo is None else _rumo_db("andar_com_forca", rumo)
    if not _emendado() and (_ref_solta or not (_segura and _perto(alvo, _alvo) == _alvo)):
        if _virar(alvo, NORMAL, rel=_perto(alvo, _alvo) - _alvo) != "ok":
            return _nao_andou("andar_com_forca")
    mm = _inteiro(cm * 10)
    _ajustar(config.VEL_FORCA, config.ACEL_FORCA, None, None)
    db.distance_control.limits(torque=int(_TORQUE_DIST * forca / 100))
    d0 = db.distance()
    try:
        db.straight(mm, then=Stop.HOLD, wait=False)
        _segura = True
        teto = _teto(abs(mm) / float(config.VEL_LENTO) * 1000.0)
        motivo, t, _ = _esperar(teto, progresso=ms, minimo=config.PROGRESSO_MIN_MM,
                                fim=d0 + mm)
    finally:
        db.distance_control.limits(torque=_TORQUE_DIST)
    if motivo != "ok":
        _soltar_rodas()
        _aviso("andar_com_forca parou em %.1f cm (%s)" % ((db.distance() - d0) / 10.0, motivo))
    _atualizar_pose()
    _tele("@R,%s,%.1f,%d,%d,%d,%.1f,%.2f,%d,forca"
          % (_modo, cm, _rumo_txt(_alvo), config.VEL_FORCA, t, (db.distance() - d0) / 10.0,
             _alvo - db.angle(), 1 if motivo == "ok" else 0))
    if motivo != "ok":
        _desvio("andar_com_forca " + motivo)
    return motivo == "ok"


_TRAVAR_MARGEM_MM = 5       # andar_ate_travar: nos últimos 5 mm, parar é chegar


@_cronometrado("andar_ate_travar")
def andar_ate_travar(max_cm, vel=LENTO, ms=250):
    """Anda no rumo desejado até ENCOSTAR em algo, no máximo `max_cm` (negativo
    = de ré). Encostar = as rodas não avançam 3 mm em `ms` milissegundos.
    Devolve True se encostou e False se chegou ao limite sem encostar. Ponha
    o limite pelo menos 1 cm além da parede: nos últimos 5 mm, parar é chegar.
    Encostado, o robô para onde está, sem empurrar. Encoste devagar (LENTO).
    Pode vir emendado num andar(..., RAPIDO, parar=False)."""
    global _segura
    _conferir_reta("andar_ate_travar", max_cm, vel)
    if not _emendado() and not _firmar():
        return _nao_andou("andar_ate_travar")
    mm = _inteiro(max_cm * 10)
    _aplicar_perfil(_modo)
    _ajustar(vel, config.ACEL_RETA, None, None)
    d0 = db.distance()
    db.straight(mm, then=Stop.HOLD, wait=False)
    _segura = True
    motivo, t, _ = _esperar(_teto(abs(mm) / float(vel) * 1000.0), progresso=ms, minimo=3,
                            fim=d0 + mm, margem=_TRAVAR_MARGEM_MM)
    # Encostou = parou antes do limite, seja qual for o motivo do _esperar (o
    # "parado depois do tempo teórico" dá "ok" em qualquer lugar).
    falta = (d0 + mm - db.distance()) * (1 if mm >= 0 else -1)
    travou = motivo == "encostou" or falta > _TRAVAR_MARGEM_MM
    if travou or abs(falta) > config.TOL_RETA_MM:
        # Segura onde está em vez de continuar empurrando até o limite.
        _parar_onde_esta()
    andou = (db.distance() - d0) / 10.0
    if not travou:
        _aviso("andar_ate_travar chegou a %.1f cm sem encostar (%s)" % (andou, motivo))
    _atualizar_pose()
    _tele("@R,%s,%.1f,%d,%d,%d,%.1f,%.2f,%d,travar"
          % (_modo, max_cm, _rumo_txt(_alvo), vel, t, andou, _alvo - db.angle(), 1 if travou else 0))
    return travou


@_cronometrado("girar")
def girar(graus, vel=NORMAL):
    """Gira no lugar `graus` (positivo = horário/direita) a partir do rumo
    desejado. vel: LENTO, NORMAL, RAPIDO, PRECISO, RELAMPAGO ou graus/s.
    NORMAL e RAPIDO usam a velocidade do perfil."""
    global _alvo
    _conferir_giro("girar", graus, vel)
    g = _inteiro(graus)
    if abs(graus - g) > 0.01:
        _aviso("girar: %s arredondado para %d" % (graus, g))
    alvo = _alvo + g
    if _segura:
        motivo = _virar(alvo, vel, rel=g)
    elif abs(alvo - db.angle()) < 180:
        motivo = _virar(alvo, vel)
    elif _firmar():
        motivo = _virar(alvo, vel, rel=g)
    else:
        motivo = "travado"
    if motivo != "ok":
        _alvo = _inteiro(db.angle())        # não deixa o resto do giro pendente
    return motivo == "ok"


def _retinha_centro(nome, cm, depois):
    # Uma das duas retinhas do giro no centro. Uma reta curta que encosta dá
    # "ok" parada antes da vigia de travar, então confere o quanto andou.
    d0 = db.distance()
    if not _andar(nome, _alvo, cm, config.GIRO_CENTRO_VEL, True, "centro"):
        return False
    falta = cm - (db.distance() - d0) / 10.0
    if abs(falta) > config.GIRO_CENTRO_TOL:
        _parar_onde_esta()
        _aviso("%s: a retinha do centro parou a %.1f cm do fim (encostou?)%s"
               % (nome, falta, depois))
        return False
    return True


def _virar_no_centro(alvo, vel, d):
    # O DriveBase só gira no meio do eixo das rodas, e o eixo só anda para a
    # frente e para trás: não há giro contínuo em torno de outro ponto. Então
    # leva o eixo até o ponto (d cm à frente), gira no lugar e recua d no rumo
    # novo, e o ponto termina onde estava. A volta é o d nominal, não o
    # medido: se a ida parou uns mm antes, o ponto erra esses mm (com o medido,
    # erraria até o dobro num giro de 180). Retinha encostada ou giro que
    # falhou: para ali e devolve False.
    if not _retinha_centro("virar_para", d, ": nao girou"):
        return False
    if _virar(alvo, vel, rel=_perto(alvo, _alvo) - _alvo) != "ok":
        return False
    return _retinha_centro("virar_para", -d, "")


def _virar_sem_re(alvo, vel):
    # Giro SEM RÉ. No giro no lugar a roda de dentro recua (bitola/2 por
    # radiano: ~4,5 cm em 40 graus com bitola 130). Aqui o giro é um ARCO para
    # a frente em torno da roda de dentro: raio = meia bitola + folga, então a
    # roda de dentro quase não sai do lugar (anda a folga) e só a de fora
    # avança. O meio do eixo AVANÇA raio x radianos.
    global _alvo, _segura, _passando
    _passando = False
    perfil, taxa, acel = _perfil_vel(vel)
    _aplicar_perfil(perfil)
    a0 = db.angle()
    exato = True
    if _segura:
        g = _perto(alvo, _alvo) - _alvo
        alvo = _alvo + g
    else:
        # Rodas soltas: firmar antes seria um giro no lugar (com ré). O arco
        # sai do rumo MEDIDO, e o grau inteiro mais perto do giro deixa até
        # meio grau de resto, que o próximo movimento firma.
        alvo = _perto(alvo, a0)
        g = _inteiro(alvo - a0)
        exato = abs(alvo - a0 - g) < 0.05
    if g == 0:
        _alvo = alvo
        return True
    raio = _inteiro(config.BITOLA_MM / 2.0 + config.GIRO_SEM_RE_FOLGA_MM)
    # A velocidade do arco é a do GIRO (graus/s do perfil), convertida para os
    # mm/s do meio do eixo.
    _ajustar(max(config.VEL_MIN, taxa * raio * pi / 180.0), config.ACEL_RETA, taxa, acel)
    d0 = db.distance()
    db.curve(raio, g, then=Stop.HOLD, wait=False)
    _alvo = alvo
    _segura = True
    comp = raio * abs(g) * pi / 180.0
    teto = _teto(abs(g) / float(taxa) * 1000.0 + taxa * 1000.0 / acel)
    motivo, ms, _ = _esperar(teto, progresso=config.STALL_ABORTA_MS,
                             minimo=config.PROGRESSO_MIN_MM, fim=d0 + comp)
    if motivo == "encostou":
        _soltar_rodas()
    elif motivo == "ok" and not exato:
        _segura = False
    erro = alvo - db.angle()
    _atualizar_pose()
    _tele("@G,%s,%d,%.1f,%d,%.2f,%.2f,%d"
          % (perfil, _rumo_txt(alvo), alvo - a0, ms, erro, 0.0, 1 if motivo == "ok" else 0))
    if perfil != _modo:
        _aplicar_perfil(_modo)
    if motivo != "ok":
        _aviso("giro sem re para %d: %s, erro %.1f" % (_rumo_txt(alvo), motivo, erro))
        _desvio("giro sem re " + motivo)
    return motivo == "ok"


@_cronometrado("virar_para")
def virar_para(rumo, vel=NORMAL, centro=False, sem_re=False):
    """Gira até o rumo ABSOLUTO `rumo` pelo caminho mais curto e SEGURA.

    vel: LENTO, NORMAL, RAPIDO ou graus/s no perfil da saída; PRECISO ou
    RELAMPAGO escolhem o perfil só deste giro: virar_para(90, RELAMPAGO).
    centro=True gira em torno do CENTRO DO ROBÔ, e não do eixo das rodas: anda
    config.GIRO_CENTRO_CM, gira e volta o mesmo tanto no rumo novo. O centro
    termina onde estava (a frente avança antes de girar). Um número em cm no
    lugar de True escolhe outro ponto: + à frente do eixo, - atrás.
    sem_re=True gira SEM NENHUMA RODA ANDAR PARA TRÁS: em vez de girar no
    lugar (a roda de dentro recua), faz um arco para a frente em torno da roda
    de dentro. O robô AVANÇA: para cair no mesmo caminho do giro no lugar,
    tire (BITOLA_MM/2 + GIRO_SEM_RE_FOLGA_MM) x tan(giro/2) da reta de antes e
    da reta de depois (2,5 cm de cada num giro de 40 graus). Não combina com
    centro= (que volta de ré).
    """
    _conferir_giro("virar_para", rumo, vel)
    alvo = _rumo_db("virar_para", rumo)
    if sem_re:
        if centro is not False and centro is not None:
            raise ValueError("virar_para: sem_re=True nao combina com centro= (o giro"
                             " no centro volta de re)%s" % _DICA)
        return _virar_sem_re(alvo, vel)
    d = _centro_cm("virar_para", centro)
    rel = _perto(alvo, _alvo) - _alvo
    if d and rel:
        return _virar_no_centro(alvo, vel, d)
    if _segura:
        if rel == 0 and abs(_alvo - db.angle()) <= config.POUSO_TOL:
            return True
        return _virar(alvo, vel, rel=rel) == "ok"
    return _virar(alvo, vel) == "ok"


@_cronometrado("virar_ate_travar")
def virar_ate_travar(rumo, vel=LENTO, ms=250, centro=False):
    """Gira rumo ao rumo ABSOLUTO `rumo`, mas para antes se o robô TRAVAR.

    Travar = o rumo não muda 1 grau em `ms` milissegundos (o anexo ou o robô
    encostou em algo). O rumo onde parou vira o rumo desejado. Devolve True se
    travou. centro=True gira em torno do centro do robô, como no virar_para:
    anda GIRO_CENTRO_CM, gira até travar e volta o mesmo tanto no rumo onde
    parou."""
    global _alvo
    _conferir_giro("virar_ate_travar", rumo, vel)
    alvo = _rumo_db("virar_ate_travar", rumo)
    d = _centro_cm("virar_ate_travar", centro)
    if d and _perto(alvo, _alvo) != _alvo:
        if not _retinha_centro("virar_ate_travar", d, ": nao girou"):
            return False
    else:
        d = 0.0
    rel = _perto(alvo, _alvo) - _alvo if _segura else None
    motivo = _virar(alvo, vel, rel=rel, travar_ms=ms)
    travou = motivo == "encostou"
    if travou:
        _parar_onde_esta()
        _alvo = _inteiro(db.angle())
    if d and (travou or motivo == "ok"):
        _retinha_centro("virar_ate_travar", -d, "")
    return travou


def _esperar_passo(cron, ms):
    # Um passo da sacudida acaba quando chega, quando trava (sacudir encostado
    # é o uso normal) ou quando o tempo total acaba. Sempre ao menos uma volta.
    passo = StopWatch()
    while True:
        _checar()
        wait(config.PERIODO_MS)
        if db.done() or db.stalled() or cron.time() >= ms:
            return
        if passo.time() > 150:
            st = db.state()
            if abs(st[1]) < 5 and abs(st[3]) < 2:
                return


@_cronometrado("sacudir")
def sacudir(ms, cm=config.SACUDIR_CM, graus=config.SACUDIR_GRAUS):
    """Sacode o robô por `ms` milissegundos: vai e volta `cm` para a frente e
    para trás e vira `graus` para cada lado, em torno do ponto e do rumo onde
    começou. No fim, volta para eles. Para assentar uma peça ou soltar um
    anexo enroscado. Anexos com esperar=False continuam se mexendo."""
    global _segura
    if not _firmar():
        return _nao_andou("sacudir")
    centro = _alvo
    d0 = db.distance()
    passos = []
    if cm:
        mm = abs(cm) * 10.0
        passos += [(True, mm), (True, -mm), (True, 0.0)]
    if graus:
        g = _inteiro(abs(graus))
        passos += [(False, g), (False, -g), (False, 0)]
    if not passos:
        return True
    _aplicar_perfil(_modo)
    _ajustar(config.VEL_NORMAL, config.SACUDIR_ACEL_RETA, None, config.SACUDIR_ACEL_GIRO)
    cron = StopWatch()
    k = 0
    while cron.time() < ms:
        reta, alvo = passos[k % len(passos)]
        k += 1
        if reta:
            db.straight(_inteiro(d0 + alvo - db.distance()), wait=False)
        else:
            db.turn(centro + alvo, wait=False, absolute=True)
        _esperar_passo(cron, ms)
    # Volta ao centro: primeiro o rumo, depois a distância.
    _ajustar(None, config.ACEL_RETA, None, _perfis[_modo][8])
    _segura = False
    if _virar(centro, NORMAL) != "ok":
        return False
    volta = _inteiro(d0 - db.distance())
    if abs(volta) > 1:
        db.straight(volta, wait=False)
        motivo, _, _ = _esperar(_teto(abs(volta) / float(config.VEL_NORMAL) * 1000.0))
        return motivo == "ok"
    return True


@_cronometrado("curva")
def curva(raio_cm, graus, vel=NORMAL, parar=True):
    """Anda em arco de raio `raio_cm` (negativo = de ré), mudando o rumo em
    `graus` (+ = horário). parar=False emenda no próximo movimento sem frear:
    andar/curva/andar com parar=False vira um caminho contínuo."""
    global _alvo, _segura, _passando, _ref_solta
    _conferir_reta("curva", raio_cm, vel, parar)
    _numero("curva", "graus", graus)
    g = _inteiro(graus)
    if abs(graus - g) > 0.01:
        _aviso("curva: %s graus arredondado para %d" % (graus, g))
    final = _alvo + g
    if _emendado():
        if _ref_solta:
            # Emendada depois de outra curva: gira o que FALTA até o rumo final.
            g = final - _inteiro(db.angle())
    elif not _firmar():
        return _nao_andou("curva")
    r = _inteiro(raio_cm * 10)
    perfil = _perfis[_modo]
    _aplicar_perfil(_modo)
    _ajustar(vel, config.ACEL_RETA, perfil[7], perfil[8])
    then = Stop.HOLD if parar else Stop.NONE
    d0 = db.distance()
    # curve(raio, ângulo) do firmware: raio negativo anda de ré e inverte o
    # sentido do ângulo. Aqui `graus` é sempre quanto o rumo muda.
    if r < 0:
        db.curve(r, -g, then=then, wait=False)
    else:
        db.curve(r, g, then=then, wait=False)
    _alvo = final
    _segura = True
    comp = abs(r) * abs(g) * pi / 180.0
    teto = _teto(comp / float(vel) * 1000.0 + abs(g) * 1000.0 / perfil[7])
    fim = d0 + (comp if r >= 0 else -comp)
    # Sem a vigia de derrapagem: ela solta as rodas, e num arco o robô segue
    # RETO enquanto isso (09/12: a Coleta 1 andou 24 cm num arco de 17 e a M5
    # passou 4 cm na M7). Arco que derrapa se resolve com vel menor na saída.
    motivo, ms, _ = _esperar(teto, progresso=config.STALL_ABORTA_MS,
                             minimo=config.PROGRESSO_MIN_MM, fim=fim,
                             passa=0 if parar else (1 if r >= 0 else -1),
                             passa_rumo=None if parar else (final, 1 if g >= 0 else -1))
    if not parar:
        _ref_solta = True
    if motivo == "encostou":
        _soltar_rodas()
    if motivo != "ok":
        _alvo = _inteiro(db.angle())        # curva abortada: não tenta completar
        _aviso("curva: %s" % motivo)
    _atualizar_pose()
    _tele("@R,%s,%.1f,%d,%d,%d,%.1f,%.2f,%d,curva"
          % (_modo, comp / 10.0, _rumo_txt(_alvo), vel, ms, (db.distance() - d0) / 10.0,
             _alvo - db.angle(), 1 if motivo == "ok" else 0))
    _passando = not parar and motivo == "ok"
    if motivo != "ok":
        _desvio("curva " + motivo)
    if parar and motivo == "ok" and not _cravar():
        return False
    return motivo == "ok"


@_cronometrado("ir_para")
def ir_para(x, y, vel=NORMAL, de_re=False, arco=False):
    """Vira para o ponto (x, y) em cm e anda até ele (pela odometria). O rumo
    do giro é arredondado para o grau inteiro.

    arco=True: em vez de girar parado e andar, vai num ARCO só, que sai no
    rumo em que o robô está e passa pelo ponto (de_re=True: o arco é de ré).
    O robô chega no ponto, mas em outro rumo (o que o arco der)."""
    _atualizar_pose()
    dx = x - _x
    dy = y - _y
    dist = sqrt(dx * dx + dy * dy)
    if dist < 0.5:
        return True
    if arco:
        # No referencial do robô: a = quanto o ponto está à frente, b = à
        # direita. O círculo tangente ao rumo que passa pelo ponto tem raio
        # (a² + b²) / 2|b| e gira 2·atan2(|b|, a no sentido em que anda).
        h = (_alvo - _base) * pi / 180.0
        a = dx * cos(h) - dy * sin(h)
        b = -dx * sin(h) - dy * cos(h)
        if de_re:
            a = -a
        if abs(b) < 0.3:
            if a > 0:
                return _andar("ir_para", _alvo, -dist if de_re else dist, vel, True, "livre")
            _aviso("ir_para(arco): ponto atras, vai girando")
        else:
            raio = dist * dist / (2.0 * abs(b))
            g = 2.0 * atan2(abs(b), a) * 180.0 / pi
            if (b < 0) != bool(de_re):
                g = -g
            return curva(-raio if de_re else raio, _inteiro(g), vel)
    rumo = -atan2(dy, dx) * 180.0 / pi
    if de_re:
        rumo += 180.0
        dist = -dist
    alvo = _inteiro(rumo) + _base
    if _segura:
        ok = _virar(alvo, vel, rel=_perto(alvo, _alvo) - _alvo) == "ok"
    else:
        ok = _virar(alvo, vel) == "ok"
    return _andar("ir_para", _alvo, dist, vel, True, "livre") and ok


@_cronometrado("voltar_base")
def voltar_base(vel=RAPIDO, de_re=False, arco=False):
    """Volta ao ponto de partida da saída (x=0, y=0). arco=True: num arco
    só, sem girar parado (ver ir_para)."""
    return ir_para(0, 0, vel, de_re, arco)


def parar_tudo(segurar_anexos=False):
    """Para tração e anexos e SOLTA as rodas (não levanta exceção).
    segurar_anexos=True: os anexos seguram onde estão (hold) em vez de ficarem
    soltos; o menu usa no fim de cada saída para um braço erguido não cair."""
    _soltar_rodas()
    for a in _anexos:
        if a.motor is not None:
            if segurar_anexos and not a.solto:
                a.motor.hold()
            else:
                a.motor.stop()
        # Um anexo solto (soltar_anexo) fica marcado para segurar: o
        # zerar_anexos da próxima saída o trava onde a equipe deixou.
        a.segurando = segurar_anexos
        if segurar_anexos:
            a.solto = False
        a.tarefa = None


def modo_giro(perfil=PRECISO):
    """Perfil dos giros daqui em diante: PRECISO (padrão) ou RELAMPAGO.
    Vale só para a saída em curso: no fim dela o menu volta ao PRECISO."""
    global _modo
    if perfil != PRECISO and perfil != RELAMPAGO:
        raise ValueError("modo_giro: use PRECISO ou RELAMPAGO, veio %r" % (perfil,))
    _modo = perfil
    _aplicar_perfil(perfil)


def desvios():
    """Quantos sinais de desvio de rota desde a largada: movimento que travou,
    bateu ou estourou o tempo, reta que parou antes do fim (config.DESVIO_CM)
    e reta com parar=False que teve o rumo empurrado (config.DESVIO_RUMO).
    Cada um sai no log como `@W,desvio ...`. Compare antes e depois de um
    trecho: `n = desvios()` ... `if desvios() != n:`. Uma batida pode dar mais
    de um sinal."""
    return _desvios


def exigir_rota(ligado=True):
    """Ligado, o próximo desvio de rota (ver desvios()) PARA o robô e levanta
    Desvio. A saída pode capturar (`try: ... except Desvio:`) e fazer a
    própria volta; sem capturar, a saída acaba ali e o menu não avança. Depois
    de capturar, comece por um movimento de rumo absoluto (virar_para,
    andar_no_rumo): as rodas estão soltas e a posição vale só até a batida.
    Vale só para a saída em curso."""
    global _exigir
    _exigir = bool(ligado)


_giro_desligado = None      # (rumo, heading do IMU) no instante em que desligou


def usar_giroscopio(ligado=True):
    """Liga ou desliga o giroscópio no rumo do robô daqui em diante.

    Desligado, o rumo vem só das rodas. Vale só para a saída em curso: no fim
    dela o menu religa. Religando, o rumo volta a ser o do giroscópio, que
    continuou medindo o tempo todo."""
    global _giro_desligado, _segura
    if (not ligado) == (_giro_desligado is not None):
        return
    d = db.distance()
    if ligado:
        a0, h0 = _giro_desligado
        a = a0 + hub.imu.heading() - h0
        _giro_desligado = None
        db.use_gyro(True)
    else:
        a = db.angle()
        _giro_desligado = (a, hub.imu.heading())
        db.use_gyro(False)
    # O firmware só aceita ângulo inteiro: cada troca perde até 0,5 grau.
    db.reset(distance=d, angle=_inteiro(a))
    _segura = False
    _atualizar_pose()


def _parar_na_referencia():
    # Fim de um laço de db.drive: segura onde a referência estava. O rumo
    # segurado pode ter fração: firma depois.
    global _segura
    db.hold()
    _segura = False


# ===================================================================================
# POSIÇÃO E RUMO
# ===================================================================================
def _mesa_valida():
    return _mesa is not None and _mesa.time() < config.LARGADA_REF_MAX_S * 1000


def rumo_mesa():
    """Rumo do robô na MESA (graus, -180 a 180): 0 = a direção fixada na 1ª
    saída ou na rotina Z. None se ainda não há referência."""
    if _mesa is None:
        return None
    return _norm180(db.angle())


def desvio_largada(nominal=None):
    """(desvio, nominal) do robô parado na base: quanto ele está torto em
    relação à direção nominal da saída (graus). `nominal` None = o múltiplo de
    config.LARGADA_PASSO mais perto. None se não há referência da mesa válida."""
    if not _mesa_valida():
        return None
    h = db.angle()
    if nominal is None:
        n = _inteiro(h / config.LARGADA_PASSO) * config.LARGADA_PASSO
    else:
        n = _inteiro(nominal)
    return _norm180(h - n), n


def definir_mesa(nominal=0):
    """O robô parado aponta EXATAMENTE para a direção `nominal` da mesa (ex.: no
    gabarito). A partir daqui as largadas são medidas contra isso."""
    global _mesa, _base, _alvo, _segura
    n = _inteiro(nominal)
    db.reset(distance=db.distance(), angle=n)
    _mesa = StopWatch()
    _base = n
    _alvo = n
    _segura = False


def _zerar_pose():
    global _x, _y, _dist_ant
    _x = 0.0
    _y = 0.0
    _dist_ant = db.distance()


def zerar_rumo():
    """O rumo atual vira 0 (ao grau inteiro) e a posição volta a (0, 0). O
    rumo da mesa continua valendo. No começo de uma saída isto DESCARTA a
    compensação do largar(): o menu já chama largar()."""
    global _base, _alvo
    _base = _inteiro(db.angle())
    _alvo = _base
    _zerar_pose()


def largar(nominal=None, esperado=None):
    """Começo de uma saída (o menu chama): rumo 0 = direção da saída e
    posição (0, 0). Devolve True se a referência da mesa foi renovada.

    No gabarito (config.LARGADA_COMPENSADA = False) o robô aponta exatamente
    para a direção nominal (`nominal`, ou o múltiplo de LARGADA_PASSO mais
    perto): a referência da mesa é renovada aqui e o rumo começa em 0.

    `esperado` (graus inteiros, 4º item da saída em saidas.SAIDAS) é o que o
    giroscópio costuma ler nesta largada. Com ele, uma leitura a mais de
    config.LARGADA_CORRIGE do esperado é robô TORTO: o robô gira no lugar até
    o rumo de costume antes de a saída começar. Dentro da faixa nada muda.

    Compensada (a olho), com a referência da mesa válida, o rumo inicial NÃO
    é zero: é o quanto o robô foi solto torto em relação à direção nominal, e
    o 1º movimento corrige. Sem referência (1ª saída), esta largada vira a
    referência.
    """
    global _base, _alvo, _mesa, _sem_cravar, _ref_solta, _desvios, _exigir
    _sem_cravar = False
    _desvios = 0
    _exigir = False
    # Uma emenda com curva interrompida na saída anterior não passa para esta.
    _ref_solta = False
    _soltar_rodas()
    r = desvio_largada(nominal)
    if not config.LARGADA_CORRIGE or config.LARGADA_COMPENSADA:
        esperado = None
    # d: quanto a leitura foge do normal desta saída; a: o que o robô corrige.
    d = 0 if r is None else r[0] - (esperado or 0)
    a = 0
    novo = False
    if abs(d) > config.LARGADA_MAX_DESVIO:
        # Torto demais para ser erro de mão: saída diagonal não declarada. Não
        # compensa e não estraga a referência da mesa.
        _base = _inteiro(db.angle())
        print("AVISO: largada %.1f graus fora de %d: sem compensar" % (d, r[1] + (esperado or 0)))
    elif r is not None and config.LARGADA_COMPENSADA:
        # O nominal na volta em que o robô está (depois de voltas inteiras o
        # db.angle() pode estar em 360, 720...).
        _base = _perto(r[1], db.angle())
        print("Largada: %+.1f graus da direcao %d (o 1o movimento corrige)" % (r[0], r[1]))
    else:
        novo = True
        if r is not None:
            n = r[1]
            if esperado is not None and abs(d) > config.LARGADA_CORRIGE:
                a = _inteiro(d)
            print("Largada no gabarito: direcao %d (o giroscopio via %+.1f)%s"
                  % (n, r[0], " CORRIGE %+d" % a if a else ""))
        elif _mesa is not None and nominal is None:
            # referência velha: ainda serve para saber a direção nominal
            n = _inteiro(db.angle() / config.LARGADA_PASSO) * config.LARGADA_PASSO
            print("Largada: referencia da mesa renovada (direcao %d)" % n)
        else:
            n = 0 if nominal is None else _inteiro(nominal)
            print("Largada: referencia da mesa fixada (direcao %d)" % n)
        # a != 0: o robô está `a` graus fora do lugar de costume e sabe disso.
        db.reset(distance=db.distance(), angle=n + a)
        _mesa = StopWatch()
        _base = n
    _alvo = _base
    _zerar_pose()
    if a:
        virar_para(0)
    return novo


def zerar_posicao():
    """Só a posição volta a (0, 0); o rumo continua."""
    definir_posicao(0, 0)


def definir_posicao(x, y):
    """Corrige a posição estimada (ex.: depois de alinhar numa linha conhecida)."""
    global _x, _y
    _atualizar_pose()
    _x = float(x)
    _y = float(y)


def posicao():
    """(x, y, rumo) estimados: cm, cm e graus (-180 a 180)."""
    _atualizar_pose()
    return _x, _y, _norm180(db.angle() - _base)


def rumo():
    """Rumo atual medido pelo giroscópio, no referencial da saída: graus de
    -180 a 180 (virar_para(0) depois de duas voltas mostra 0, não 720)."""
    return _norm180(db.angle() - _base)


def odometro():
    """Centímetros percorridos pelas rodas (ré desconta). Use a diferença entre
    duas leituras para saber quanto um movimento andou."""
    return db.distance() / 10.0


# ===================================================================================
# ANEXOS (declarados em config.ANEXOS, chamados pelo nome)
# ===================================================================================
# Todo movimento de anexo vira uma TAREFA vigiada por _vigiar_anexos(), que roda
# em todo laço da linguagem. Por isso um anexo lançado com esperar=False
# continua se mexendo (e para sozinho se travar ou estourar o tempo) enquanto
# o robô anda, gira, segue linha, sacode ou espera.
_ALVO = 0           # run_target: acaba quando o motor chega
_TRAVAR = 1         # dc até parar: acaba quando o motor trava
_TEMPO = 2          # run por tempo: acaba quando o tempo acaba (travar não para)


def _pegar_anexo(qual):
    for a in _anexos:
        if a.nome == qual:
            if a.motor is None:
                raise ValueError("anexo '%s' nao esta conectado (porta %s)" % (qual, _letra(a.porta)))
            return a
    raise ValueError("anexo deve ser um de %s, veio %r" % ([a.nome for a in _anexos], qual))


def _aplicar_forca(a, forca):
    f = _clamp(forca, 10, 100)
    if f == a.forca:
        return
    torque = int(a.torque_max * f / 100)
    try:
        a.motor.control.limits(torque=torque)
    except Exception:
        # Firmware que não deixa mudar o limite com o controle ativo.
        a.motor.stop()
        a.motor.control.limits(torque=torque)
    a.forca = f


def _lancar(a, modo, teto_ms, acao, zerar=False, sentido=1):
    # zerar: no _TRAVAR, refaz o zero no batente; no _TEMPO, é o ate_travar.
    a.tarefa = [modo, StopWatch(), teto_ms, None, zerar, sentido, acao]
    a.resultado = True


def _encerrar(a, ok):
    tarefa = a.tarefa
    a.tarefa = None
    a.resultado = ok
    _tele("@A,%s,%s,%d,%d" % (a.nome, tarefa[6], tarefa[1].time(), 1 if ok else 0))


def _vigiar_anexos():
    for a in _anexos:
        tarefa = a.tarefa
        if tarefa is None:
            continue
        m = a.motor
        t = tarefa[1].time()
        if tarefa[0] == _ALVO:
            if m.done():
                _encerrar(a, True)
            elif t > tarefa[2]:
                m.stop()
                _aviso("anexo %s estourou o teto de %d ms (em %d graus)" % (a.nome, tarefa[2], m.angle()))
                _encerrar(a, False)
            elif m.stalled() or (t > config.ANEXO_ARRANQUE_MS and tarefa[7] > 3 * config.ANEXO_PARADO_VEL
                                 and abs(m.speed()) < config.ANEXO_PARADO_VEL):
                # Parado antes do alvo: o stalled() do firmware sozinho levava
                # 1,2 a 2,5 s (anexo2 parado em 145 de 160, 07/12).
                if tarefa[3] is None:
                    tarefa[3] = t
                elif t - tarefa[3] > config.ANEXO_PRESO_MS:
                    m.hold()
                    if abs(m.angle() - tarefa[8]) <= config.ANEXO_PERTO:
                        _encerrar(a, True)
                    else:
                        _aviso("anexo %s travado em %d graus" % (a.nome, m.angle()))
                        _encerrar(a, False)
            else:
                tarefa[3] = None
        elif tarefa[0] == _TEMPO:
            if t >= tarefa[2]:
                m.hold()
                _encerrar(a, True)
            elif tarefa[4] and t >= config.ANEXO_ARRANQUE_MS:
                # ate_travar=True: o tempo vira teto, e bater no fim de curso
                # (parado por ANEXO_PARADO_MS) encerra antes, sem tempo morto.
                if abs(m.speed()) < config.ANEXO_PARADO_VEL:
                    if tarefa[3] is None:
                        tarefa[3] = t
                    elif t - tarefa[3] > config.ANEXO_PARADO_MS:
                        m.hold()
                        _encerrar(a, True)
                else:
                    tarefa[3] = None
        else:
            # Empurra com duty fixo até o motor parar (fim de curso / objeto
            # preso) e então segura. run_until_stalled não serve: não tem teto.
            if t > tarefa[2]:
                m.hold()
                _aviso("anexo %s nao travou em %d ms (em %d graus)" % (a.nome, tarefa[2], m.angle()))
                _encerrar(a, False)
            elif t < config.ANEXO_ARRANQUE_MS:
                pass                            # deixa o motor arrancar
            elif abs(m.speed()) < config.ANEXO_PARADO_VEL:
                if tarefa[3] is None:
                    tarefa[3] = t
                elif t - tarefa[3] > config.ANEXO_PARADO_MS:
                    if tarefa[4]:
                        ang = m.angle()
                        if abs(ang) > config.ANEXO_RECOLHER_AVISO:
                            _aviso("anexo %s recolhido com o batente em %d graus "
                                   "(dente pulou?), zero refeito" % (a.nome, ang))
                        m.reset_angle(0)
                    m.hold()
                    _encerrar(a, True)
            else:
                tarefa[3] = None


def _aguardar(a):
    while a.tarefa is not None:
        _checar()
        wait(config.PERIODO_MS)
    return a.resultado


def _anexo_para(a, angulo, vel, esperar, forca, acao):
    if vel == MAXIMO:
        vel = a.motor.control.limits()[0]
        forca = 100
    _numero(acao, "vel", vel)
    _aplicar_forca(a, forca)
    teto = _teto(abs(angulo - a.motor.angle()) / max(1.0, abs(vel)) * 1000)
    a.motor.run_target(abs(vel), angulo, then=Stop.HOLD, wait=False)
    _lancar(a, _ALVO, teto, acao)
    a.tarefa.append(abs(vel))       # [7]: abaixo de 3x ANEXO_PARADO_VEL, só o stalled()
    a.tarefa.append(angulo)         # [8]
    return _aguardar(a) if esperar else True


def _anexo_travar(a, sentido, forca, teto_ms, esperar, zerar, acao):
    _aplicar_forca(a, 100)      # o hold depois de travar segura com tudo
    a.motor.dc(sentido * _clamp(forca, 10, 100))
    _lancar(a, _TRAVAR, teto_ms, acao, zerar, sentido)
    return _aguardar(a) if esperar else True


@_cronometrado("anexo")
def anexo(qual, graus=None, vel=config.VEL_ANEXO, esperar=True, segundos=None, forca=100,
          ate_travar=False):
    """Gira o anexo `qual` (nome em config.ANEXOS) `graus` relativos ao ângulo
    MEDIDO agora. esperar=False: devolve na hora e o anexo se mexe enquanto o
    robô anda (vigiado: para sozinho se travar).

    anexo(qual, segundos=2) gira por TEMPO em vez de graus: `vel` graus/s
    durante 2 s (segundos negativo = ao contrário) e segura. Não para se
    travar. forca = % do torque. Use graus OU segundos, não os dois.
    ate_travar=True (só com segundos): o tempo vira TETO; se o anexo bater no
    fim de curso antes, o movimento acaba ali (e segura), sem tempo morto.
    vel=MAXIMO: velocidade e força máximas do motor (ignora forca)."""
    a = _pegar_anexo(qual)
    if isinstance(forca, bool) or not isinstance(forca, (int, float)) or not 10 <= forca <= 100:
        raise ValueError("anexo: forca=%r fora de 10 a 100%s" % (forca, _DICA))
    if segundos is not None:
        if graus is not None:
            raise ValueError("anexo: use graus OU segundos, nao os dois%s" % _DICA)
        _numero("anexo", "segundos", segundos)
        if segundos == 0:
            return True
        if vel == MAXIMO:
            # Tudo: duty 100% (velocidade e torque máximos do motor).
            _aplicar_forca(a, 100)
            a.motor.dc(100 if segundos > 0 else -100)
        else:
            _numero("anexo", "vel", vel)
            _aplicar_forca(a, forca)
            a.motor.run(abs(vel) if segundos > 0 else -abs(vel))
        _lancar(a, _TEMPO, int(abs(segundos) * 1000), "tempo", zerar=bool(ate_travar))
        return _aguardar(a) if esperar else True
    if graus is None:
        raise ValueError("anexo: falta graus (ou segundos=)%s" % _DICA)
    if ate_travar:
        raise ValueError("anexo: ate_travar so vale com segundos=%s" % _DICA)
    _numero("anexo", "graus", graus)
    return _anexo_para(a, a.motor.angle() + graus, vel, esperar, forca, "graus")


@_cronometrado("anexo_ir_para")
def anexo_ir_para(qual, angulo, vel=config.VEL_ANEXO, esperar=True):
    """Leva o anexo ao ângulo ABSOLUTO `angulo` (0 = onde foi zerado)."""
    a = _pegar_anexo(qual)
    _numero("anexo_ir_para", "angulo", angulo)
    return _anexo_para(a, angulo, vel, esperar, 100, "ir_para")


@_cronometrado("anexo_cm")
def anexo_cm(qual, cm, vel=config.VEL_ANEXO, forca=100, esperar=True):
    """Anexo LINEAR (elevador, cremalheira): leva à posição ABSOLUTA `cm`
    (0 = onde foi zerado, máximo = curso do config.ANEXOS). forca = % do
    torque, que vale também para SEGURAR depois."""
    a = _pegar_anexo(qual)
    _numero("anexo_cm", "cm", cm)
    if a.tipo != "linear" or not a.graus_cm:
        raise ValueError("anexo_cm: '%s' nao e linear (tipo e graus_por_cm em config.ANEXOS)" % qual)
    alvo = _clamp(cm, 0.0, a.curso) if a.curso else cm
    if abs(alvo - cm) > 0.05:
        _aviso("anexo_cm: %s %.1f cm fora do curso (0 a %.1f), vai a %.1f" % (qual, cm, a.curso, alvo))
    return _anexo_para(a, alvo * a.graus_cm, vel, esperar, forca, "cm")


@_cronometrado("anexo_ate_travar")
def anexo_ate_travar(qual, sentido=HORARIO, forca=50, teto_ms=config.ANEXO_TETO_MS, esperar=True):
    """Gira o anexo até travar (garra fechando, braço no fim de curso) e
    segura. esperar=False: fecha enquanto o robô se mexe."""
    return _anexo_travar(_pegar_anexo(qual), sentido, forca, teto_ms, esperar, False, "travar")


@_cronometrado("anexo_recolher")
def anexo_recolher(qual, sentido=HORARIO, forca=30, teto_ms=config.ANEXO_RECOLHER_TETO_MS,
                   esperar=True):
    """Leva o anexo até o batente (`sentido` = para onde fica o batente) e faz
    dali o ângulo 0. Corrige o 0 depois de forçar o anexo: engrenagem que pula
    dente faz o motor girar sem o braço e o 0 antigo fica errado."""
    return _anexo_travar(_pegar_anexo(qual), sentido, forca, teto_ms, esperar, True, "recolher")


def angulo_anexo(qual):
    """Ângulo atual do anexo (graus de motor, 0 = onde foi zerado)."""
    return _pegar_anexo(qual).motor.angle()


def soltar_anexo(qual):
    """Solta o anexo agora (motor livre) e o deixa solto depois da saída,
    para a equipe ajeitá-lo à mão sem esperar(). A próxima saída o segura
    onde ele estiver (no zerar_anexos da largada)."""
    a = _pegar_anexo(qual)
    a.tarefa = None
    a.motor.stop()
    a.solto = True


def zerar_anexos():
    """A posição atual de todos os anexos vira o ângulo 0 (o menu chama no
    início de cada saída)."""
    for a in _anexos:
        if a.motor is not None:
            a.motor.reset_angle(0)
            a.solto = False
            if a.segurando and a.tarefa is None:
                a.motor.hold()          # o reset pode desfazer o hold: segura de novo


@_cronometrado("esperar_anexos")
def esperar_anexos(teto_ms=5000):
    """Espera os anexos lançados com esperar=False terminarem. Devolve False se
    algum travou, estourou o próprio teto ou passou de `teto_ms` aqui."""
    lancados = [a for a in _anexos if a.tarefa is not None]
    cron = StopWatch()
    while [a for a in lancados if a.tarefa is not None]:
        _checar()
        if cron.time() > teto_ms:
            for a in lancados:
                if a.tarefa is not None:
                    a.motor.hold()
                    _aviso("esperar_anexos: %s nao terminou em %d ms" % (a.nome, teto_ms))
                    _encerrar(a, False)
            break
        wait(config.PERIODO_MS)
    ok = True
    for a in lancados:
        ok = ok and a.resultado
    return ok


# ===================================================================================
# HUB
# ===================================================================================
def bipe(freq=600, ms=100):
    hub.speaker.beep(freq, ms)


def mostrar(valor):
    """Número de -99 a 99 ou um caractere na matriz; texto maior rola."""
    if isinstance(valor, int) and -99 <= valor <= 99:
        hub.display.number(valor)
    elif isinstance(valor, str) and len(valor) == 1:
        hub.display.char(valor)
    else:
        hub.display.text(str(valor), 300, 50)


def luz(c):
    """Cor do botão central: luz(Color.GREEN), luz(Color.RED)..."""
    hub.light.on(c)


_radio = None


def avisar_maker():
    """Avisa o 2º hub (Dispositivo Maker) que os trabalhadores foram entregues.

    Liga o broadcast BLE no canal MAKER_CANAL e segue na hora: o rádio continua
    anunciando sozinho até o programa acabar. Uma falha do rádio só é impressa.
    """
    global _radio
    try:
        if _radio is None:
            from pybricks.messaging import BLERadio
            _radio = BLERadio(broadcast_channel=config.MAKER_CANAL)
        _radio.broadcast(config.MAKER_SINAL)
        print("MAKER aviso enviado (canal %d)" % config.MAKER_CANAL)
    except Exception as e:
        print("MAKER aviso FALHOU: %s" % e)


def _central_ficar(apertado, ms=0):
    # Espera o central ficar nesse estado por ms seguidos, sem abortar.
    cron = StopWatch()
    while True:
        if (Button.CENTER in hub.buttons.pressed()) != apertado:
            cron.reset()
        elif cron.time() >= ms:
            return
        _manter()
        wait(config.PERIODO_MS)


@_cronometrado("esperar")
def esperar(ms=None):
    """esperar(ms): pausa que continua respondendo ao botão de abortar. O robô
    continua SEGURANDO a pose.

    esperar(): gatilho. Segura a saída até um novo toque no botão central, que
    aqui continua em vez de abortar (quem encerra é o botão Bluetooth).
    """
    if ms is None:
        _central_ficar(False)       # o dedo que já estava lá não conta
        _central_ficar(True)
        _central_ficar(False, config.BOTAO_REPIQUE_MS)
        return
    cron = StopWatch()
    while cron.time() < ms:
        _checar()
        wait(config.PERIODO_MS)


def esperar_botao():
    """Espera apertar e soltar a seta ESQUERDA ou DIREITA (o central aborta)."""
    while not (Button.LEFT in hub.buttons.pressed() or
               Button.RIGHT in hub.buttons.pressed()):
        _checar()
        wait(config.PERIODO_MS)
    while hub.buttons.pressed():
        wait(config.PERIODO_MS)


def iniciar_partida():
    """Começa o cronômetro de 120 s (o menu chama na primeira saída)."""
    global _cron_partida
    _cron_partida = StopWatch()


def zerar_partida():
    """Zera o cronômetro: a próxima saída começa uma partida nova (item N do
    menu). A referência da mesa continua valendo."""
    global _cron_partida
    _cron_partida = None


def tempo_partida():
    """Segundos desde o início da partida (0 se ainda não começou)."""
    if _cron_partida is None:
        return 0.0
    return _cron_partida.time() / 1000.0


def tempo_restante():
    """Segundos que faltam para os 120 s."""
    return config.PARTIDA_S - tempo_partida()


def _estado_imu():
    # (calibração 3D feita, rotina G feita). Valores de fábrica do pbio:
    # escala 360 nos três eixos e heading_correction 360.
    try:
        s = hub.imu.settings()
        esc = s[3]
        return (not (esc[0] == 360.0 and esc[1] == 360.0 and esc[2] == 360.0),
                s[-1] != 360.0)
    except Exception:
        return True, True


_aplicar_perfil(PRECISO)
