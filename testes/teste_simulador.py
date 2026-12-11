"""O simulador roda as saídas e a geometria do tbr falso (v3) está certa."""

import pytest

from ferramentas import simular
from ferramentas import tbr_falso as t


@pytest.fixture(autouse=True)
def _limpo():
    t.reiniciar()


def teste_todas_as_saidas_rodam():
    for nome, funcao in simular.carregar_saidas():
        _, _, erro = simular.simular_saida(nome, funcao)
        assert erro is None, "%s: %s" % (nome, erro)


@pytest.mark.parametrize("chamada", [
    lambda: t.andar_no_rumo(24, 358, 5, t.LENTO),   # a M2 com 358,5 em vez de 358.5
    lambda: t.andar_no_rumo(32, t.RAPIDO, -21),     # a M2 com rumo e vel trocados
    lambda: t.andar(10, 5),
    lambda: t.andar(10, t.NORMAL, 150),
    lambda: t.curva(30, 90, t.NORMAL, 150),
    lambda: t.curva(30, 90, -100),
    lambda: t.andar_com_forca(30, 358, 5),          # 358,5 em vez de 358.5
    lambda: t.andar("30"),
    lambda: t.virar_para(90, 5),                    # 90,5 em vez de 90.5
    lambda: t.virar_para(90, centro=60),            # 6,0 em vez de 6.0?
    lambda: t.andar_ate_travar(20, 5),
])
def teste_argumento_impossivel_e_recusado(chamada):
    # Compila e roda no hub, mas o robô não faria o que a equipe escreveu.
    with pytest.raises(ValueError, match="v[íi]rgula"):
        chamada()


def teste_velocidades_validas_passam():
    t.andar_no_rumo(24, 358.5, t.LENTO)
    t.andar_no_rumo(-7, 0, parar=False)
    t.andar(10, 40)
    t.curva(30, 90, t.RAPIDO, parar=False)
    t.virar_para(90, t.RELAMPAGO)
    t.girar(-45, t.PRECISO)


def teste_virar_para_no_centro_devolve_o_centro(monkeypatch):
    # Centro 6 cm à frente do eixo: depois de andar(20) ele está em (26, 0).
    # Girar no centro para o rumo 90 deixa o eixo 6 cm atrás dele, em (26, 6).
    monkeypatch.setitem(t._C, "GIRO_CENTRO_CM", 6.0)
    t.andar(20)
    t0 = t.tempo()
    t.virar_para(90, centro=True)
    x, y, r = t.posicao()
    assert abs(x - 26) < 1e-9 and abs(y - 6) < 1e-9 and r == 90
    assert t.odometro() == 20
    assert t.passos[-1][4] == "virar_para(90, centro)"
    com_centro = t.tempo() - t0
    t.reiniciar()
    t.andar(20)
    t0 = t.tempo()
    t.virar_para(90)
    assert com_centro > t.tempo() - t0          # as duas retinhas custam tempo
    assert t.posicao()[:2] == (20.0, 0.0)


def teste_virar_ate_travar_no_centro(monkeypatch):
    monkeypatch.setitem(t._C, "GIRO_CENTRO_CM", 6.0)
    t.andar(20)
    assert t.virar_ate_travar(90, centro=True) is False
    x, y, r = t.posicao()
    assert abs(x - 26) < 1e-9 and abs(y - 6) < 1e-9 and r == 90
    assert t.passos[-1][4] == "virar_ate_travar(90, centro)"


def teste_rumo_fracionario_vira_inteiro_com_aviso():
    t.virar_para(89.7)
    assert t.rumo() == 90
    assert any("arredondado" in p[4] for p in t.passos)


def teste_andar_para_leste():
    t.andar(30)
    x, y, r = t.posicao()
    assert (round(x, 6), round(y, 6), r) == (30, 0, 0)


def teste_rumo_90_e_sul():
    t.girar(90)
    t.andar(10)
    x, y, _ = t.posicao()
    assert abs(x) < 1e-9 and y == pytest.approx(-10)


def teste_virar_para_pelo_caminho_curto():
    t.girar(170)
    antes = t.tempo()
    t.virar_para(-170)
    assert t.rumo() == -170
    # +20 graus, não -340: o giro curto gasta pouco tempo
    assert t.tempo() - antes < 0.5


def teste_rumo_fica_entre_menos_180_e_180():
    for _ in range(4):
        t.girar(90)
    assert t.rumo() == 0
    t.virar_para(180)
    assert t.rumo() == 180


def teste_curva_a_direita():
    t.curva(20, 90)
    x, y, r = t.posicao()
    assert (x, y, r) == (pytest.approx(20), pytest.approx(-20), 90)


def teste_curva_a_esquerda():
    t.curva(20, -90)
    x, y, r = t.posicao()
    assert (x, y, r) == (pytest.approx(20), pytest.approx(20), -90)


def teste_curva_de_re_volta_ao_ponto():
    # A curva de ré desfaz a curva de frente: mesmo arco, sentido contrário.
    t.curva(20, 90)
    t.curva(-20, -90)
    x, y, r = t.posicao()
    assert (x, y, r) == (pytest.approx(0, abs=1e-9), pytest.approx(0, abs=1e-9), 0)


def teste_emenda_muda_o_rumo_em_arco_sem_girar_no_lugar():
    t.andar(20, parar=False)
    antes = t.tempo()
    t.andar_no_rumo(20, 30)
    x, y, r = t.posicao()
    assert r == 30
    # andou em arco: o fim fica entre a reta em 0 e a reta em 30 graus
    assert 20 + 20 * 0.866 < x < 40 and -10 < y < 0
    # e não gastou o tempo de um giro parado
    assert t.tempo() - antes < t._t_reta(20, t.NORMAL) + 0.01


def teste_ir_para_e_voltar_base():
    t.ir_para(40, 30)
    x, y, _ = t.posicao()
    # o giro vai ao grau inteiro, como no hub: chega a menos de 0,5 cm
    assert (x, y) == (pytest.approx(40, abs=0.5), pytest.approx(30, abs=0.5))
    t.voltar_base()
    x, y, _ = t.posicao()
    assert (x, y) == (pytest.approx(0, abs=0.5), pytest.approx(0, abs=0.5))


def teste_tempo_cresce_com_a_distancia():
    t.andar(10)
    curto = t.tempo()
    t.reiniciar()
    t.andar(100)
    assert t.tempo() > curto


def teste_relampago_gira_mais_rapido():
    t.virar_para(-180, t.RELAMPAGO)
    rapido = t.tempo()
    t.reiniciar()
    t.virar_para(-180, t.LENTO)
    assert t.tempo() > rapido
    assert t.rumo() == 180    # -180 e 180 são o mesmo rumo


def teste_modo_giro():
    t.modo_giro(t.RELAMPAGO)
    t.girar(90)
    relampago = t.tempo()
    t.reiniciar()
    t.girar(90)
    assert t.tempo() > relampago
    with pytest.raises(ValueError):
        t.modo_giro("turbo")


def teste_andar_no_rumo_segue_o_rumo_absoluto():
    t.girar(10)
    t.andar_no_rumo(20, 0)
    x, y, r = t.posicao()
    assert (x, y, r) == (pytest.approx(20), pytest.approx(0, abs=1e-9), 0)


def teste_andar_no_rumo_torto_gasta_o_giro():
    t.andar_no_rumo(20, 0)
    reto = t.tempo()
    t.reiniciar()
    t.andar_no_rumo(20, 90)
    assert t.tempo() > reto
    x, y, _ = t.posicao()
    assert abs(x) < 1e-9 and y == pytest.approx(-20)


def teste_andar_com_forca_segue_o_rumo():
    t.andar_com_forca(20)
    t.andar_com_forca(-5, 0, forca=80)
    x, y, r = t.posicao()
    assert (x, y, r) == (pytest.approx(15), pytest.approx(0, abs=1e-9), 0)
    t.andar_com_forca(10, 90)
    assert t.posicao()[1] == pytest.approx(-10)


def teste_anexos_pelo_nome():
    t.anexo_ir_para("anexo1", 90)
    t.anexo("anexo1", 30)
    t.anexo("anexo2", -45)
    assert (t.angulo_anexo("anexo1"), t.angulo_anexo("anexo2")) == (120, -45)
    with pytest.raises(ValueError, match="anexo deve ser"):
        t.anexo("garra", 10)


def teste_anexo_cm_so_em_anexo_linear():
    with pytest.raises(ValueError, match="linear"):
        t.anexo_cm("anexo1", 5)


def teste_recolher_refaz_o_zero():
    t.anexo("anexo1", -400)
    t.anexo("anexo2", 70)
    t.anexo_recolher("anexo1", esperar=False)
    t.anexo_recolher("anexo2")
    assert (t.angulo_anexo("anexo1"), t.angulo_anexo("anexo2")) == (0, 0)


def teste_sacudir_volta_ao_ponto_e_gasta_o_tempo():
    t.andar(10)
    antes = t.tempo()
    t.sacudir(2000)
    assert t.posicao() == (pytest.approx(10), pytest.approx(0, abs=1e-9), 0)
    assert t.tempo() - antes >= 2.0


def teste_anexo_em_paralelo_nao_gasta_tempo():
    t.anexo_ate_travar("anexo1", esperar=False)
    t.anexo("anexo2", 90, esperar=False)
    assert t.tempo() == 0


def teste_virar_para_sem_re_avanca_o_arco():
    # Giro sem ré para o rumo 90: arco de raio meia bitola + folga, para a
    # frente e para a direita (y negativo = sul).
    t.virar_para(90, sem_re=True)
    r = int(t._C["BITOLA_MM"] / 2.0 + t._C["GIRO_SEM_RE_FOLGA_MM"]) / 10.0
    x, y, rumo = t.posicao()
    assert abs(x - r) < 0.01 and abs(y + r) < 0.01 and rumo == 90
    assert t.passos[-1][4] == "virar_para(90, sem_re)"
    with pytest.raises(ValueError):
        t.virar_para(0, centro=True, sem_re=True)


def teste_sensibilidade_a_largada(capsys):
    # A 57,3 cm da largada, um grau torto desloca o ponto 1 cm.
    assert abs(simular.sensibilidade(57.2958, 0) - 1.0) < 1e-4
    assert abs(simular.sensibilidade(30, 40) - 50 * 0.0174533) < 1e-4
    assert simular.main([1]) == 0
    saida = capsys.readouterr().out
    assert "cm/°" in saida and "largada torta: até" in saida


def teste_vigia_de_desvio_no_duble():
    # No simulador o robô nunca desvia: o ramo de recuperação de uma saída só
    # roda na mesa.
    assert t.desvios() == 0
    t.exigir_rota()
    t.exigir_rota(False)
    assert issubclass(t.Desvio, Exception) and not issubclass(t.Desvio, t.SaidaAbortada)
    assert t.desvios() == 0
