"""Dublê do hub/tbr.py (v3) para rodar missões no PC.

Mesma API pública do tbr.py (o teste testes/teste_api.py garante), sem
hardware: cada comando confere os argumentos como o hub, registra o passo,
avança a posição estimada e soma um tempo estimado. Serve para achar erro de
digitação, nome errado e argumento impossível antes de ir ao robô, e para ter
uma ideia do tempo de cada saída contra os 120 s.

Como no hub, os rumos são GRAUS INTEIROS (89.7 vira 90) e o robô "emendado"
(parar=False) muda de rumo em arco andando, sem girar no lugar.

Os tempos são ESTIMATIVAS grosseiras (velocidade + rampa de aceleração). O que
depende da mesa (achar uma linha) usa o máximo pedido.
"""

import math

from ferramentas.hubconfig import constantes

_C = constantes()

LENTO = _C["VEL_LENTO"]
NORMAL = _C["VEL_NORMAL"]
RAPIDO = _C["VEL_RAPIDO"]
MAXIMO = "maximo"
PRECISO = "preciso"
RELAMPAGO = "relampago"
PRETO = "preto"
BRANCO = "branco"
VERDE = "verde"
BORDA = "borda"
DIR = "dir"
ESQ = "esq"
QUALQUER = "qualquer"
HORARIO = 1
ANTI_HORARIO = -1

# Tempo fixo de assentamento de cada manobra (pouso do giro, freio), em s.
_ASSENTA_S = 0.12
_DICA = " (vírgula em vez de ponto, ou argumentos trocados?)"
_PERFIS = {PRECISO: tuple(_C["PERFIL_PRECISO"]), RELAMPAGO: tuple(_C["PERFIL_RELAMPAGO"])}
_SENSORES = [s[0] for s in _C["SENSORES"]]
_ANEXOS = {a[0]: a for a in _C["ANEXOS"]}


class SaidaAbortada(Exception):
    pass


class _Qualquer:
    """Aceita qualquer atributo/chamada: substitui hub, db e Color."""

    def __init__(self, nome):
        self._nome = nome

    def __getattr__(self, attr):
        return _Qualquer("%s.%s" % (self._nome, attr))

    def __call__(self, *args, **kwargs):
        return _Qualquer(self._nome + "()")

    def __repr__(self):
        return self._nome


Color = _Qualquer("Color")
hub = _Qualquer("hub")
db = _Qualquer("db")
cal = {"roda": _C["RODA_MM"], "bitola": _C["BITOLA_MM"]}
cal_gravada = []

# --- Estado da simulação ---------------------------------------------------------
_t = 0.0
_x = 0.0
_y = 0.0
_alvo = 0           # rumo desejado, inteiro (como no hub)
_odo = 0.0
_anexos = {}
_modo = PRECISO
_emendado = False   # o último movimento terminou com parar=False
passos = []         # [(t, x, y, rumo, descricao)]


def reiniciar():
    """Zera tudo (o simulador chama antes de cada saída)."""
    global _t, _x, _y, _alvo, _odo, _anexos, _modo, _emendado, passos
    _t = 0.0
    _x = _y = _odo = 0.0
    _alvo = 0
    _anexos = {nome: 0.0 for nome in _ANEXOS}
    _modo = PRECISO
    _emendado = False
    passos = []


def tempo():
    return _t


reiniciar()


def _passo(descricao, segundos):
    global _t
    _t += segundos
    passos.append((_t, _x, _y, rumo(), descricao))


def _aviso(texto):
    passos.append((_t, _x, _y, rumo(), "AVISO: " + texto))


# --- Validação (a mesma do hub/tbr.py) -------------------------------------------
def _inteiro(v):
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
    while alvo - ref > 180:
        alvo -= 360
    while alvo - ref <= -180:
        alvo += 360
    return alvo


def _numero(nome, campo, v):
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        raise ValueError("%s: %s=%r não é um número%s" % (nome, campo, v, _DICA))


def _conferir_reta(nome, cm, vel, parar=True):
    # Casos reais: andar_no_rumo(24, 358,5, LENTO) virou vel=5 e parar=150;
    # andar_no_rumo(32, RAPIDO, -21) virou rumo=450 e vel=-21.
    _numero(nome, "cm", cm)
    _numero(nome, "vel", vel)
    if not isinstance(parar, bool):
        raise ValueError("%s: parar=%r não é True/False%s" % (nome, parar, _DICA))
    if vel < 0:
        raise ValueError("%s: vel=%r negativa; a ré vem do sinal de cm%s" % (nome, vel, _DICA))
    if vel < _C["VEL_MIN"]:
        raise ValueError("%s: vel=%r mm/s é baixa demais (mínimo %d)%s"
                         % (nome, vel, _C["VEL_MIN"], _DICA))


def _conferir_giro(nome, rumo_, vel):
    _numero(nome, "rumo", rumo_)
    if vel == PRECISO or vel == RELAMPAGO:
        return
    _numero(nome, "vel", vel)
    if abs(vel) < 10:
        raise ValueError("%s: vel=%r graus/s é baixa demais%s" % (nome, vel, _DICA))


def _rumo_int(nome, r):
    n = _inteiro(r)
    if abs(r - n) > 0.01:
        _aviso("%s: rumo %s arredondado para %d (o firmware só gira graus inteiros)" % (nome, r, n))
    return n


# --- Tempo e geometria -----------------------------------------------------------
def _t_reta(cm, vel):
    vel = abs(vel)
    return abs(cm) * 10.0 / vel + vel / _C["ACEL_RETA"] + _ASSENTA_S


def _taxa_giro(vel):
    if vel == PRECISO or vel == RELAMPAGO:
        p = _PERFIS[vel]
        return p[7], p[8]
    p = _PERFIS[_modo]
    if vel == LENTO:
        return min(_C["GIRO_LENTO"], p[7]), p[8]
    if vel in (NORMAL, RAPIDO):
        return p[7], p[8]
    return abs(vel), p[8]


def _t_giro(graus, vel=NORMAL):
    if abs(graus) < 0.5:
        return 0.0
    taxa, acel = _taxa_giro(vel)
    return abs(graus) / taxa + taxa / acel + _ASSENTA_S


def _arco(cm, giro):
    """Anda `cm` (negativo = de ré) mudando o rumo em `giro` graus num arco de
    curvatura constante (giro 0 = reta). Fórmula fechada: a corda do arco, na
    direção do rumo do meio do caminho."""
    global _x, _y, _alvo, _odo
    _odo += cm
    h0 = math.radians(_alvo)
    th = math.radians(giro)
    if abs(th) < 1e-12:
        corda = cm
    else:
        corda = 2.0 * (cm / th) * math.sin(th / 2.0)
    hm = h0 + th / 2.0
    _x += corda * math.cos(hm)
    _y -= corda * math.sin(hm)
    _alvo = _alvo + giro


def _girar_para(alvo, vel):
    """Gira no lugar até o rumo inteiro `alvo` (já na volta certa). → tempo."""
    global _alvo
    g = alvo - _alvo
    _alvo = alvo
    return _t_giro(g, vel)


# --- Movimento -------------------------------------------------------------------
def _andar(nome, alvo, cm, vel, parar):
    global _emendado
    t = 0.0
    giro = 0
    if _emendado:
        giro = _perto(alvo, _alvo) - _alvo
    else:
        t += _girar_para(_perto(alvo, _alvo), NORMAL)
    _arco(cm, giro)
    t += _t_reta(cm, vel) - (0 if parar else _ASSENTA_S)
    _emendado = not parar
    _passo("%s(%g)" % (nome, cm), t)
    return True


def andar(cm=None, vel=NORMAL, parar=True, segundos=None):
    global _emendado
    if vel == MAXIMO:
        vel = _C["VEL_FORCA"]
    if segundos is not None:
        if cm is not None:
            raise ValueError("andar: use cm OU segundos, nao os dois")
        _conferir_reta("andar", segundos, vel, parar)
        if not _emendado:
            _girar_para(_alvo, NORMAL)
        _arco((vel if segundos >= 0 else -vel) * abs(segundos) / 10.0, 0)
        _emendado = not parar
        _passo("andar(segundos=%g)" % segundos, abs(segundos))
        return True
    if cm is None:
        raise ValueError("andar: falta cm (ou segundos=)")
    _conferir_reta("andar", cm, vel, parar)
    return _andar("andar", _alvo, cm, vel, parar)


def andar_no_rumo(cm, rumo, vel=NORMAL, parar=True):
    if vel == MAXIMO:
        vel = _C["VEL_FORCA"]
    _conferir_reta("andar_no_rumo", cm, vel, parar)
    _numero("andar_no_rumo", "rumo", rumo)
    ok = _andar("andar_no_rumo", _rumo_int("andar_no_rumo", rumo), cm, vel, parar)
    passos[-1] = passos[-1][:4] + ("andar_no_rumo(%g, %g)" % (cm, rumo),)
    return ok


def andar_com_forca(cm=None, rumo=None, forca=100, ms=_C["FORCA_TRAVOU_MS"], segundos=None):
    # Nada resiste aqui: uma reta em VEL_FORCA/ACEL_FORCA.
    global _emendado
    if isinstance(forca, bool) or not isinstance(forca, (int, float)) or not 10 <= forca <= 100:
        raise ValueError("andar_com_forca: forca=%r fora de 10 a 100%s" % (forca, _DICA))
    if segundos is not None:
        if cm is not None:
            raise ValueError("andar_com_forca: use cm OU segundos, nao os dois")
        _numero("andar_com_forca", "segundos", segundos)
        alvo = _alvo if rumo is None else _rumo_int("andar_com_forca", rumo)
        if not _emendado:
            _girar_para(_perto(alvo, _alvo), NORMAL)
        v = _C["VEL_FORCA"]
        _arco((v if segundos >= 0 else -v) * abs(segundos) / 10.0, 0)
        _emendado = False
        _passo("andar_com_forca(segundos=%g)" % segundos, abs(segundos))
        return True
    if cm is None:
        raise ValueError("andar_com_forca: falta cm (ou segundos=)")
    _numero("andar_com_forca", "cm", cm)
    alvo = _alvo if rumo is None else _rumo_int("andar_com_forca", rumo)
    t = 0.0 if _emendado else _girar_para(_perto(alvo, _alvo), NORMAL)
    _arco(cm, 0)
    v = _C["VEL_FORCA"]
    t += abs(cm) * 10.0 / v + v / _C["ACEL_FORCA"] + _ASSENTA_S
    _emendado = False
    _passo("andar_com_forca(%g)" % cm, t)
    return True


def andar_ate_travar(max_cm, vel=LENTO, ms=250):
    # No simulador nada trava: anda o limite inteiro e devolve False.
    _conferir_reta("andar_ate_travar", max_cm, vel)
    _andar("andar_ate_travar", _alvo, max_cm, vel, True)
    return False


def girar(graus, vel=NORMAL):
    global _emendado
    _conferir_giro("girar", graus, vel)
    g = _inteiro(graus)
    if abs(graus - g) > 0.01:
        _aviso("girar: %s arredondado para %d" % (graus, g))
    _emendado = False
    _passo("girar(%g)" % graus, _girar_para(_alvo + g, vel))
    return True


def _centro_cm(nome, centro):
    if centro is False or centro is None:
        return 0.0
    if centro is True:
        if not _C["GIRO_CENTRO_CM"]:
            _aviso("%s: GIRO_CENTRO_CM = 0 no config.py (não medido): girou no eixo"
                   " das rodas" % nome)
        return float(_C["GIRO_CENTRO_CM"])
    _numero(nome, "centro", centro)
    if abs(centro) > 30:
        raise ValueError("%s: centro=%r cm é longe demais do eixo%s" % (nome, centro, _DICA))
    return float(centro)


def virar_para(rumo, vel=NORMAL, centro=False, sem_re=False):
    global _emendado
    _conferir_giro("virar_para", rumo, vel)
    alvo = _perto(_rumo_int("virar_para", rumo), _alvo)
    if sem_re and centro is not False and centro is not None:
        raise ValueError("virar_para: sem_re=True não combina com centro= (o giro"
                         " no centro volta de ré)%s" % _DICA)
    d = 0.0 if sem_re else _centro_cm("virar_para", centro)
    if sem_re:
        # Como no hub: arco para a frente em torno da roda de dentro.
        g = alvo - _alvo
        raio = _inteiro(_C["BITOLA_MM"] / 2.0 + _C["GIRO_SEM_RE_FOLGA_MM"]) / 10.0
        t = _t_giro(g, vel)
        _arco(raio * abs(math.radians(g)), g)
        nome = "virar_para(%g, sem_re)" % rumo
    elif d and alvo != _alvo:
        # Como no hub: anda d até o centro, gira no lugar e volta d no rumo novo.
        _arco(d, 0)
        t = _girar_para(alvo, vel) + 2 * _t_reta(d, _C["GIRO_CENTRO_VEL"])
        _arco(-d, 0)
        nome = "virar_para(%g, centro)" % rumo
    else:
        t = _girar_para(alvo, vel)
        nome = "virar_para(%g)" % rumo
    _emendado = False
    _passo(nome, t)
    return True


def virar_ate_travar(rumo, vel=LENTO, ms=250, centro=False):
    # No simulador nada trava: gira até o rumo (no centro, se pedido) e devolve False.
    virar_para(rumo, vel, _centro_cm("virar_ate_travar", centro))
    passos[-1] = passos[-1][:4] + (passos[-1][4].replace("virar_para", "virar_ate_travar"),)
    return False


def sacudir(ms, cm=_C["SACUDIR_CM"], graus=_C["SACUDIR_GRAUS"]):
    # Termina onde começou: só gasta o tempo (+ a volta ao centro).
    global _emendado
    _emendado = False
    _passo("sacudir(%d)" % ms, ms / 1000.0 + 2 * _ASSENTA_S)
    return True


def curva(raio_cm, graus, vel=NORMAL, parar=True):
    global _emendado
    _conferir_reta("curva", raio_cm, vel, parar)
    _numero("curva", "graus", graus)
    g = _inteiro(graus)
    if abs(graus - g) > 0.01:
        _aviso("curva: %s graus arredondado para %d" % (graus, g))
    comp = abs(raio_cm) * abs(math.radians(g))
    _arco(comp if raio_cm >= 0 else -comp, g)
    taxa, _ = _taxa_giro(NORMAL)
    t = max(_t_reta(comp, vel), abs(g) / taxa) - (0 if parar else _ASSENTA_S)
    _emendado = not parar
    _passo("curva(%g, %g)" % (raio_cm, graus), t)
    return True


def ir_para(x, y, vel=NORMAL, de_re=False, arco=False):
    # Como no hub: o rumo do giro é arredondado para o grau inteiro.
    dx, dy = x - _x, y - _y
    dist = math.hypot(dx, dy)
    if dist < 0.5:
        return True
    if arco:
        h = math.radians(_alvo)
        a = dx * math.cos(h) - dy * math.sin(h)
        b = -dx * math.sin(h) - dy * math.cos(h)
        if de_re:
            a = -a
        if abs(b) < 0.3 and a > 0:
            andar(-dist if de_re else dist, vel)
        elif abs(b) >= 0.3:
            raio = dist * dist / (2.0 * abs(b))
            g = math.degrees(2.0 * math.atan2(abs(b), a))
            if (b < 0) != bool(de_re):
                g = -g
            curva(-raio if de_re else raio, _inteiro(g), vel)
        if abs(b) >= 0.3 or a > 0:
            passos[-1] = passos[-1][:4] + ("ir_para(%g, %g, arco)" % (x, y),)
            return True
    r = -math.degrees(math.atan2(dy, dx))
    if de_re:
        r += 180.0
        dist = -dist
    virar_para(_inteiro(r), vel)
    andar(dist, vel)
    passos[-1] = passos[-1][:4] + ("ir_para(%g, %g)" % (x, y),)
    return True


def voltar_base(vel=RAPIDO, de_re=False, arco=False):
    ir_para(0, 0, vel, de_re, arco)
    passos[-1] = passos[-1][:4] + ("voltar_base()",)
    return True


def parar_tudo(segurar_anexos=False):
    global _emendado
    _emendado = False


def modo_giro(perfil=PRECISO):
    global _modo
    if perfil != PRECISO and perfil != RELAMPAGO:
        raise ValueError("modo_giro: use PRECISO ou RELAMPAGO, veio %r" % (perfil,))
    _modo = perfil
    _passo("modo_giro(%s)" % perfil, 0.0)


def usar_giroscopio(ligado=True):
    # O simulador não modela o giroscópio: só registra o passo.
    _passo("usar_giroscopio(%s)" % ligado, 0.0)


# --- Linhas ----------------------------------------------------------------------
def _sensor(qual):
    if qual not in _SENSORES:
        raise ValueError("sensor deve ser um de %s, veio %r" % (_SENSORES, qual))


def reflexao(sensor):
    _sensor(sensor)
    return 50.0


def reflexao_crua(sensor):
    _sensor(sensor)
    return 50


def cor(sensor):
    _sensor(sensor)
    return Color.NONE


def ate_linha(cor_alvo=PRETO, sensor=QUALQUER, vel=LENTO, max_cm=50):
    # Sem mapa da mesa: supõe que a linha aparece na metade do máximo.
    global _emendado
    _numero("ate_linha", "vel", vel)
    if abs(vel) < _C["VEL_MIN"]:
        raise ValueError("ate_linha: vel=%r mm/s é baixa demais%s" % (vel, _DICA))
    if cor_alvo not in (PRETO, BRANCO, VERDE, BORDA):
        raise ValueError("cor deve ser PRETO, BRANCO, VERDE ou BORDA, veio %r" % (cor_alvo,))
    if sensor == QUALQUER:
        if not _SENSORES:
            raise ValueError("ate_linha: nenhum sensor de cor em config.SENSORES")
    else:
        _sensor(sensor)
    cm = max_cm / 2.0 * (1 if vel > 0 else -1)
    _arco(cm, 0)
    _emendado = False
    _passo("ate_linha(max %g) ~%g cm" % (max_cm, abs(cm)), _t_reta(cm, vel))
    return True


def seguir_linha(cm, sensor=DIR, borda=ESQ, vel=_C["SEGUIR_VEL"], kp=None, kd=None):
    global _emendado
    _conferir_reta("seguir_linha", cm, vel)
    _sensor(sensor)
    _arco(cm, 0)
    _emendado = False
    _passo("seguir_linha(%g)" % cm, _t_reta(cm, vel))
    return True


# --- Posição e rumo ---------------------------------------------------------------
def zerar_rumo():
    global _x, _y, _alvo, _emendado
    _x = _y = 0.0
    _alvo = 0
    _emendado = False


def largar(nominal=None):
    # No dublê o robô é sempre solto perfeito: a largada não tem erro.
    zerar_rumo()


def rumo_mesa():
    return None


def desvio_largada(nominal=None):
    return None


def definir_mesa(nominal=0):
    pass


def zerar_posicao():
    definir_posicao(0, 0)


def definir_posicao(x, y):
    global _x, _y
    _x, _y = float(x), float(y)


def posicao():
    return _x, _y, rumo()


def rumo():
    return _norm180(_alvo)


def odometro():
    return _odo


# --- Anexos (pelo nome de config.ANEXOS) -------------------------------------------
def _pegar_anexo(qual):
    if qual not in _ANEXOS:
        raise ValueError("anexo deve ser um de %s, veio %r" % (list(_ANEXOS), qual))
    return qual


def _mover(qual, alvo, vel, esperar, descricao):
    if vel == MAXIMO:
        vel = 1000          # ~ a velocidade máxima de um motor SPIKE
    _numero(descricao, "vel", vel)
    delta = alvo - _anexos[qual]
    _anexos[qual] = alvo
    _passo(descricao, abs(delta) / max(1.0, abs(vel)) + 0.05 if esperar else 0.0)
    return True


def anexo(qual, graus=None, vel=_C["VEL_ANEXO"], esperar=True, segundos=None, forca=100,
          ate_travar=False):
    _pegar_anexo(qual)
    if isinstance(forca, bool) or not isinstance(forca, (int, float)) or not 10 <= forca <= 100:
        raise ValueError("anexo: forca=%r fora de 10 a 100" % (forca,))
    if segundos is not None:
        if graus is not None:
            raise ValueError("anexo: use graus OU segundos, nao os dois")
        _numero("anexo", "segundos", segundos)
        if vel == MAXIMO:
            vel = 1000
        _numero("anexo", "vel", vel)
        _anexos[qual] += (abs(vel) if segundos >= 0 else -abs(vel)) * abs(segundos)
        _passo("anexo(%s, segundos=%g)" % (qual, segundos), abs(segundos) if esperar else 0.0)
        return True
    if graus is None:
        raise ValueError("anexo: falta graus (ou segundos=)")
    if ate_travar:
        raise ValueError("anexo: ate_travar so vale com segundos=")
    _numero("anexo", "graus", graus)
    return _mover(qual, _anexos[qual] + graus, vel, esperar, "anexo(%s, %g)" % (qual, graus))


def anexo_ir_para(qual, angulo, vel=_C["VEL_ANEXO"], esperar=True):
    _pegar_anexo(qual)
    _numero("anexo_ir_para", "angulo", angulo)
    return _mover(qual, angulo, vel, esperar, "anexo_ir_para(%s, %g)" % (qual, angulo))


def anexo_cm(qual, cm, vel=_C["VEL_ANEXO"], forca=100, esperar=True):
    _pegar_anexo(qual)
    _numero("anexo_cm", "cm", cm)
    nome, _, _, tipo, graus_cm, curso = _ANEXOS[qual]
    if tipo != "linear" or not graus_cm:
        raise ValueError("anexo_cm: '%s' não é linear (tipo e graus_por_cm em config.ANEXOS)" % qual)
    alvo = min(max(cm, 0.0), curso) if curso else cm
    if abs(alvo - cm) > 0.05:
        _aviso("anexo_cm: %s %.1f cm fora do curso (0 a %.1f), vai a %.1f" % (qual, cm, curso, alvo))
    return _mover(qual, alvo * graus_cm, vel, esperar, "anexo_cm(%s, %g)" % (qual, cm))


def anexo_ate_travar(qual, sentido=HORARIO, forca=50, teto_ms=_C["ANEXO_TETO_MS"], esperar=True):
    _pegar_anexo(qual)
    _passo("anexo_ate_travar(%s, %d)" % (qual, sentido), 0.6 if esperar else 0.0)
    return True


def anexo_recolher(qual, sentido=HORARIO, forca=30, teto_ms=_C["ANEXO_RECOLHER_TETO_MS"],
                   esperar=True):
    _pegar_anexo(qual)
    _anexos[qual] = 0.0
    _passo("anexo_recolher(%s)" % qual, 0.4 if esperar else 0.0)
    return True


def angulo_anexo(qual):
    return _anexos[_pegar_anexo(qual)]


def soltar_anexo(qual):
    _pegar_anexo(qual)


def zerar_anexos():
    for nome in _anexos:
        _anexos[nome] = 0.0


def esperar_anexos(teto_ms=5000):
    return True


# --- Hub ---------------------------------------------------------------------------
def bipe(freq=600, ms=100):
    pass


def mostrar(valor):
    pass


def luz(c):
    pass


def avisar_maker():
    _passo("avisar_maker()", 0.0)


def esperar(ms=None):
    if ms is None:
        _passo("esperar()", 1.0)
    else:
        _passo("esperar(%d)" % ms, ms / 1000.0)


def esperar_botao():
    _passo("esperar_botao()", 1.0)


def iniciar_partida():
    pass


def zerar_partida():
    pass


def tempo_partida():
    return _t


def tempo_restante():
    return _C["PARTIDA_S"] - _t
