"""Regressão do gêmeo digital (ferramentas/simgiro): o hub/tbr.py REAL (v3)
rodando contra robôs sorteados, e o menu e a calibração do hub no PC.

O controle do DriveBase no gêmeo ainda é o modelo de VELOCIDADE antigo (o fiel
ao pbio, com torque, é a Fase 2): os limites de erro aqui pegam regressão da
lógica do tbr.py, não medem o robô. Os números da mesa vêm da rotina K/S.

Roda em série (sem Pool) e com poucos robôs para caber no pytest.
"""

import math
import sys
import types

import pytest

from ferramentas import analisar
from ferramentas.simgiro import cenarios, pybricks_falso
from ferramentas.simgiro.carregar import novo_robo
from ferramentas.simgiro.mundo import Mundo, Parametros

# O robô novo tem um sensor só; os testes das funções de dois sensores montam
# um par (a linguagem continua suportando).


def _juntar(nome, n, config=None, semente0=5000, **kw):
    junto = {}
    for i in range(n):
        r = cenarios.CENARIOS[nome](semente0 + i, config, **kw)
        for k, v in r.items():
            junto.setdefault(k, []).extend(v if isinstance(v, list) else [v])
    return junto


def _p95(v):
    return cenarios.quantis(v)["p95"]


def _norm(a):
    return cenarios._norm(a)


def _robo_parado(semente=4, config=None, **kw):
    r = novo_robo(Parametros(**kw), semente=semente, config=config)
    r.mundo.avancar(1500)
    r.tbr.zerar_rumo()
    return r


def _ref_rumo(t):
    # Referência do rumo DENTRO do firmware (gêmeo), no referencial do db.
    return t.db._c.rumo.alvo - t.db._off_a


# ----------------------------------------------------------------------
def teste_carregar_nao_suja_sys_modules():
    antes = {k: sys.modules.get(k) for k in ("pybricks", "pybricks.hubs", "tbr", "config",
                                             "calibracao", "gc", "usys")}
    robo = novo_robo(Parametros(), semente=1)
    robo.tbr.zerar_rumo()
    robo.tbr.girar(90)
    depois = {k: sys.modules.get(k) for k in antes}
    assert antes == depois


def teste_dois_robos_independentes():
    a = novo_robo(Parametros(), semente=1, config={"POUSO_TOL": 0.2})
    b = novo_robo(Parametros(), semente=2, config={"POUSO_TOL": 0.8})
    assert a.config.POUSO_TOL == 0.2 and b.config.POUSO_TOL == 0.8
    assert a.tbr is not b.tbr


def teste_perfil_vai_para_o_pid_do_firmware():
    t = novo_robo(Parametros(), semente=1).tbr
    kp0, _, kd0, _, _ = t._PID0
    p = t._perfis[t.PRECISO]
    assert t.db.heading_control.pid() == (kp0 * p[0] // 100, kp0 * p[1] // 100,
                                          kd0 * p[2] // 100, p[3], max(1, p[4]))
    assert t.db.heading_control.target_tolerances() == (max(1, p[6]), max(1, p[5]))


def teste_giro_preciso():
    r = _juntar("giro", 40)
    assert r["falhas"] == [0] * 40
    assert _p95(r["erro"]) < 0.9, cenarios.quantis(r["erro"])
    assert max(abs(e) for e in r["erro"]) < 2.0, cenarios.quantis(r["erro"])


def teste_giro_de_180_gira_de_verdade():
    # O bug antigo: depois de andar no rumo 180, virar_para(0) via erro de
    # -179,99 (ou +180) e parava sem girar.
    for semente in range(10):
        robo = _robo_parado(semente)
        t, m = robo.tbr, robo.mundo
        for alvo in (180, 0, -180, 0, 180, -90, 90):
            assert t.virar_para(alvo), (semente, alvo)
            m.avancar(300)
            assert abs(_norm(m.theta - alvo)) < 2.0, (semente, alvo, m.theta)
        t.andar_no_rumo(20, 180)
        assert t.virar_para(0)
        m.avancar(300)
        assert abs(_norm(m.theta)) < 2.0, (semente, m.theta)


@pytest.mark.parametrize("volta", ["trunc", "floor", "round"])
@pytest.mark.parametrize("solto_em", [-1.2, -0.6, -0.3, 0.3, 0.6, 1.2])
def teste_meia_volta_saindo_do_coast(monkeypatch, volta, solto_em):
    # Robô solto (coast) a uma fração de grau e meia-volta absoluta: o lado
    # que o turn(absolute=True) escolhe passa pela conversão do rumo medido
    # para inteiro (não conferida no firmware). Com o alvo a até 180 do rumo
    # medido, as três conversões concordam com o tbr.py.
    monkeypatch.setattr(pybricks_falso, "VOLTA_INTEIRO", volta)
    robo = _robo_parado(3)
    t, m = robo.tbr, robo.mundo
    t.parar_tudo()
    m.manusear(solto_em, 300, theta=m.theta + solto_em)
    m.avancar(500)
    assert t.virar_para(180)
    assert _ref_rumo(t) == t._alvo                  # a referência é o alvo
    assert abs(t._alvo - t.db.angle()) <= 1.0
    m.avancar(300)
    assert abs(_norm(m.theta - 180)) < 2.0, m.theta


def teste_reta_parada_seguida_de_outro_rumo_gira_no_lugar():
    # O firmware dá a reta por feita ainda a até TOL_RETA_VEL mm/s: o próximo
    # andar_no_rumo NÃO pode virar emenda (arco), só porque o robô ainda rola.
    for semente in range(4):
        robo = _robo_parado(semente)
        t, m = robo.tbr, robo.mundo
        for r in (45, -45, 45, -45):
            assert t.andar_no_rumo(15, r)
        assert abs(m.x - 4 * 106.07) < 6 and abs(m.y) < 6, (semente, m.x, m.y)
        assert not any(l[1].endswith("emendada") for l in m.log), semente


def teste_quatro_giros_de_90_fecham_360_exato():
    robo = _robo_parado(2)
    t = robo.tbr
    for _ in range(4):
        assert t.girar(90)
    assert t._alvo - t._base == 360
    assert _ref_rumo(t) == 360.0 + t._base        # sem fração acumulada


def teste_firmar_de_rumo_fracionario():
    robo = _robo_parado(5)
    t, m = robo.tbr, robo.mundo
    t.parar_tudo()
    m.manusear(0.7, 300, theta=m.theta + 0.7)       # empurrado 0,7 grau, solto
    m.avancar(500)
    assert t._firmar()
    assert abs(t._alvo - t.db.angle()) <= t.config.POUSO_TOL + 0.05
    assert _ref_rumo(t) == float(t._alvo)            # referência no inteiro


def teste_emenda_para_a_frente_e_de_re():
    for cm in (25, -25):
        robo = _robo_parado(6)
        t, m = robo.tbr, robo.mundo
        assert t.andar(cm, parar=False)
        t0 = m.t
        assert t.andar_no_rumo(cm, 30)
        # sem giro no lugar: o arco cabe no tempo de uma reta
        assert m.t - t0 < 2000, m.t - t0
        m.avancar(300)
        assert abs(_norm(m.theta - 30)) < 1.5, (cm, m.theta)
        assert any(l[1].endswith(",emendada") for l in m.log), cm


def teste_reta_sem_vies():
    r = _juntar("reta", 30)
    media = sum(r["dist"]) / len(r["dist"])
    assert abs(media) < 3.0, cenarios.quantis(r["dist"])
    assert _p95(r["lateral"]) < 3.0, cenarios.quantis(r["lateral"])
    assert max(abs(x) for x in r["lateral"]) < 8.0, cenarios.quantis(r["lateral"])


def teste_no_gabarito_confiar_no_gabarito_vence_o_giroscopio():
    # A lição da saída 6 (diário de 05/11): com o robô no gabarito, a deriva
    # do giroscópio entre saídas é maior que o erro do gabarito.
    gab = _juntar("largada", 20, gabarito=True)
    giro = _juntar("largada", 20, config={"LARGADA_COMPENSADA": True}, gabarito=True)
    assert _p95(gab["rumo"][1:]) < _p95(giro["rumo"][1:]), (
        cenarios.quantis(gab["rumo"]), cenarios.quantis(giro["rumo"]))
    assert _p95(gab["rumo"]) < 0.8, cenarios.quantis(gab["rumo"])


def teste_gabarito_renova_a_referencia():
    robo = novo_robo(Parametros(), semente=3)
    t, m = robo.tbr, robo.mundo
    m.avancar(2000)
    t.largar()
    t.zerar_rumo()
    assert t.girar(90) and t.girar(-90)
    t.parar_tudo()
    m.manusear(1.5, 1000, theta=1.5)        # posto no gabarito, 1,5° de deriva
    m.avancar(1500)
    t.largar()
    assert abs(t.rumo()) < 0.01 and abs(t.rumo_mesa()) < 0.01
    assert t.virar_para(0)                  # nada a corrigir: segue o gabarito
    m.avancar(300)
    assert abs(m.theta - 1.5) < 0.6, m.theta


def teste_largar_compensada_sinal_e_limite():
    robo = novo_robo(Parametros(), semente=3, config={"LARGADA_COMPENSADA": True})
    t, m = robo.tbr, robo.mundo
    m.avancar(2000)
    t.largar()                              # 1ª: fixa a mesa
    assert abs(t.rumo_mesa()) < 0.5
    m.manusear(3.0, 1500, theta=3.0)        # solto 3° horário (+)
    m.avancar(2000)
    t.largar()
    r0 = t.rumo()
    assert 2.0 < r0 < 4.0, r0               # sabe que está torto, com o sinal certo
    assert t.virar_para(0)
    m.avancar(300)
    assert abs(m.theta) < 0.7, m.theta      # o 1º giro corrige a mão
    t.parar_tudo()                          # o menu solta as rodas entre saídas
    m.manusear(20.0, 1500, theta=20.0)      # torto demais: não compensa
    m.avancar(2000)
    t.largar()
    assert abs(t.rumo()) <= 0.5


def teste_largar_nao_herda_a_referencia_solta_da_saida_anterior():
    robo = _robo_parado()
    t = robo.tbr
    t.curva(20, 30, parar=False)        # a saída acabou no meio de uma emenda
    assert t._ref_solta
    t.parar_tudo()
    t.largar()
    assert not t._ref_solta


def teste_largar_com_nominal_depois_de_voltas():
    # Depois de voltas inteiras o db.angle() está em 720: o nominal explícito
    # tem de cair na mesma volta, senão rumo() mostraria ~720.
    for compensada in (True, False):
        robo = novo_robo(Parametros(), semente=3, config={"LARGADA_COMPENSADA": compensada})
        t, m = robo.tbr, robo.mundo
        m.avancar(2000)
        t.largar(0)
        for _ in range(8):
            assert t.girar(90)
        t.parar_tudo()
        m.avancar(1500)
        t.largar(0)
        assert abs(t.rumo()) < 3.0, (compensada, t.rumo())
        assert abs(t._alvo - t.db.angle()) < 3.0, (compensada, t._alvo, t.db.angle())


def teste_virar_ate_travar_fecha_no_alvo():
    # Sem nada para travar, tem de terminar no rumo pedido e devolver False
    # (a vigia de progresso não pode confundir o pouso com "travou").
    for semente in range(5):
        robo = _robo_parado(semente)
        t, m = robo.tbr, robo.mundo
        for alvo in (90, 0, -90, 180):
            assert t.virar_ate_travar(alvo) is False, (semente, alvo)
            m.avancar(300)
            assert abs(_norm(m.theta - alvo)) < 1.0, (semente, alvo, m.theta)


def teste_andar_ate_travar_no_limite_nao_trava():
    robo = _robo_parado(4)
    assert robo.tbr.andar_ate_travar(10, ms=150) is False


@pytest.mark.parametrize("parede_cm, ms, encostou", [
    (10.0, 250, True),      # parede no meio do caminho
    (18.0, 500, True),      # 2 cm antes do limite, com a vigia lenta
    (19.7, 250, False),     # 3 mm antes do limite: é chegar
    (None, 250, False),     # sem parede
])
def teste_andar_ate_travar_na_parede(parede_cm, ms, encostou):
    robo = _robo_parado(4, parede_x=parede_cm * 10.0 if parede_cm else math.inf)
    t, m = robo.tbr, robo.mundo
    assert t.andar_ate_travar(20, ms=ms) is encostou
    m.avancar(500)
    # segura onde parou: a referência da distância não fica além do robô
    assert abs(t.db._c.dist.pos - t.db._c.dist_med()) < 1.0
    if parede_cm:
        assert m.x <= parede_cm * 10.0 + 1e-9


def teste_virar_ate_travar_no_batente():
    robo = _robo_parado(4, batente_rumo=40.0)
    t, m = robo.tbr, robo.mundo
    assert t.virar_ate_travar(90) is True
    m.avancar(500)
    assert abs(t.rumo() - 40) <= 1.5, t.rumo()
    assert t._alvo - t._base == round(t.rumo())
    assert abs(t.db._c.rumo.pos - t.db._c.rumo_med()) < 1.0      # não força o batente


def teste_giro_invertido_avisa_no_log_e_lembra_da_batida():
    robo = _robo_parado(4, rodas_trocadas=True)
    t, m = robo.tbr, robo.mundo
    assert t.virar_para(90) is False
    log = [l[1] for l in m.log]
    assert any("AO CONTRARIO" in l for l in log)
    assert any("BATIDA" in l for l in log)
    # O @W faz o `tbr analisar` contar o caso (antes só saía o texto do ERRO).
    assert any(l.startswith("@W,giro para 90: invertido") for l in log), log[-6:]


def teste_giro_so_chega_assentado_no_alvo():
    # O "chegou" do giro exige |erro| <= POUSO_TOL parado; sem rodar a regra
    # antiga (até 2 graus parado perto) nenhum giro sai longe do alvo.
    for semente in range(4):
        robo = _robo_parado(semente)
        t, m = robo.tbr, robo.mundo
        for alvo in (90, -45, 180, 0):
            assert t.virar_para(alvo) is True
            g = [l[1] for l in m.log if l[1].startswith("@G,")][-1].split(",")
            assert abs(float(g[5])) <= robo.config.POUSO_TOL, (semente, alvo, g)
        assert not any(l[1].startswith("@W,giro assentou") for l in m.log)


def teste_giro_parado_longe_do_alvo_segue_e_avisa_o_residuo():
    # Um batente 1,4 grau antes do alvo: a regra antiga dava "ok" calada; a
    # nova espera POUSO_MS parado (não trava) e avisa o resíduo.
    robo = _robo_parado(4, batente_rumo=88.6)
    t, m = robo.tbr, robo.mundo
    t0 = m.t
    assert t.virar_para(90) is True
    assert m.t - t0 < 2500, m.t - t0
    avisos = [l[1] for l in m.log if l[1].startswith("@W,giro assentou")]
    assert len(avisos) == 1, [l[1] for l in m.log[-6:]]
    assert 1.0 < float(avisos[0].split(" a ")[1].split()[0]) < 1.8, avisos


def teste_giro_preso_alem_da_tolerancia_desiste_rapido():
    # Encostado 5 graus antes do alvo (M4, 14/11, era 4): parado além de
    # POUSO_PERTO, sem progresso. Antes esperava o teto inteiro (~3,6 s); agora
    # desiste em POUSO_LONGE_MS, solta as rodas e avisa.
    robo = _robo_parado(4, batente_rumo=85.0)
    t, m = robo.tbr, robo.mundo
    t0 = m.t
    assert t.virar_para(90) is False
    dt = m.t - t0
    assert dt < 2000, dt
    assert t._segura is False
    avisos = [l[1] for l in m.log if l[1].startswith("@W,giro para 90: travado")]
    assert len(avisos) == 1, [l[1] for l in m.log[-6:]]
    assert not any(l[1].startswith("@W,giro assentou") for l in m.log)


def teste_giro_que_passa_do_alvo_e_trava_segue_segurando_e_a_reta_anda():
    # M4, 14/11 à tarde: o giro passava 2-3 graus do alvo e o HOLD não vencia
    # o atrito para voltar. Dava "travado" e soltava as rodas, e o andar
    # seguinte regirava o resíduo parado, travava igual e NÃO andava. Passar
    # do alvo não é encosto: segue segurando, avisa, e a reta corrige andando.
    for semente in range(3):
        robo = _robo_parado(semente, motor_estatica=150)
        t, m = robo.tbr, robo.mundo
        assert t.andar(42) is True
        assert t.virar_para(-45) is True, [l[1] for l in m.log[-4:]]
        assert t._segura is True
        # Até POUSO_PERTO é "assentou a X" (sai em POUSO_MS); além, "passou".
        avisos = [l[1] for l in m.log
                  if l[1].startswith("@W,giro passou") or l[1].startswith("@W,giro assentou")]
        assert len(avisos) == 1, [l[1] for l in m.log[-4:]]
        g = [l[1] for l in m.log if l[1].startswith("@G,")][-1].split(",")
        assert 2.0 < abs(float(g[5])) <= 6.0, g
        assert not any("travado" in l[1] for l in m.log)
        x0, y0 = m.x, m.y
        assert t.andar(35) is True
        andou = ((m.x - x0) ** 2 + (m.y - y0) ** 2) ** 0.5
        assert abs(andou - 350) < 10, (semente, andou)
        assert abs(_norm(m.theta + 45)) < 1.5, (semente, m.theta)
        assert not any("NAO andou" in l[1] for l in m.log)


@pytest.mark.parametrize("cm", [28, -28])
def teste_emenda_com_rumo_fora_da_tolerancia_termina_na_distancia(monkeypatch, cm):
    # M4, 14/11 à noite: andar(28, parar=False) depois de um giro que parou
    # 2-4 graus além do alvo (atrito). O db.done() do firmware também exige o
    # RUMO a position_tolerance (1 grau no PRECISO), e com Stop.NONE o robô não
    # freia: andou 138 cm até o teto. Aqui o done() fica falso durante a reta
    # emendada, como no hub com o rumo fora da tolerância.
    from ferramentas.simgiro.mundo import Trajetoria
    robo = _robo_parado(3)
    t, m = robo.tbr, robo.mundo
    c = t.db._c
    done = c.done
    # Com then=NONE a distância vira TAXA ao passar do alvo e segue andando.
    monkeypatch.setattr(c, "done", lambda: c.dist.modo not in (Trajetoria.PASSA, Trajetoria.TAXA)
                        and done())
    d0 = t.db.distance()
    t0 = m.t
    assert t.andar(cm, parar=False) is True, [l[1] for l in m.log[-4:]]
    andou = (t.db.distance() - d0) * (1 if cm > 0 else -1)
    assert 280 <= andou < 300, andou
    assert m.t - t0 < 1500, m.t - t0
    assert not any("teto" in l[1] for l in m.log)
    assert t.andar_no_rumo(10 if cm > 0 else -10, 3) is True
    assert any(l[1].endswith(",emendada") for l in m.log)

def teste_andar_depois_de_giro_preso_avisa_que_nao_andou():
    # Preso ANTES do alvo (encostado), o giro falha e solta as rodas; o andar
    # seguinte tenta voltar ao rumo, falha igual e não anda: o log diz isso.
    robo = _robo_parado(4, batente_rumo=85.0)
    t, m = robo.tbr, robo.mundo
    assert t.virar_para(90) is False
    x0 = m.x
    assert t.andar(20) is False
    assert abs(m.x - x0) < 5, m.x - x0
    avisos = [l[1] for l in m.log if "NAO andou" in l[1]]
    assert avisos == ["@W,andar NAO andou: o giro antes dele falhou"], [l[1] for l in m.log[-6:]]


def teste_giro_bloqueado_longe_do_alvo_nao_chega():
    # Parado a 50 graus do alvo não é "assentou perto": o giro falha e solta.
    robo = _robo_parado(4, batente_rumo=40.0)
    t, m = robo.tbr, robo.mundo
    assert t.virar_para(90) is False
    assert t._segura is False
    assert not any(l[1].startswith("@W,giro assentou") for l in m.log)


# --- virar_para(centro=): gira em torno do centro do robô, não do eixo ---------
def _ponto(m, d_cm):
    # O ponto d cm à frente do meio do eixo (mundo em mm, y para a esquerda).
    h = math.radians(m.theta)
    return m.x + d_cm * 10.0 * math.cos(h), m.y - d_cm * 10.0 * math.sin(h)


@pytest.mark.parametrize("alvo, d, centro", [
    (90, 6.0, True), (-90, 6.0, True), (179, 6.0, True), (45, 6.0, True),
    (-90, -5.0, -5),        # um número escolhe o ponto: 5 cm ATRÁS do eixo
])
def teste_virar_para_no_centro_nao_tira_o_centro_do_lugar(alvo, d, centro):
    robo = _robo_parado(3, config={"GIRO_CENTRO_CM": 6.0})
    t, m = robo.tbr, robo.mundo
    c0, e0, th0, n = _ponto(m, d), (m.x, m.y), m.theta, len(m.log)
    assert t.virar_para(alvo, centro=centro) is True
    m.avancar(300)
    c1 = _ponto(m, d)
    assert math.hypot(c1[0] - c0[0], c1[1] - c0[1]) < 5.0, (alvo, c0, c1)
    assert abs(_norm(m.theta - th0 - alvo)) < 1.5, m.theta
    # Quem anda é o eixo: 2·d·sen(Δ/2).
    eixo = math.hypot(m.x - e0[0], m.y - e0[1])
    assert abs(eixo - 2 * abs(d) * 10.0 * math.sin(math.radians(abs(alvo)) / 2)) < 5.0, eixo
    retas = [l[1] for l in m.log[n:] if l[1].startswith("@R,")]
    assert len(retas) == 2 and all(r.endswith(",centro") for r in retas), retas


def teste_virar_para_no_centro_termina_na_pose_do_duble():
    # Hub e tbr falso: andar(20) e virar_para(90, centro=6) põem o centro em
    # (26, 0) e o eixo 6 cm atrás dele no rumo 90, em (26, 6).
    robo = _robo_parado(2)
    t = robo.tbr
    assert t.andar(20) and t.virar_para(90, centro=6)
    x, y, r = t.posicao()
    assert abs(x - 26) < 0.5 and abs(y - 6) < 0.5 and abs(r - 90) < 1.5, (x, y, r)
    assert abs(t.odometro() - 20) < 0.5


def teste_virar_para_sem_centro_segue_girando_no_eixo():
    robo = _robo_parado(3, config={"GIRO_CENTRO_CM": 6.0})
    t, m = robo.tbr, robo.mundo
    e0, n = (m.x, m.y), len(m.log)
    assert t.virar_para(90) is True
    m.avancar(300)
    assert math.hypot(m.x - e0[0], m.y - e0[1]) < 5.0
    assert not any(l[1].startswith("@R,") for l in m.log[n:])


def teste_virar_para_no_centro_ja_no_rumo_nao_anda():
    robo = _robo_parado(3, config={"GIRO_CENTRO_CM": 6.0})
    t, m = robo.tbr, robo.mundo
    assert t.virar_para(0)
    n = len(m.log)
    assert t.virar_para(0, centro=True) is True
    assert not any(l[1].startswith("@R,") for l in m.log[n:])


def teste_centro_nao_medido_gira_no_eixo_e_avisa():
    robo = _robo_parado(3, config={"GIRO_CENTRO_CM": 0.0})
    t, m = robo.tbr, robo.mundo
    e0, n = (m.x, m.y), len(m.log)
    assert t.virar_para(90, centro=True) is True
    m.avancar(300)
    assert math.hypot(m.x - e0[0], m.y - e0[1]) < 5.0
    assert any("GIRO_CENTRO_CM = 0" in l[1] for l in m.log[n:])
    assert not any(l[1].startswith("@R,") for l in m.log[n:])


def teste_virar_para_no_centro_com_parede_a_frente_nao_gira():
    # A ida encosta: para ali, solta as rodas e devolve False sem girar.
    robo = _robo_parado(4, parede_x=20.0, config={"GIRO_CENTRO_CM": 6.0})
    t, m = robo.tbr, robo.mundo
    th0 = m.theta
    assert t.virar_para(90, centro=True) is False
    m.avancar(300)
    assert abs(_norm(m.theta - th0)) < 3.0, m.theta
    assert m.x <= 20.0 + 1e-9
    assert any("nao girou" in l[1] for l in m.log)


def teste_virar_ate_travar_no_centro_trava_e_devolve_o_centro():
    robo = _robo_parado(4, batente_rumo=40.0, config={"GIRO_CENTRO_CM": 6.0})
    t, m = robo.tbr, robo.mundo
    c0, n = _ponto(m, 6.0), len(m.log)
    assert t.virar_ate_travar(90, centro=True) is True
    m.avancar(300)
    c1 = _ponto(m, 6.0)
    assert math.hypot(c1[0] - c0[0], c1[1] - c0[1]) < 5.0, (c0, c1)
    assert abs(t.rumo() - 40) <= 1.5, t.rumo()
    retas = [l[1] for l in m.log[n:] if l[1].startswith("@R,")]
    assert len(retas) == 2 and all(r.endswith(",centro") for r in retas), retas


def teste_virar_para_no_centro_com_parede_na_volta_devolve_false():
    # Meia-volta: a ida (até x=60 mm) cabe, mas a volta de ré no rumo novo
    # anda para +x e encosta na parede em x=90 mm.
    robo = _robo_parado(4, parede_x=90.0, config={"GIRO_CENTRO_CM": 6.0})
    t, m = robo.tbr, robo.mundo
    assert t.virar_para(179, centro=True) is False
    m.avancar(300)
    assert m.x <= 90.0 + 1e-9
    avisos = [l[1] for l in m.log if "encostou?" in l[1]]
    assert len(avisos) == 1 and "nao girou" not in avisos[0], avisos


def teste_andar_com_forca_chega_no_ponto_e_no_rumo():
    for semente in range(6):
        for cm in (60, -60):
            robo = _robo_parado(semente, roda_dif=0.01)
            t, m = robo.tbr, robo.mundo
            d0 = m.x
            assert t.andar_com_forca(cm) is True
            m.avancar(300)
            assert abs((m.x - d0) - cm * 10) < 5, (semente, cm, m.x - d0)
            assert abs(_norm(m.theta)) < 1.0, (semente, cm, m.theta)
            assert abs(m.y) < 10, (semente, cm, m.y)


def teste_andar_com_forca_ganha_do_rapido():
    tempos = []
    for andar in (lambda t: t.andar_no_rumo(100, 0, t.RAPIDO), lambda t: t.andar_com_forca(100)):
        robo = _robo_parado()
        t0 = robo.mundo.t
        andar(robo.tbr)
        tempos.append(robo.mundo.t - t0)
    assert tempos[1] < tempos[0], tempos


def teste_andar_com_forca_travado_desiste_e_solta():
    robo = _robo_parado()
    t, m = robo.tbr, robo.mundo
    m.p.motor_vmax = 0.0                    # as rodas não saem do lugar
    t0 = m.t
    assert t.andar_com_forca(30, ms=500) is False
    assert 500 <= m.t - t0 < 800, m.t - t0
    assert {r[2] for r in m.roda.values()} == {"coast"}
    assert t.db.distance_control.limits()[2] == t._TORQUE_DIST   # torque devolvido


def teste_central_que_largou_a_saida_nao_aborta_e_o_toque_seguinte_aborta():
    # O menu larga ao APERTAR e zera tbr._solto: o dedo ainda no botão não
    # aborta. Solto por 5 laços (50 ms), o central volta a abortar.
    robo = _robo_parado()
    t, m = robo.tbr, robo.mundo
    t0 = m.t
    aperto = [(0, 150)]
    t.hub.buttons.pressed = lambda: ({t.Button.CENTER}
                                     if any(a <= m.t - t0 < b for a, b in aperto) else set())
    t._solto = 0
    assert t.andar(10) is True                  # ~0,7 s: passa pelo aperto e pela soltura
    assert t._solto == 5
    t0 = m.t
    aperto[0] = (200, 400)
    with pytest.raises(t.SaidaAbortada):
        t.andar(30)
    assert 200 <= m.t - t0 < 260, m.t - t0


def teste_repique_do_central_na_largada_nao_aborta():
    # Solto por menos de 5 laços e apertado de novo (repique): não arma.
    robo = _robo_parado()
    t, m = robo.tbr, robo.mundo
    t0 = m.t
    t.hub.buttons.pressed = lambda: ({t.Button.CENTER}
                                     if (m.t - t0 < 100 or 120 <= m.t - t0 < 160) else set())
    t._solto = 0
    assert t.andar(10) is True
    assert t._solto == 5


def teste_central_aborta_e_solta_as_rodas():
    robo = _robo_parado()
    t, m = robo.tbr, robo.mundo
    t0 = m.t
    t.hub.buttons.pressed = lambda: {t.Button.CENTER} if m.t - t0 > 200 else set()
    with pytest.raises(t.SaidaAbortada):
        t.andar_com_forca(100)
    assert {r[2] for r in m.roda.values()} == {"coast"}


def teste_argumento_impossivel_no_hub():
    t = _robo_parado().tbr
    with pytest.raises(ValueError, match="virgula"):
        t.andar_no_rumo(24, 358, 5, t.LENTO)
    with pytest.raises(ValueError, match="virgula"):
        t.virar_para(90, 5)
    with pytest.raises(ValueError, match="virgula"):
        t.virar_para(90, centro=60)             # 6,0 em vez de 6.0?
    with pytest.raises(ValueError, match="numero"):
        t.virar_para(90, centro="sim")


def teste_rumo_fracionario_arredonda_e_avisa():
    robo = _robo_parado()
    t, m = robo.tbr, robo.mundo
    assert t.virar_para(89.7)
    assert t._alvo - t._base == 90
    assert any("arredondado para 90" in l[1] for l in m.log)


# ----------------------------------------------------------------------
def teste_porta_vazia_so_avisa():
    m = Mundo(Parametros(), 1)
    m.portas_vazias = {"Port.A"}                # anexo1
    robo = novo_robo(mundo=m)
    t = robo.tbr
    assert any("AVISO" in l[1] and "porta A" in l[1] for l in m.log)
    m.avancar(1500)
    t.zerar_rumo()
    assert t.girar(90)                          # o robô anda normalmente
    with pytest.raises(ValueError, match="nao esta conectado"):
        t.anexo("anexo1", 10)
    assert t.anexo("anexo2", 10)


def teste_calibracao_grava_e_le_cada_bloco():
    robo = novo_robo(Parametros(), semente=1)
    cal, hub = robo._modulos["calibracao"], robo.tbr.hub
    assert cal.carregar(hub)[1] == []
    assert cal.salvar(hub, "geom", (56.4, 108.5))
    assert cal.salvar(hub, "preciso", (160, 40, 90, 1, 8, 1, 4, 320, 1800))
    assert not cal.salvar(hub, "geom", (10.0, 108.5))          # fora da faixa
    valores, gravados = cal.carregar(hub)
    assert gravados == ["geom", "preciso"]
    assert abs(valores["roda"] - 56.4) < 1e-4 and abs(valores["bitola"] - 108.5) < 1e-4
    assert valores["preciso"] == (160, 40, 90, 1, 8, 1, 4, 320, 1800)
    # Um bloco corrompido volta ao padrão sozinho; os outros continuam.
    hub.system._mem[2] ^= 0xFF
    valores, gravados = cal.carregar(hub)
    assert gravados == ["preciso"]
    assert valores["roda"] == robo.config.RODA_MM


def teste_primeira_gravacao_v2_apaga_a_v1():
    import random
    robo = novo_robo(Parametros(), semente=1)
    cal, hub = robo._modulos["calibracao"], robo.tbr.hub
    for semente in range(50):
        rng = random.Random(semente)
        sobra = bytes([0xCB, 1] + [rng.randrange(256) for _ in range(cal.TAMANHO - 2)])
        hub.system._mem[0:cal.TAMANHO] = sobra
        assert cal.salvar(hub, "geom", (56.0, 81.5))
        assert cal.carregar(hub)[1] == ["geom"], semente
    # zerado, nenhum bloco passa no crc
    hub.system._mem[0:cal.TAMANHO] = bytes([0xCB, cal.VERSAO]) + bytes(cal.TAMANHO - 2)
    assert cal.carregar(hub)[1] == []


def teste_rotinas_cal_carregam():
    robo = novo_robo(Parametros(), semente=1)
    rot = robo.carregar("rotinas_cal")
    assert [r[0] for r in rot.ROTINAS] == ["P", "G", "R", "B", "A", "D", "T", "Z", "K", "S"]


# ----------------------------------------------------------------------
def _rodar_rotina(letra, roteiro, semente=4, teto_s=240, faixas=None, curtas=None,
                  encerra=False, config=None, **param):
    """Roda a rotina `letra` de rotinas_cal no gêmeo com um operador roteirizado.

    roteiro: lista de (texto, ação). Quando `texto` aparece no console (depois
    do passo anterior; None = logo), o operador espera 300 ms e faz a ação:
      "central"          aperta e solta o botão central;
      ("ajustar", f)     toca ◀/▶ até a matriz mostrar f(robo) (número ou
                         letra) e confirma;
      função f(robo)     mexe no robô à mão e segue para o próximo passo.
    curtas: constantes de rotinas_cal a encurtar (ex.: DERIVA_S).
    encerra: a rotina tem de terminar encerrando o programa (SystemExit).
    """
    robo = novo_robo(Parametros(**param), semente=semente, config=config)
    m = robo.mundo
    m.faixas = list(faixas or [])
    m.avancar(1500)
    rot = robo.carregar("rotinas_cal")
    robo.rotinas = rot
    for k, v in (curtas or {}).items():
        setattr(rot, k, v)
    funcao = dict((r[0], r[2]) for r in rot.ROTINAS)[letra]
    B = robo.tbr.Button
    passos = list(roteiro)
    st = {"k": 0, "visto": 0, "desde": None, "alvo": None}
    t0 = m.t
    original = m.esperar_usuario

    def proximo():
        st["k"] += 1
        st["desde"] = None
        st["alvo"] = None

    def operador():
        if m.t - t0 > teto_s * 1000:
            raise AssertionError("rotina %s parada no passo %d: %s"
                                 % (letra, st["k"], [l[1] for l in m.log[-5:]]))
        if st["k"] >= len(passos):
            return
        texto, acao = passos[st["k"]]
        if st["desde"] is None:
            if texto is None:
                st["desde"] = m.t
            for i in range(st["visto"], len(m.log)):
                if texto is not None and texto in m.log[i][1]:
                    st["desde"] = m.t
                    st["visto"] = i + 1
                    break
            return
        if m.t - st["desde"] < 300:
            return
        if acao == "central":
            if m.t - st["desde"] < 380:
                m.botoes = {B.CENTER}
            else:
                m.botoes = set()
                proximo()
        elif callable(acao):
            acao(robo)
            proximo()
        else:
            if st["alvo"] is None:
                st["alvo"] = acao[1](robo)
            if m.botoes:                        # um toque por volta do laço
                m.botoes = set()
                return
            u = robo.tbr.hub.display.ultimo
            if not u or u[0] not in ("number", "char"):
                return
            v = u[1][0]
            if v == st["alvo"]:
                passos.insert(st["k"] + 1, (None, "central"))
                proximo()
            elif isinstance(v, int) and isinstance(st["alvo"], int):
                m.botoes = {B.RIGHT} if v < st["alvo"] else {B.LEFT}
            else:
                m.botoes = {B.RIGHT}

    def esperar_usuario(ms):
        original(ms)
        operador()

    m.esperar_usuario = esperar_usuario
    encerrou = False
    try:
        funcao()
    except SystemExit:
        encerrou = True
    finally:
        m.esperar_usuario = original
    assert st["k"] == len(passos), "roteiro não chegou ao fim: passo %d" % st["k"]
    assert encerrou == encerra, "SystemExit: %s, esperado %s" % (encerrou, encerra)
    return robo, [l[1] for l in m.log]


def _gravado(robo):
    return robo._modulos["calibracao"].carregar(robo.tbr.hub)


@pytest.mark.parametrize("defeito, esperado", [
    ({}, "Giro OK"),
    ({"rodas_trocadas": True}, "GIRO INVERTIDO"),
    ({"roda_esq_invertida": True}, "GIRO ESTRANHO"),
])
def teste_rotina_portas(defeito, esperado):
    robo, log = _rodar_rotina("P", [], **defeito)
    vereditos = [l for l in log if l.upper().startswith("GIRO ")]
    assert len(vereditos) == 1 and vereditos[0].startswith(esperado), log


def teste_rotina_giro_acha_o_heading_correction():
    # Giroscópio 1% "rápido" nos dois sentidos: a rotina G tem de gravar ~363,6.
    def voltas(graus):
        return lambda r: r.mundo.manusear(graus, 8000)

    robo, log = _rodar_rotina("G", [
        ("Central para INICIAR", "central"),
        ("sentido HORARIO", voltas(3600)), (None, "central"),
        ("ANTI-HORARIO", voltas(-3600)), (None, "central"),
    ], escala_hor=0.01, escala_anti=0.01)
    assert any("Gravado" in l for l in log), log[-6:]
    assert abs(robo.mundo.p.heading_correction - 363.6) < 0.2, robo.mundo.p.heading_correction


def teste_rotina_giro_recusa_sentidos_divergentes():
    def voltas(graus):
        return lambda r: r.mundo.manusear(graus, 8000)

    robo, log = _rodar_rotina("G", [
        ("Central para INICIAR", "central"),
        ("sentido HORARIO", voltas(3600)), (None, "central"),
        ("ANTI-HORARIO", voltas(-3600)), (None, "central"),
    ], escala_hor=0.01, escala_anti=0.0)
    assert any("NAO gravado" in l for l in log)
    assert robo.mundo.p.heading_correction == 360.0


def teste_rotina_reta_acha_a_roda():
    # Pneu real de 61 mm com o config dizendo 60: o operador mede com a régua.
    robo, log = _rodar_rotina("R", [
        ("Central para andar", "central"),
        ("Meca quanto ele andou", ("ajustar", lambda r: int(round(r.mundo.x - 500.0)))),
    ], roda_mm=61.0, encerra=True)
    assert any("REINICIE" in l for l in log), log[-4:]
    valores, gravados = _gravado(robo)
    assert gravados == ["geom"], log[-6:]
    assert abs(valores["roda"] - 61.0) < 0.15, valores["roda"]
    assert valores["bitola"] == robo.tbr.cal["bitola"]


def teste_rotina_bitola_acha_a_bitola():
    robo, log = _rodar_rotina("B", [("Central para comecar", "central")], bitola_mm=100.0,
                              encerra=True)
    assert any("REINICIE" in l for l in log), log[-4:]
    valores, gravados = _gravado(robo)
    assert gravados == ["geom"], log[-6:]
    assert abs(valores["bitola"] - 100.0) < 1.0, valores["bitola"]


def teste_rotina_anexo_mede_a_abertura():
    def abrir(r):
        r.tbr._anexos[0].motor._ang += 250.0     # a mão leva o anexo

    robo, log = _rodar_rotina("A", [
        ("Escolha o anexo", "central"),
        ("BATENTE", "central"),
        ("A MAO", abrir), (None, "central"),
    ])
    assert any("anexo1: 250 graus a partir do batente" in l for l in log), log[-6:]


def teste_rotina_deriva():
    robo, log = _rodar_rotina("D", [("NAO toque", "central"), ("decimos de grau", "central")],
                              curtas={"DERIVA_S": 5, "DERIVA_HOLD_S": 5})
    solto = [l for l in log if l.startswith("Solto:")]
    segurando = [l for l in log if l.startswith("Segurando:")]
    assert solto and segurando, log[-6:]
    assert abs(float(segurando[0].split()[1])) < 3.0


def teste_rotina_teste_de_giro_volta_ao_inicio():
    robo, log = _rodar_rotina("T", [("Central para comecar", "central"),
                                    ("marca no chao", "central")])
    assert any(l.startswith("Erro medio") for l in log), log[-6:]
    assert not any("FALHOU" in l for l in log), [l for l in log if "FALHOU" in l]
    assert abs(_norm(robo.mundo.theta)) < 2.0, robo.mundo.theta
    # Rastro de cada giro (@C), que o `tbr analisar` lê; e desligado no fim.
    d = analisar.ler_texto("\n".join(log))
    assert [r["alvo"] for r in d.rastros] == list(robo.rotinas.TESTE_GIROS)
    for r in d.rastros:
        ts = [p[0] for p in r["pontos"]]
        assert ts == sorted(ts) and len(ts) <= robo.tbr._RASTRO_MAX
        assert abs(r["pontos"][-1][1]) <= robo.config.POUSO_TOL + 0.05, r["pontos"][-1]
    assert "Rastro dos giros" in analisar.relatorio(d)
    assert robo.tbr._rastro is None


def teste_rotina_show_faz_os_sete_truques():
    def empurrao(r):
        r.mundo.manusear(12.0, 400, theta=r.mundo.theta + 12.0)

    def escolher(k):
        return ("ajustar", lambda r: k)

    robo, log = _rodar_rotina("S", [
        ("=== Show", escolher(1)),
        ("Central termina", empurrao), (None, "central"),
        ("Segura:", escolher(2)),
        ("tique-taque:", escolher(3)),
        ("10 voltas:", escolher(4)),
        ("Quadrado:", escolher(5)),
        ("aleatorios:", escolher(6)),
        ("Zigue-zague:", escolher(7)),
        ("relampago:", escolher("X")),
    ], teto_s=600)
    resumos = [l for l in log if l.split(":")[0] in (
        "Segura", "tique-taque", "10 voltas", "Quadrado", "aleatorios", "Zigue-zague",
        "relampago")]
    assert len(resumos) == 7, resumos
    assert not any("FALHOU" in l or "ABORTADO" in l or "Traceback" in l for l in log), \
        [l for l in log if "FALHOU" in l or "ABORTADO" in l]
    volta = float([l for l in log if l.startswith("Segura:")][0].split("voltou a")[1])
    assert abs(volta) < 1.0, volta
    for nome in ("tique-taque", "aleatorios", "relampago"):
        linha = [l for l in log if l.startswith(nome + ":")][0]
        maximo = float(linha.split("maximo")[1].split()[0])
        assert maximo < 2.0, linha
    # o zigue-zague volta ao ponto de partida pela odometria
    zz = [l for l in log if l.startswith("Zigue-zague:")][0]
    x, y = [float(v) for v in zz.split("(")[1].split(")")[0].split(",")]
    assert abs(x) < 1.0 and abs(y) < 1.0, zz


def _pid_aplicado(robo, perfil):
    t = robo.tbr
    p = t._perfis[perfil]
    kp0, _, kd0 = t._PID0[:3]
    return (kp0 * p[0] // 100, kp0 * p[1] // 100, kd0 * p[2] // 100, p[3], max(1, p[4]))


def teste_rotina_sintonia_grava_e_aplica_os_perfis():
    # No gêmeo (laço de velocidade) os números da sintonia não valem nada: o
    # teste cobre o fluxo. Termina, imprime @K, grava os dois blocos com
    # valores válidos e os perfis valem sem reiniciar.
    robo, log = _rodar_rotina("K", [("Central comeca", "central")], teto_s=900)
    t = robo.tbr
    assert not any("ABORTADO" in l or "Traceback" in l for l in log), log[-6:]
    cand = [l for l in log if l.startswith("@K,cand,")]
    rot = robo.rotinas
    n = (sum(len(v) for _, v in rot.K_BUSCA_PRECISO)
         + sum(len(v) for _, v in rot.K_BUSCA_RELAMPAGO))
    # kd ±1 nível (2 ou 3) e até K_ESTENDER_VEZES a mais por campo estendível
    extra = rot.K_ESTENDER_VEZES * (1 + sum(1 for c, _ in rot.K_BUSCA_PRECISO
                                            if c in rot.K_ESTENDER))
    campos = len(rot.K_BUSCA_PRECISO) + len(rot.K_BUSCA_RELAMPAGO) + 1
    assert n + 2 <= len(cand) <= n + 3 + extra + campos, len(cand)   # + o valor de agora
    assert len([l for l in log if l.startswith("@K,conf,")]) == 2
    perfis = [l for l in log if l.startswith("@K,perfil,")]
    assert [l.split(",")[2] for l in perfis] == ["preciso", "relampago"], perfis
    valores, gravados = _gravado(robo)
    assert "preciso" in gravados and "relampago" in gravados, log[-6:]
    for perfil in (t.PRECISO, t.RELAMPAGO):
        assert valores[perfil] == t._perfis[perfil], perfil
        assert robo._modulos["calibracao"]._valido(perfil, valores[perfil])
    assert any("JA valem" in l for l in log)
    assert t._aplicado == t.PRECISO
    assert tuple(t.db.heading_control.pid()) == _pid_aplicado(robo, t.PRECISO)


def teste_rotina_sintonia_abortada_restaura_e_nao_grava():
    robo, log = _rodar_rotina("K", [("Central comeca", "central"), ("@K,cand,", "central")])
    t = robo.tbr
    assert any("ABORTADO" in l for l in log), log[-6:]
    _, gravados = _gravado(robo)
    assert "preciso" not in gravados and "relampago" not in gravados
    assert t._perfis[t.PRECISO] == tuple(robo.config.PERFIL_PRECISO)
    assert t._perfis[t.RELAMPAGO] == tuple(robo.config.PERFIL_RELAMPAGO)
    assert tuple(t.db.heading_control.pid()) == _pid_aplicado(robo, t.PRECISO)


def teste_rotina_sintonia_pula_candidato_instavel_e_aborta_no_terceiro():
    robo, log = _rodar_rotina("K", [("Central comeca", "central")],
                              curtas={"K_INSTAVEL": -1000.0})     # todo giro "dispara"
    assert len([l for l in log if "INSTAVEL" in l]) == 3, log[-8:]
    assert len([l for l in log if l.startswith("@K,cand,")]) == 2     # o 3º aborta
    assert any("ABORTADO" in l for l in log)
    _, gravados = _gravado(robo)
    assert "preciso" not in gravados and "relampago" not in gravados


def teste_rotina_referencia_da_mesa():
    robo, log = _rodar_rotina("Z", [("Central e solte", "central")])
    assert any("Referencia fixada" in l for l in log)
    assert robo.tbr.desvio_largada(0) is not None


# ----------------------------------------------------------------------
class _FimDoTeste(BaseException):
    pass


def _rodar_menu(fazer_saidas, apertos, ate_fins=1, roteiro=None, **mundo):
    """Executa o hub/main.py no gêmeo com a tabela de saídas fazer_saidas(tbr).
    O botão central fica apertado nos intervalos `apertos` (ms); um intervalo
    (ini, fim, botao) aperta outro botão. O menu é interrompido depois de
    `ate_fins` linhas @S,fim. `mundo`: parâmetros do mundo (parede, batente).

    `roteiro(robo)`, no lugar de `apertos`: um gerador avançado a cada espera
    do menu; o que ele devolve (True/False) é o botão central apertado, e o
    menu é interrompido quando ele acaba."""
    robo = novo_robo(Parametros(**mundo), semente=4)
    m = robo.mundo
    robo._modulos["rotinas_cal"] = robo.carregar("rotinas_cal")
    falso = types.ModuleType("saidas")
    falso.SAIDAS = fazer_saidas(robo.tbr)
    robo._modulos["saidas"] = falso
    t0 = m.t
    central = {robo.tbr.Button.CENTER}
    original = m.esperar_usuario

    passos = roteiro(robo) if roteiro else None

    def esperar_usuario(ms):
        original(ms)
        if passos is not None:
            try:
                m.botoes = central if next(passos) else set()
            except StopIteration:
                raise _FimDoTeste()
            return
        agora = m.t - t0
        m.botoes = set()
        for ap in apertos:
            if ap[0] <= agora < ap[1]:
                m.botoes = {ap[2]} if len(ap) > 2 else central
        if sum(1 for l in m.log if l[1].startswith("@S,fim")) >= ate_fins:
            raise _FimDoTeste()

    m.esperar_usuario = esperar_usuario
    with pytest.raises(_FimDoTeste):
        robo.carregar("main")
    return robo


def teste_erro_numa_saida_volta_ao_menu():
    def quebra():
        raise ZeroDivisionError("de proposito")

    robo = _rodar_menu(lambda t: (("X", quebra),), [(3000, 3060)])
    log = [l[1] for l in robo.mundo.log]
    assert any("ERRO na saida 1" in l for l in log), log[-10:]
    assert any("ZeroDivisionError" in l for l in log)
    fim = [l for l in log if l.startswith("@S,fim")][0]
    assert fim.split(",")[5] == "0"                     # saída não completa
    assert {r[2] for r in robo.mundo.roda.values()} == {"coast"}


def teste_anexo_segura_depois_da_saida_e_solta_depois_de_erro():
    def tabela(t):
        def ergue():
            t.anexo("anexo1", 90)
        return (("X", ergue),)

    robo = _rodar_menu(tabela, [(3000, 3060)])
    assert robo.tbr._anexos[0].motor.modo == "hold"

    def tabela_erro(t):
        def quebra_na_largada(nominal=None):
            raise RuntimeError("largada quebrada")
        t.largar = quebra_na_largada
        return (("X", lambda: None),)

    robo = _rodar_menu(tabela_erro, [(3000, 3060)])
    log = [l[1] for l in robo.mundo.log]
    assert any("ERRO na saida 1" in l for l in log), log[-10:]
    assert all(a.motor.modo == "coast" for a in robo.tbr._anexos if a.motor is not None)


def teste_soltar_anexo_fica_solto_ate_a_proxima_saida():
    def tabela(t):
        def coleta():
            t.anexo("anexo1", 90)
            t.anexo("anexo2", 90)
            t.soltar_anexo("anexo2")
        return (("X", coleta),)

    robo = _rodar_menu(tabela, [(3000, 3060)])
    a1, a2 = robo.tbr._anexos[0], robo.tbr._anexos[1]
    assert a1.motor.modo == "hold"
    assert a2.motor.modo == "coast"             # o menu não segurou o solto
    robo.tbr.zerar_anexos()                     # largada da próxima saída
    assert a2.motor.modo == "hold" and not a2.solto


def teste_letras_so_rodam_com_o_central_segurado():
    B = pybricks_falso.Button
    segurar = 1000
    # saída 1 (toque) -> ▶ para o N -> toque curto (não roda) -> segura (roda)
    apertos = [(3000, 3060), (6000, 6060, B.RIGHT), (7000, 7300),
               (8000, 8000 + segurar + 300)]
    robo = _rodar_menu(lambda t: (("X", lambda: None),), apertos, ate_fins=2)
    log = [l[1] for l in robo.mundo.log]
    assert sum(1 for l in log if l.startswith(">>> N")) == 1, log[-15:]
    assert [l.split(",")[2] for l in log if l.startswith("@S,ini")] == ["1", "N"]
    assert robo.tbr.tempo_partida() == 0
    # o N rodou no aperto longo (8000 + 1000 ms), não no toque de 7000
    fim_1 = [t for t, l in robo.mundo.log if l.startswith("@S,fim")][0]
    ini_n = [t for t, l in robo.mundo.log if l.startswith(">>> N")][0]
    assert ini_n - fim_1 > 5500, (fim_1, ini_n)


def teste_menu_desfaz_modo_giro_e_giroscopio():
    def tabela(t):
        def saida():
            t.modo_giro(t.RELAMPAGO)
            t.usar_giroscopio(False)
            t.girar(30)
        return (("X", saida),)

    robo = _rodar_menu(tabela, [(3000, 3060)])
    t = robo.tbr
    assert t._modo == t.PRECISO and t._aplicado == t.PRECISO
    assert t._giro_desligado is None
    log = [l[1] for l in robo.mundo.log]
    fim = [l for l in log if l.startswith("@S,fim")][0]
    assert fim.split(",")[5] == "1"


def teste_log_do_gemeo_passa_pelo_analisador():
    robo = _robo_parado(2)
    t, m = robo.tbr, robo.mundo
    t.virar_para(90)
    t.andar(20)
    t.virar_para(0, t.RELAMPAGO)
    t.anexo("anexo1", 90)
    d = analisar.ler_texto("\n".join(l[1] for l in m.log))
    assert len(d.giros) == 2 and len(d.retas) == 1 and len(d.anexos) == 1
    assert {g["perfil"] for g in d.giros} == {"preciso", "relampago"}
    assert all(g["ok"] == "1" for g in d.giros)
    assert d.retas[0]["tipo"] == "livre" and abs(d.retas[0]["andou"] - 20) < 1


# ----------------------------------------------------------------------
def _robo_com_central(*apertos):
    """Robô cujo botão central fica apertado nos intervalos (ini, fim), em ms."""
    r = novo_robo(Parametros(), semente=4)
    r.mundo.avancar(1500)
    t0 = r.mundo.t
    central = {r.tbr.Button.CENTER}
    original = r.mundo.esperar_usuario

    def esperar_usuario(ms):
        original(ms)
        t = r.mundo.t - t0
        r.mundo.botoes = central if any(a <= t < b for a, b in apertos) else set()

    r.mundo.esperar_usuario = esperar_usuario
    r.mundo.botoes = central if any(a <= 0 < b for a, b in apertos) else set()
    return r, lambda: r.mundo.t - t0


def teste_esperar_continua_com_toque_rapido():
    r, agora = _robo_com_central((300, 340))
    r.tbr.esperar()
    assert 340 <= agora() < 460


def teste_esperar_ignora_o_dedo_que_ja_estava_no_botao():
    r, agora = _robo_com_central((0, 200), (600, 640))
    r.tbr.esperar()
    assert agora() >= 640


def teste_esperar_nao_aborta_com_repique_nem_com_toque_longo():
    # Toque longo, repique ao soltar e a pausa logo depois: nada de abortar.
    r, agora = _robo_com_central((100, 900), (915, 935))
    r.tbr.esperar()
    assert agora() >= 935
    r.tbr.esperar(100)


def teste_central_volta_a_abortar_depois_do_gatilho():
    r, _ = _robo_com_central((100, 150), (400, 450))
    r.tbr.esperar()
    try:
        r.tbr.esperar(1000)
    except r.tbr.SaidaAbortada:
        return
    assert False, "o central devia abortar depois do gatilho"


def teste_andar_por_segundos():
    for seg in (1.0, -1.0):
        robo = _robo_parado(7)
        t, m = robo.tbr, robo.mundo
        d0 = t.db.distance()
        t0 = m.t
        assert t.andar(segundos=seg, vel=t.NORMAL)
        dur = m.t - t0
        andou = (t.db.distance() - d0) / 10.0
        assert 1000 <= dur < 1400, dur
        assert (andou > 5) if seg > 0 else (andou < -5), andou
        m.avancar(300)
        assert abs(_norm(m.theta)) < 1.5, m.theta
    robo = _robo_parado(8)
    t = robo.tbr
    assert t.andar(segundos=0.5, parar=False)
    assert t.andar(10)
    for ruim in (dict(), dict(cm=10, segundos=1)):
        try:
            t.andar(**ruim)
        except ValueError:
            pass
        else:
            raise AssertionError(ruim)


def teste_andar_com_forca_por_segundos():
    robo = _robo_parado(9)
    t, m = robo.tbr, robo.mundo
    d0 = t.db.distance()
    t0 = m.t
    assert t.andar_com_forca(segundos=1, forca=60)
    assert 1000 <= m.t - t0 < 1400, m.t - t0
    assert t.db.distance() - d0 > 50
    assert t.andar_com_forca(segundos=-0.5, rumo=90)
    m.avancar(300)
    assert abs(_norm(m.theta - 90)) < 1.5, m.theta
    try:
        t.andar_com_forca(10, segundos=1)
    except ValueError:
        pass
    else:
        raise AssertionError("cm e segundos juntos")


def teste_anexo_por_segundos():
    robo = _robo_parado(10)
    t, m = robo.tbr, robo.mundo
    a0 = t.angulo_anexo("anexo2")
    t0 = m.t
    assert t.anexo("anexo2", segundos=1, vel=200)
    assert 1000 <= m.t - t0 < 1300, m.t - t0
    assert t.angulo_anexo("anexo2") - a0 > 100
    a1 = t.angulo_anexo("anexo2")
    assert t.anexo("anexo2", segundos=-0.5, vel=200, forca=50, esperar=False)
    assert t.andar(10)
    t.esperar_anexos()
    assert t.angulo_anexo("anexo2") < a1
    with pytest.raises(ValueError):
        t.anexo("anexo2", 10, segundos=1)
    with pytest.raises(ValueError):
        t.anexo("anexo2")


@pytest.mark.parametrize("bitola", [130.0, 153.77])
def teste_gemeo_curva_depois_de_reta_emendada_bate_com_a_mesa(bitola):
    # Ida da Coleta 1, logs de 08/12 (10 corridas): andar(47, RAPIDO,
    # parar=False) + curva(12, 90) acaba em x=59,0 y=-10,6 rumo=90,8 em ~820 ms.
    # O firmware estica a trajetória mais curta do curve para as duas acabarem
    # juntas (pbio_trajectory_stretch). Sem isso o gêmeo acabava a distância
    # com o rumo a ~10 graus do fim (x=62,9 y=-7,0 rumo=82).
    robo = _robo_parado(4, bitola_mm=bitola)
    t, m = robo.tbr, robo.mundo
    assert t.andar(47, t.RAPIDO, parar=False)
    t0 = m.t
    assert t.curva(12, 90)
    x, y, rumo = t.posicao()
    assert abs(x - 59.0) < 1.5 and abs(y + 10.6) < 1.5, (x, y)
    assert abs(rumo - 90.8) < 2.0, rumo
    assert abs(m.t - t0 - 820) < 120, m.t - t0


@pytest.mark.parametrize("atraso", [0, 60, 120])
def teste_curvas_emendadas_terminam_no_rumo(atraso):
    # Mesa, 26/11 (m213): curva(parar=False) + andar(parar=False) + curva.
    # O comando seguinte a uma curva emendada parte do rumo em que o robô
    # está; se ele chega atrasado (aqui, `atraso` ms a 200 graus/s), o erro
    # ficava até o fim (parou a 21 graus do rumo e o HOLD segurava o erro).
    robo = _robo_parado(4)
    t, m = robo.tbr, robo.mundo
    th0 = m.theta
    assert t.curva(6.4, 90, parar=False)
    m.avancar(atraso)
    assert t.andar(5.5, 220, parar=False)
    assert t.curva(6.4, -90)
    # 2,0 e não 1,5: o giro que crava o fim da emenda é curto (não espera
    # assentar) com resíduo de até 12 graus, e o HOLD termina de puxar depois.
    assert abs(_norm(m.theta - th0)) < 2.0, m.theta - th0
    assert abs(t.rumo()) < 2.0
    # A referência do firmware ficou cravada no alvo: o giro seguinte acerta.
    assert t.virar_para(90)
    m.avancar(300)
    assert abs(_norm(m.theta - th0 - 90)) < 1.5, m.theta - th0


@pytest.mark.parametrize("residuo", [5, 7, 11])
def teste_cravar_encostado_nao_trava_e_a_re_seguinte_anda(residuo):
    # M3 na M8 (09/12): o robô para encostado (parede) com o rumo empurrado
    # (batente), e o giro que crava o fim da emenda não gira. Antes: "travado"
    # depois de 0,8 s, rodas soltas, e os comandos seguintes "NAO andou".
    robo = _robo_parado(4)
    t, m = robo.tbr, robo.mundo
    t.virar_para(-40)
    t.curva(12, 40, parar=False)
    t.andar(10, parar=False)
    m.p.parede_x = m.x + 115.0          # encosta a ~11,5 dos 12 cm
    m.p.batente_rumo = 0.3              # não passa do rumo ~0
    n = len(m.log)
    assert t.andar_no_rumo(12, residuo)
    giros = [l[1] for l in m.log[n:] if l[1].startswith("@G,")]
    assert len(giros) == 1 and giros[0].endswith(",1"), giros
    assert int(giros[0].split(",")[4]) < 350, giros
    assert not [l[1] for l in m.log[n:] if "travado" in l[1]]
    # Sai de ré da missão: anda, e corrige o rumo andando.
    m.p.parede_x = math.inf
    m.p.batente_rumo = math.inf
    assert t.andar(-4, parar=False)
    assert t.andar(-12)
    m.avancar(300)
    assert abs(t.rumo() - residuo) < 2.0, t.rumo()


def teste_cravar_com_residuo_grande_continua_giro_comum():
    # Acima de 12 graus o giro de cravar espera assentar, como sempre.
    robo = _robo_parado(4)
    t, m = robo.tbr, robo.mundo
    t._ref_solta = True
    t._alvo = t._alvo + 30
    assert t._cravar()
    m.avancar(200)
    assert abs(m.theta - 30) < 1.5, m.theta


@pytest.mark.parametrize("de_re", [True, False])
def teste_voltar_base_em_arco(de_re):
    # Um arco só, tangente ao rumo atual, que passa pela origem (m213, 26/11).
    robo = _robo_parado(4)
    t, m = robo.tbr, robo.mundo
    x0, y0 = m.x, m.y
    assert t.andar(13 if de_re else -13)
    assert t.virar_para(90)
    assert t.andar(20 if de_re else -20)
    assert t.virar_para(0)
    assert t.voltar_base(de_re=de_re, arco=True)
    assert math.hypot(m.x - x0, m.y - y0) < 20, (m.x - x0, m.y - y0)
    x, y, _ = t.posicao()
    assert math.hypot(x, y) < 1.5, (x, y)


def teste_anexo_por_segundos_ate_travar():
    # Fim de curso a 200 graus, a 400 graus/s: bate em 0,5 s. Sem ate_travar o
    # movimento gasta os 2 s inteiros; com ele, acaba logo depois de bater.
    robo = _robo_parado(10)
    t, m = robo.tbr, robo.mundo
    motor = [a for a in t._anexos if a.nome == "anexo2"][0].motor
    a0 = t.angulo_anexo("anexo2")
    motor.batente = (a0 - 200, a0 + 200)
    t0 = m.t
    assert t.anexo("anexo2", segundos=2, vel=400, ate_travar=True)
    assert 500 <= m.t - t0 < 900, m.t - t0
    assert abs(t.angulo_anexo("anexo2") - a0 - 200) < 2
    t0 = m.t
    assert t.anexo("anexo2", segundos=-2, vel=400)
    assert m.t - t0 >= 2000, m.t - t0
    # Sem bater em nada, o ate_travar não corta o movimento.
    motor.batente = None
    t0 = m.t
    assert t.anexo("anexo2", segundos=1, vel=400, ate_travar=True)
    assert m.t - t0 >= 1000, m.t - t0
    with pytest.raises(ValueError):
        t.anexo("anexo2", 90, ate_travar=True)


def teste_maximo_em_andar_e_anexo():
    robo = _robo_parado(11)
    t, m = robo.tbr, robo.mundo
    assert t.andar(20, t.MAXIMO)
    assert t.andar(segundos=0.5, vel=t.MAXIMO)
    a0 = t.angulo_anexo("anexo2")
    assert t.anexo("anexo2", 90, t.MAXIMO)
    assert abs(t.angulo_anexo("anexo2") - a0 - 90) < 10
    a1 = t.angulo_anexo("anexo2")
    assert t.anexo("anexo2", segundos=0.5, vel=t.MAXIMO)
    assert t.angulo_anexo("anexo2") - a1 > 100


# --- virar_para(sem_re=True): gira sem nenhuma roda andar para trás ------------
def _vigiar_rodas(m):
    # Quanto cada roda RECUOU (mm), no pior momento, desde agora. Mede a roda
    # (não a pose): um giro no lugar termina na mesma pose com a roda de dentro
    # tendo andado para trás.
    mm = math.pi * m.p.roda_mm / 360.0
    ini = {k: m.roda[k][0] for k in m.roda}
    re = {k: 0.0 for k in m.roda}
    passo = m._passo

    def vigiado(dt):
        passo(dt)
        for k in re:
            re[k] = max(re[k], (ini[k] - m.roda[k][0]) * mm)
    m._passo = vigiado
    return re


@pytest.mark.parametrize("alvo", [-40, 40, 90, -135])
def teste_virar_para_sem_re_nenhuma_roda_recua(alvo):
    robo = _robo_parado(3)
    t, m = robo.tbr, robo.mundo
    assert t.andar(10)
    e0, th0, n = (m.x, m.y), m.theta, len(m.log)
    re = _vigiar_rodas(m)
    assert t.virar_para(alvo, sem_re=True) is True
    m.avancar(300)
    assert max(re.values()) < 2.0, re
    assert abs(_norm(m.theta - th0 - alvo)) < 1.5, m.theta
    assert abs(t.rumo() - alvo) < 1.5
    # O meio do eixo avança a corda do arco de raio meia bitola + folga.
    raio = robo.config.BITOLA_MM / 2.0 + robo.config.GIRO_SEM_RE_FOLGA_MM
    corda = 2 * raio * math.sin(math.radians(abs(alvo)) / 2)
    assert abs(math.hypot(m.x - e0[0], m.y - e0[1]) - corda) < 6.0
    assert any(l[1].startswith("@G,") for l in m.log[n:])


def teste_virar_para_comum_recua_a_roda_de_dentro():
    # O contraste que justifica o sem_re: no giro no lugar de 40 graus a roda
    # de dentro anda ~4,5 cm para trás.
    robo = _robo_parado(3)
    t, m = robo.tbr, robo.mundo
    assert t.andar(10)
    re = _vigiar_rodas(m)
    assert t.virar_para(-40) is True
    assert max(re.values()) > 30.0, re


def teste_virar_para_sem_re_com_as_rodas_soltas_nao_firma_girando():
    # Rodas soltas e o robô 10 graus fora do rumo desejado: o arco sai do rumo
    # medido, sem o giro no lugar de firmar.
    robo = _robo_parado(3)
    t, m = robo.tbr, robo.mundo
    assert t.virar_para(10)
    t.parar_tudo()
    m.avancar(300)
    t._alvo = t._alvo - 10
    re = _vigiar_rodas(m)
    assert t.virar_para(50, sem_re=True) is True
    m.avancar(300)
    assert max(re.values()) < 2.0, re
    assert abs(t.rumo() - 50) < 1.5


def teste_virar_para_sem_re_ja_no_rumo_nao_anda():
    robo = _robo_parado(3)
    t, m = robo.tbr, robo.mundo
    assert t.virar_para(0)
    e0 = (m.x, m.y)
    assert t.virar_para(0, sem_re=True) is True
    assert math.hypot(m.x - e0[0], m.y - e0[1]) < 2.0


def teste_virar_para_sem_re_com_parede_devolve_false():
    robo = _robo_parado(4, parede_x=20.0)
    t, m = robo.tbr, robo.mundo
    assert t.virar_para(90, sem_re=True) is False
    assert any("giro sem re" in l[1] for l in m.log)


def teste_virar_para_sem_re_com_centro_e_erro():
    robo = _robo_parado(1)
    with pytest.raises(ValueError):
        robo.tbr.virar_para(90, centro=True, sem_re=True)


@pytest.mark.parametrize("graus", [2, -3])
def teste_giro_curto_nao_espera_assentar_e_a_reta_corrige(graus):
    # Robô da Final, 7-8/12: parado, o HOLD não vencia 1,4-3,9 graus de atrito
    # e cada resíduo gastava 0,5-1,3 s sem o robô se mexer. O giro curto só
    # espera a trajetória do firmware chegar ao alvo (o rumo segurado É o
    # alvo) e a reta seguinte corrige andando.
    for semente in range(3):
        robo = _robo_parado(semente, motor_estatica=150)
        t, m = robo.tbr, robo.mundo
        t0 = m.t
        assert t.virar_para(graus) is True
        assert m.t - t0 < 250, (semente, m.t - t0)
        assert t._segura is True
        assert abs(_ref_rumo(t) - (t._alvo)) < 0.05, (_ref_rumo(t), t._alvo)
        assert t.andar(30) is True
        assert abs(_norm(m.theta - graus)) < 1.5, (semente, m.theta)
        assert not any("travado" in l[1] or "NAO andou" in l[1] for l in m.log)


@pytest.mark.parametrize("cm", [20, -12])
def teste_reta_que_chega_com_o_rumo_fora_nao_espera_o_done(monkeypatch, cm):
    # Logs de 7-8/12: em 30% das retas o rumo terminava a 1 grau ou mais (o
    # HOLD parado não vence o atrito), o db.done() do firmware ficava falso e
    # a reta só saía em teorico + 300 ms, ~150 ms a mais. Parada a até
    # TOL_RETA_MM da distância final é chegar.
    robo = _robo_parado(3)
    t, m = robo.tbr, robo.mundo
    monkeypatch.setattr(t.db._c, "done", lambda: False)
    t0 = m.t
    assert t.andar(cm) is True, [l[1] for l in m.log[-4:]]
    ideal = abs(cm) * 10.0 / t.config.VEL_NORMAL * 1000 + t.config.VEL_NORMAL * 1000.0 / t.config.ACEL_RETA
    assert m.t - t0 < ideal + 150, (m.t - t0, ideal)


@pytest.mark.parametrize("alvo, ok", [(160, False), (148, True)])
def teste_anexo_parado_antes_do_alvo_nao_espera_o_stalled(alvo, ok):
    # 07/12: anexo("anexo2", 160) parava no fim de curso em 145 e esperava
    # 1,2-2,5 s (stalled() do firmware + 700 ms, ou o teto). Parado por
    # ANEXO_PRESO_MS: a até ANEXO_PERTO do alvo chegou, mais longe travou.
    robo = _robo_parado(3)
    t, m = robo.tbr, robo.mundo
    t._anexos[1].motor.batente = (-1000, 145)
    t0 = m.t
    assert t.anexo("anexo2", alvo) is ok
    assert m.t - t0 < 700, m.t - t0
    assert any(("travado em 145" in l[1]) for l in m.log) is (not ok)


# ----------------------------------------------------------------------
# Vigia de desvio de rota (tbr._desvio, desvios(), exigir_rota())
def _desvios_no_log(m):
    return [l[1] for l in m.log if l[1].startswith("@W,desvio")]


def teste_desvio_reta_que_bate_no_meio():
    robo = _robo_parado(4, parede_x=100.0)          # parede a 10 cm, reta de 30
    t, m = robo.tbr, robo.mundo
    assert t.desvios() == 0
    assert t.andar(30) is False
    assert t.desvios() == 1
    assert _desvios_no_log(m) == ["@W,desvio andar encostou"]


def teste_desvio_reta_que_para_ok_antes_do_fim():
    # Perto do fim a reta curta "assenta" encostada antes da vigia de
    # progresso e sai ok (M5, 08/12: 11,2 de 13,55 cm): quem acusa é a distância.
    robo = _robo_parado(4, parede_x=125.0)
    t, m = robo.tbr, robo.mundo
    t.andar(15)
    assert t.desvios() == 1, [l[1] for l in m.log][-6:]
    r = [l[1] for l in m.log if l[1].startswith("@R,")][-1].split(",")
    if r[8] == "1":
        assert _desvios_no_log(m)[0].startswith("@W,desvio andar andou 12.")
    # A menos de DESVIO_CM do fim não é desvio: é a folga normal de uma reta.
    robo = _robo_parado(4, parede_x=140.0)
    robo.tbr.andar(15)
    assert robo.tbr.desvios() == 0


def teste_desvio_giro_travado_mas_nao_o_virar_ate_travar():
    robo = _robo_parado(4, batente_rumo=40.0)
    t, m = robo.tbr, robo.mundo
    assert t.virar_ate_travar(90) is True           # encostar é o esperado
    assert t.desvios() == 0
    assert t.virar_para(90) is False
    assert t.desvios() == 1
    assert _desvios_no_log(m) == ["@W,desvio giro travado"]


def _empurrar_no_fim(robo, graus, depois_de_mm):
    """Um empurrão de `graus` no rumo quando a reta em curso passa de `depois_de_mm`."""
    t, m = robo.tbr, robo.mundo
    d0 = t.db.distance()
    feito = []

    def gancho():
        if not feito and t.db.distance() - d0 >= depois_de_mm:
            feito.append(1)
            m.manusear(graus, 60)

    t._gancho = gancho


def teste_desvio_rumo_empurrado_numa_reta_que_passa():
    robo = _robo_parado(4)
    t, m = robo.tbr, robo.mundo
    _empurrar_no_fim(robo, 25.0, 385)
    assert t.andar_no_rumo(40, 0, parar=False) is True      # o passo sai "ok"
    t._gancho = None
    r = [l[1] for l in m.log if l[1].startswith("@R,")][-1].split(",")
    assert r[8] == "1" and abs(float(r[7])) > robo.config.DESVIO_RUMO, r
    assert t.desvios() == 1
    assert _desvios_no_log(m)[0].startswith("@W,desvio andar_no_rumo com o rumo")
    t.parar_tudo()


def teste_desvio_sem_alarme_falso_numa_saida_normal():
    for semente in range(4):
        robo = _robo_parado(semente)
        t, m = robo.tbr, robo.mundo
        t.andar(30, t.RAPIDO, parar=False)
        t.curva(15, 60)
        t.andar_no_rumo(20, 60, parar=False)
        t.andar_no_rumo(20, 30)                     # emenda em arco
        t.virar_para(-45)
        t.andar(-25)
        t.curva(20, 40, parar=False)
        t.andar(15)                                 # depois de curva solta
        t.ir_para(10, 5)
        t.voltar_base(de_re=True)
        assert t.desvios() == 0, (semente, _desvios_no_log(m))
        assert not _desvios_no_log(m)


def teste_desvio_desligado_no_config():
    robo = _robo_parado(4, config={"DESVIO_VIGIA": False}, parede_x=100.0)
    t, m = robo.tbr, robo.mundo
    t.exigir_rota()
    assert t.andar(30) is False                     # sem vigia nem a exceção sai
    assert t.desvios() == 0 and not _desvios_no_log(m)


def teste_exigir_rota_levanta_para_e_deixa_o_estado_limpo():
    robo = _robo_parado(4, parede_x=100.0)
    t, m = robo.tbr, robo.mundo
    t.exigir_rota()
    with pytest.raises(t.Desvio, match="andar encostou"):
        t.andar(30)
    assert t._nivel == 0 and not t._segura and not t._passando
    assert t.db.distance_control.limits()[2] == t._TORQUE_DIST
    # A linha T do passo sai mesmo com a exceção, e a saída pode seguir.
    assert any(l[1].startswith("T ") and "andar(30)" in l[1] for l in m.log)
    t.exigir_rota(False)
    assert t.andar_no_rumo(-8, 0) is True
    assert abs(t.rumo()) < 2.0


def teste_exigir_rota_para_a_reta_que_ainda_andava():
    robo = _robo_parado(4)
    t, m = robo.tbr, robo.mundo
    t.exigir_rota()
    _empurrar_no_fim(robo, 25.0, 385)
    with pytest.raises(t.Desvio, match="com o rumo"):
        t.andar_no_rumo(40, 0, parar=False)
    t._gancho = None
    assert not t._passando and not t._segura
    # Parou e segura ali (o DriveBase segurando não é "coast"), sem seguir a reta.
    m.avancar(300)
    assert "coast" not in {r[2] for r in m.roda.values()}
    x0 = m.x
    m.avancar(500)
    assert abs(m.x - x0) < 1.0
    assert m.x < 420.0


def teste_largar_zera_os_desvios_e_o_exigir_rota():
    robo = _robo_parado(4, parede_x=100.0)
    t = robo.tbr
    t.andar(30)
    t.exigir_rota()
    assert t.desvios() == 1 and t._exigir
    t.largar()
    assert t.desvios() == 0 and not t._exigir


def teste_menu_desvio_nao_capturado_acaba_a_saida_e_segura_os_anexos():
    def tabela(t):
        def saida():
            t.anexo("anexo1", 90)
            t.exigir_rota()
            t.andar(30)
            t.andar(-30)                # não chega aqui
        return (("X", saida),)

    robo = _rodar_menu(tabela, [(3000, 3060)], parede_x=100.0)
    t = robo.tbr
    log = [l[1] for l in robo.mundo.log]
    assert any(l.startswith("DESVIO na saida 1: andar encostou") for l in log), log[-10:]
    fim = [l for l in log if l.startswith("@S,fim")][0].split(",")
    assert fim[5] == "0" and fim[8:] == ["desvio", "1"]
    assert t._anexos[0].motor.modo == "hold"            # como no botão central
    assert not t._exigir
    d = analisar.ler_texto("\n".join(log))
    assert d.saidas[0]["motivo"] == "desvio" and d.saidas[0]["n_desvios"] == 1


def teste_menu_desvio_capturado_a_saida_segue():
    def tabela(t):
        def saida():
            t.exigir_rota()
            try:
                t.andar(30)
            except t.Desvio:
                t.exigir_rota(False)
                t.andar_no_rumo(-5, 0)
        return (("X", saida),)

    robo = _rodar_menu(tabela, [(3000, 3060)], parede_x=100.0)
    log = [l[1] for l in robo.mundo.log]
    fim = [l for l in log if l.startswith("@S,fim")][0].split(",")
    assert fim[5] == "1" and fim[8:] == ["ok", "1"]
    assert not any(l.startswith("DESVIO na saida") for l in log)


def teste_menu_botao_central_continua_abortada():
    def tabela(t):
        return (("X", lambda: t.andar(200, t.LENTO)),)

    robo = _rodar_menu(tabela, [(3000, 3060), (5000, 5060)])
    log = [l[1] for l in robo.mundo.log]
    assert any(l.startswith("ABORTADA pelo botao central") for l in log)
    fim = [l for l in log if l.startswith("@S,fim")][0].split(",")
    assert fim[5] == "0" and fim[8:] == ["abortada", "0"]


# ----------------------------------------------------------------------
# Largada corrigida (largar(nominal, esperado), config.LARGADA_CORRIGE)
def _largado(torto, esperado, config=None, semente=3):
    """Robô com a referência da mesa fixada em 0, depois pego e solto `torto`
    graus fora dela. Devolve (robo, o que largar(None, esperado) devolveu)."""
    robo = novo_robo(Parametros(), semente=semente, config=config or {})
    t, m = robo.tbr, robo.mundo
    m.avancar(2000)
    assert t.largar() is True               # 1ª largada: fixa a referência
    t.parar_tudo()
    m.manusear(torto, 1500, theta=torto)
    m.avancar(1500)
    return robo, t.largar(None, esperado)


def _giros(m):
    return [l[1] for l in m.log if l[1].startswith("@G,")]


def _linha_largada(m):
    return [l[1] for l in m.log if l[1].startswith(("Largada", "AVISO: largada"))][-1]


def teste_largada_dentro_da_faixa_fica_como_sempre():
    for esperado in (None, 0):
        robo, novo = _largado(1.5, esperado)
        t, m = robo.tbr, robo.mundo
        assert novo is True
        assert abs(t.rumo()) < 0.01 and abs(t.rumo_mesa()) < 0.01
        assert not _giros(m)                        # não girou
        assert "CORRIGE" not in _linha_largada(m)
        assert abs(m.theta - 1.5) < 0.3             # ficou onde a mão pôs


def teste_largada_torta_o_robo_gira_ate_o_rumo_de_costume():
    for torto in (5.0, -3.2, 7.4):
        robo, novo = _largado(torto, 0)
        t, m = robo.tbr, robo.mundo
        m.avancar(300)
        assert novo is True
        assert "CORRIGE %+d" % round(torto) in _linha_largada(m), _linha_largada(m)
        assert len(_giros(m)) == 1
        assert abs(m.theta) < 1.0, (torto, m.theta)         # reto de verdade
        assert abs(t.rumo()) < 1.0
        # A referência renovada é a do lugar de costume: a largada seguinte,
        # bem colocada, lê ~0 e não corrige.
        t.parar_tudo()
        m.manusear(-m.theta, 800, theta=0.0)
        m.avancar(1000)
        d = t.desvio_largada()
        assert abs(d[0]) < 1.0, (torto, d)


def teste_largada_com_esperado_da_m5():
    # 08/12, 17h10: a M5 lia -10,5 quando o normal depois da M3 é -4.
    robo, novo = _largado(-10.5, -4)
    t, m = robo.tbr, robo.mundo
    m.avancar(300)
    assert "(o giroscopio via -10.5) CORRIGE -6" in _linha_largada(m), _linha_largada(m)
    assert abs(m.theta - (-4.0)) < 1.0, m.theta         # girou +6,5 (ao grau inteiro)
    assert abs(t.rumo()) < 1.0
    # Dentro da faixa da M5 (-2 a -6) não gira.
    for torto in (-2.6, -4.8, -5.9):
        robo, novo = _largado(torto, -4)
        assert not _giros(robo.mundo) and abs(robo.tbr.rumo()) < 0.01
        assert abs(robo.mundo.theta - torto) < 0.3


def teste_largada_torta_demais_avisa_e_nao_gira():
    robo, novo = _largado(-13.0, -4)                    # 9 graus do esperado
    t, m = robo.tbr, robo.mundo
    assert novo is False
    assert _linha_largada(m).startswith("AVISO: largada -9.0 graus fora de -4: sem compensar")
    assert not _giros(m)
    assert abs(t.rumo()) <= 0.5
    # Com o esperado, -10,5 entra no limite; sem ele continua fora, como hoje.
    robo, novo = _largado(-10.5, None)
    assert novo is False and not _giros(robo.mundo)
    assert _linha_largada(robo.mundo).startswith("AVISO: largada -10.5 graus fora de 0")


def teste_largada_corrigida_desligada_no_config():
    robo, novo = _largado(5.0, 0, config={"LARGADA_CORRIGE": 0})
    t, m = robo.tbr, robo.mundo
    assert novo is True and not _giros(m)
    assert "CORRIGE" not in _linha_largada(m)
    assert abs(t.rumo()) < 0.01 and abs(m.theta - 5.0) < 0.3
    # Desligada, o esperado não entra nem no limite do aviso.
    robo, novo = _largado(-10.5, -4, config={"LARGADA_CORRIGE": 0})
    assert novo is False


def teste_largada_sem_referencia_ignora_o_esperado():
    robo = novo_robo(Parametros(), semente=3)
    t, m = robo.tbr, robo.mundo
    m.avancar(2000)
    assert t.largar(None, -4) is True
    assert not _giros(m) and abs(t.rumo()) < 0.01 and abs(t.rumo_mesa()) < 0.01


def teste_largada_corrigida_a_saida_anda_reta():
    # Depois da correção a 1ª reta sai no rumo da saída, não no da mão.
    robo, _ = _largado(6.0, 0)
    t, m = robo.tbr, robo.mundo
    x0, y0 = m.x, m.y
    assert t.andar(60)
    m.avancar(200)
    assert abs(m.theta) < 1.0
    assert abs(m.y - y0) < 12.0, m.y - y0               # mm; sem corrigir seriam ~63
    assert t.desvios() == 0


def teste_menu_largada_corrigida_mira_e_relargada():
    def tabela(t):
        return (("A", lambda: None), ("B", lambda: t.andar(5), None, -4))

    luzes = []

    def roteiro(robo):
        t, m = robo.tbr, robo.mundo

        def fins():
            return sum(1 for l in m.log if l[1].startswith("@S,fim"))

        def espera(ms):
            fim = m.t + ms
            while m.t < fim:
                yield False

        def aperta():
            n, fim = fins(), m.t + 60
            while m.t < fim:
                yield True
            while fins() == n:
                yield False

        def mao(theta):
            # a mão põe o robô no rumo `theta` (verdadeiro) e a luz é lida parada
            m.manusear(theta - m.theta, 800, theta=theta)
            yield from espera(1500)
            luzes.append(str(t.hub.light.ultimo[1][0]))

        # No gêmeo o giroscópio só "para" com todos os motores soltos, e o menu
        # deixa os anexos em hold entre saídas: aqui interessa só o desvio.
        t.hub.imu.stationary = lambda: True
        yield from espera(3000)
        yield from aperta()             # A fixa a referência; o menu vai para a B
        yield from mao(-4.5)            # B no lugar de costume depois da A: -4
        yield from aperta()
        yield from mao(m.theta + 0.5)   # relargada: a conta é contra a própria B
        yield from aperta()
        yield from mao(m.theta + 13.0)  # torto demais
        yield from mao(m.theta - 7.0)   # a 6 graus: o robô corrige
        yield from aperta()
        yield from espera(200)

    robo = _rodar_menu(tabela, None, roteiro=roteiro)
    log = [l[1] for l in robo.mundo.log]
    assert [c.split(".")[-1] for c in luzes] == ["GREEN", "GREEN", "RED", "YELLOW"], luzes
    largadas = [l for l in log if l.startswith(("Largada", "AVISO: largada"))]
    assert len(largadas) == 4, largadas
    assert "fixada" in largadas[0]
    assert "(o giroscopio via -4.5)" in largadas[1] and "CORRIGE" not in largadas[1]
    assert "CORRIGE" not in largadas[2] and "AVISO" not in largadas[2], largadas[2]
    assert largadas[3].endswith("CORRIGE +6"), largadas[3]
    fins = [l.split(",") for l in log if l.startswith("@S,fim")]
    assert [f[5] for f in fins] == ["1", "1", "1", "1"]
    # A correção aparece como um passo da saída, antes do andar(5).
    ts = [l for l in log if l.startswith("T ")]
    assert "virar_para(0)" in ts[-2] and "andar(5)" in ts[-1], ts[-3:]


def teste_menu_abortar_no_giro_da_largada_corrigida_volta_ao_menu():
    def tabela(t):
        return (("A", lambda: None), ("B", lambda: t.andar(5), None, 0))

    def roteiro(robo):
        t, m = robo.tbr, robo.mundo

        def espera(ms, botao=False):
            fim = m.t + ms
            while m.t < fim:
                yield botao

        yield from espera(3000)
        yield from espera(60, True)
        yield from espera(1500)
        m.manusear(7.0, 800, theta=m.theta + 7.0)
        yield from espera(1500)
        yield from espera(60, True)     # larga a B: começa a girar para corrigir
        yield from espera(1500)

    # O central apertado DURANTE o giro de correção aborta a saída.
    def roteiro_com_aborto(robo_):
        m = robo_.mundo
        original = m.avancar
        estado = {"n": 0}

        def avancar(ms):
            original(ms)
            if any("CORRIGE" in l[1] for l in m.log) and estado["n"] < 40:
                estado["n"] += 1
                m.botoes = {robo_.tbr.Button.CENTER}
        m.avancar = avancar
        yield from roteiro(robo_)

    robo = _rodar_menu(tabela, None, roteiro=roteiro_com_aborto)
    log = [l[1] for l in robo.mundo.log]
    assert any(l.startswith("ABORTADA pelo botao central") for l in log), log[-8:]
    fim = [l.split(",") for l in log if l.startswith("@S,fim")][-1]
    assert fim[2] == "2" and fim[5] == "0" and fim[8] == "abortada"
    assert not any("ERRO na saida" in l for l in log)


# ----------------------------------------------------------------------
# Vigia de derrapagem (config.DERRAPA): rodas virando e o robô não.
# Piso liso do gêmeo: tração estática baixa, cinética ainda menor e um arrasto
# contra o giro (apoio e carga raspando), como o robô da Final em 09/12.
_LISO = dict(bitola_mm=130.0, alfa_tracao=900.0, alfa_patinando=300.0, arrasto_giro=250.0)
_SEM_VIGIA = {"DERRAPA": (0, 150, 8.0, 0.4, 0.7, 250, 30, 15)}


def _derrapadas(m):
    return [l[1] for l in m.log if l[1].startswith("@W,derrapou")]


@pytest.mark.parametrize("semente", range(6))
def teste_derrapagem_nao_dispara_em_piso_bom(semente):
    # Robôs sorteados (atrito, folga, escala do giroscópio diferentes), sem o
    # modelo de patinagem: giros, curvas, emendas e ré nos dois perfis.
    # Nas sementes ímpares, com a bitola EFETIVA do robô da Final (rotina B,
    # 14/11: 153,77 contra os 130 do config): girando, as rodas já viram ~18%
    # a mais que o robô sem que isso seja derrapagem.
    import dataclasses
    import random
    p = Parametros().sortear(random.Random(900 + semente))
    if semente % 2:
        p = dataclasses.replace(p, bitola_mm=153.77)
    robo = novo_robo(p, semente=semente)
    t, m = robo.tbr, robo.mundo
    m.avancar(1500)
    t.zerar_rumo()
    for perfil in (t.PRECISO, t.RELAMPAGO):
        t.modo_giro(perfil)
        t.virar_para(90)
        t.virar_para(-90)
        t.curva(12, 90)
        t.andar(-20, t.RAPIDO, parar=False)
        t.curva(-8, -120, parar=False)
        t.curva(-8, -60, t.LENTO)
        t.curva(25, 40, parar=False)
        t.andar(10)
        t.girar(180)
    assert _derrapadas(m) == []


@pytest.mark.parametrize("perfil", ["preciso", "relampago"])
def teste_derrapagem_no_giro_reemite_mais_devagar_e_chega(perfil):
    def girar(config):
        robo = _robo_parado(4, config=config, **_LISO)
        t, m = robo.tbr, robo.mundo
        t.modo_giro(perfil)
        ok = t.virar_para(90)
        m.avancar(300)
        return robo, ok

    sem, _ = girar(_SEM_VIGIA)
    com, ok = girar(None)
    t, m = com.tbr, com.mundo
    assert ok and _derrapadas(m), [l[1] for l in m.log][-6:]
    assert _derrapadas(sem.mundo) == []
    assert abs(m.theta - 90) < 1.5, m.theta
    # As rodas patinam bem menos do que sem a vigia.
    assert m.patinou_graus < sem.mundo.patinou_graus / 3, (m.patinou_graus,
                                                           sem.mundo.patinou_graus)
    # Depois do giro, velocidades e ganhos voltam aos da saída.
    assert t._cfg[2:] == [t._perfis[perfil][7], t._perfis[perfil][8]]
    assert t._aplicado == perfil


def _derrapou_em_curva(m):
    # Cada "@W,derrapou" sai dentro de um movimento, antes da linha dele: @G
    # num giro parado, @R num curva.
    linhas = [l[1] for l in m.log]
    fora = []
    for i, l in enumerate(linhas):
        if l.startswith("@W,derrapou"):
            dono = next((x for x in linhas[i:] if x.startswith(("@G,", "@R,"))), "")
            if not dono.startswith("@G,"):
                fora.append((l, dono))
    return fora


def teste_curva_nao_tem_vigia_de_derrapagem():
    # A vigia solta as rodas, e num arco o robô segue RETO enquanto isso
    # (09/12: a Coleta 1 andou 24 cm num arco de 17 e a M5 passou 4 cm na M7).
    # Ela vale só nos giros parados: no piso liso o arco não a dispara,
    # emendado ou parando. (O giro parado que acerta o rumo depois de um arco
    # que derrapou continua com ela.)
    robo = _robo_parado(4, **_LISO)
    t, m = robo.tbr, robo.mundo
    t.andar(-25, t.RAPIDO, parar=False)
    t.curva(-8, -120, parar=False)
    t.curva(-8, -60, t.LENTO)
    m.avancar(300)
    assert _derrapou_em_curva(m) == []
    assert len([l for l in m.log if l[1].startswith("@R,") and l[1].endswith(",curva")]) == 2
    robo = _robo_parado(4, **dict(_LISO, alfa_tracao=700.0))
    robo.tbr.curva(8, 120)
    assert _derrapou_em_curva(robo.mundo) == []


def teste_derrapagem_nao_dispara_depois_de_passar_do_alvo():
    # M5, 09/12 17h24: o robô passou 43 graus do alvo, as rodas freavam de
    # volta e a vigia as soltou; ele seguiu girando até 99 graus além. A
    # vigia só vale ANTES do alvo. Aqui um empurrão no meio do giro (piso
    # liso) joga o robô para além dos 90: nenhum "derrapou" pode sair com o
    # resto negativo (robô já além do alvo).
    robo = _robo_parado(4, **_LISO)
    t, m = robo.tbr, robo.mundo
    feito = []
    avancar = m.avancar

    def com_empurrao(ms):
        avancar(ms)
        if not feito and m.theta >= 40:
            feito.append(1)
            m.w += 500

    m.avancar = com_empurrao
    t.virar_para(90)
    m.avancar = avancar
    assert feito and m.theta > 150, m.theta          # passou mesmo do alvo
    alem = [l for l in _derrapadas(m) if l.startswith("@W,derrapou a -")]
    assert alem == [], _derrapadas(m)


def teste_derrapagem_desiste_depois_das_reducoes():
    # Piso sem tração nenhuma para girar: reduz DERRAPA[0] vezes e a tentativa
    # seguinte vai até o fim pelo caminho antigo (teto ou travado), sem laço.
    robo = _robo_parado(4, bitola_mm=130.0, alfa_tracao=300.0, alfa_patinando=100.0,
                        arrasto_giro=250.0)
    t, m = robo.tbr, robo.mundo
    t0 = m.t
    assert t.virar_para(90) is False
    assert len(_derrapadas(m)) == robo.config.DERRAPA[0]
    assert any("giro para 90: t" in l[1] for l in m.log), [l[1] for l in m.log][-5:]
    assert m.t - t0 < 6000


def teste_robo_travado_no_batente_nao_e_derrapagem():
    # Rodas paradas contra o batente: é "travado", como antes.
    robo = _robo_parado(4, batente_rumo=30.0)
    t, m = robo.tbr, robo.mundo
    assert t.virar_para(90) is False
    assert _derrapadas(m) == []
