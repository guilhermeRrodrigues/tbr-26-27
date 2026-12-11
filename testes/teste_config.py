"""Sanidade de hub/config.py (v3) e do formato de calibração (storage v2)."""

import ast
import struct

from ferramentas import HUB
from ferramentas.hubconfig import constantes

C = constantes()


def _cal():
    cal = {}
    for no in ast.parse((HUB / "calibracao.py").read_text(encoding="utf-8")).body:
        if isinstance(no, ast.Assign) and isinstance(no.targets[0], ast.Name):
            try:
                cal[no.targets[0].id] = ast.literal_eval(no.value)
            except ValueError:
                pass
    return cal


def teste_hubconfig_le_portas_dentro_de_tuplas():
    assert C["ANEXOS"][0][:3] == ("anexo1", "Port.A", "Direction.CLOCKWISE")


def teste_portas_nao_se_repetem():
    portas = [C["PORTA_RODA_DIR"], C["PORTA_RODA_ESQ"]]
    portas += [a[1] for a in C["ANEXOS"]]
    assert all(p.startswith("Port.") for p in portas), portas
    assert len(set(portas)) == len(portas), portas
    assert len(portas) <= 6


def teste_anexos_bem_declarados():
    assert "SENSORES" not in C
    assert len(C["ANEXOS"]) <= 4
    vistos = set()
    for nome, porta, sentido, tipo, graus_cm, curso in C["ANEXOS"]:
        assert nome not in vistos, nome
        vistos.add(nome)
        assert sentido.startswith("Direction."), sentido
        assert tipo in ("giro", "linear"), tipo
        if tipo == "linear":
            assert graus_cm > 0 and curso > 0, nome


def teste_rodas_espelhadas():
    # Um dos dois motores de tração é invertido para os dois empurrarem para a frente.
    assert C["SENTIDO_RODA_DIR"] != C["SENTIDO_RODA_ESQ"]


def teste_geometria_dentro_das_faixas():
    assert C["RODA_MIN"] <= C["RODA_MM"] <= C["RODA_MAX"]
    assert C["BITOLA_MIN"] <= C["BITOLA_MM"] <= C["BITOLA_MAX"]


def teste_velocidades_em_ordem():
    # ~520 mm/s é o limite do motor grande com roda de 60 mm; RAPIDO fica abaixo
    # de ~80% dele para sobrar folga de correção (pybricks support#1032).
    assert 0 < C["VEL_MIN"] < C["VEL_LENTO"] < C["VEL_NORMAL"] < C["VEL_RAPIDO"] <= 400
    assert C["VEL_FORCA"] <= 480


def teste_tolerancias_inteiras():
    # O firmware só aceita inteiros nas tolerâncias; 0 de posição = done() nunca.
    assert isinstance(C["TOL_RETA_MM"], int) and C["TOL_RETA_MM"] >= 1
    assert isinstance(C["TOL_RETA_VEL"], int) and C["TOL_RETA_VEL"] >= 1


def teste_perfis():
    campos = C["CAMPOS_PERFIL"]
    assert campos == ("kp", "ki", "kd", "zona", "taxa_i", "tol", "tol_v", "vel", "acel")
    for nome in ("PERFIL_PRECISO", "PERFIL_RELAMPAGO"):
        p = dict(zip(campos, C[nome]))
        assert len(C[nome]) == len(campos), nome
        assert all(isinstance(v, int) for v in C[nome]), nome
        assert p["tol"] >= 1 and p["tol_v"] >= 1 and p["taxa_i"] >= 1, nome
        assert 0 < p["kp"] <= 2000 and p["ki"] <= 2000 and p["kd"] <= 2000, nome
        assert 10 <= p["vel"] <= 2000 and 100 <= p["acel"] <= 20000, nome
    pre = dict(zip(campos, C["PERFIL_PRECISO"]))
    rel = dict(zip(campos, C["PERFIL_RELAMPAGO"]))
    assert rel["vel"] > pre["vel"] and rel["acel"] > pre["acel"]
    assert C["GIRO_LENTO"] < pre["vel"]


def teste_pouso_e_largada():
    assert 0 < C["POUSO_TOL"] <= 1 and C["POUSO_MS"] > C["POUSO_PARADO_MS"] > 0
    # Giro preso: desiste depois do pouso normal, por falta de progresso pequena.
    assert C["POUSO_LONGE_MS"] > C["POUSO_MS"] and 0 < C["POUSO_LONGE_MIN"] < C["POUSO_TOL"]
    # Passou do alvo e parou: segue segurando além de POUSO_PERTO, mas não longe.
    assert 2.0 < C["POUSO_PASSOU_MAX"] <= 10
    assert abs(C["GIRO_CENTRO_CM"]) <= 30          # o limite do centro= no tbr
    assert C["GIRO_CENTRO_VEL"] >= C["VEL_MIN"]
    assert 0 < C["GIRO_CENTRO_TOL"] <= 3
    assert 0 <= C["GIRO_SEM_RE_FOLGA_MM"] <= 30    # 0 = a roda de dentro parada
    assert 0 < C["LARGADA_MIRA_OK"] < C["LARGADA_MIRA_PERTO"] < C["LARGADA_MAX_DESVIO"]
    assert C["LARGADA_PASSO"] in (45, 90)


def teste_sacudir():
    assert 0 < C["SACUDIR_CM"] <= 3 and 0 < C["SACUDIR_GRAUS"] <= 20
    assert C["SACUDIR_ACEL_RETA"] >= C["ACEL_RETA"]


def teste_vigia_de_progresso():
    # Mesmo no LENTO o robô anda bem mais que isto em STALL_ABORTA_MS: só
    # aborta quem realmente não sai do lugar.
    andado_lento = C["VEL_LENTO"] * C["STALL_ABORTA_MS"] / 1000.0
    assert 0 < C["PROGRESSO_MIN_MM"] < andado_lento / 2
    assert C["VEL_MIN"] * C["STALL_ABORTA_MS"] / 1000.0 > C["PROGRESSO_MIN_MM"]


def teste_storage_v2_blocos_sem_sobreposicao():
    cal = _cal()
    assert cal["MAGIC"] == 0xCB and cal["VERSAO"] == 3
    fim = struct.calcsize(cal["CABECALHO"])
    for nome, offset, fmt in cal["BLOCOS"]:
        assert offset == fim, (nome, offset, fim)      # contíguos, na ordem
        fim = offset + struct.calcsize(fmt) + 1         # +1 = crc8 do bloco
    assert fim == cal["TAMANHO"] <= 256


def teste_storage_v2_perfil_cabe_nos_campos():
    cal = _cal()
    fmt = dict((n, f) for n, _, f in cal["BLOCOS"])
    assert len(struct.unpack(fmt["preciso"], bytes(struct.calcsize(fmt["preciso"])))) \
        == len(C["CAMPOS_PERFIL"])
    # os padrões têm de caber no formato (H até 65535, B até 255)
    struct.pack(fmt["preciso"], *C["PERFIL_PRECISO"])
    struct.pack(fmt["relampago"], *C["PERFIL_RELAMPAGO"])


def teste_vigia_de_desvio_tem_limiares_acima_do_normal():
    # Rodadas boas de 07 e 08/12: rumo até 7,2 graus numa reta que passa e
    # até 0,9 cm de falta numa reta que para. Abaixo disso a vigia daria
    # alarme falso; muito acima, deixaria passar as batidas (12,3 graus e 2,4 cm).
    assert isinstance(C["DESVIO_VIGIA"], bool)
    assert 7.2 < C["DESVIO_RUMO"] < 12.3
    assert 0.9 < C["DESVIO_CM"] < 2.4
    assert 0.0 < C["DESVIO_PCT"] <= 0.1


def teste_largada_corrigida_fica_entre_a_mira_e_o_limite():
    # 0 desliga. Ligada, não pode corrigir dentro da faixa em que a saída
    # funciona (a M3 completou até 1,4 grau) nem passar do limite do aviso.
    assert C["LARGADA_CORRIGE"] == 0 or 1.4 < C["LARGADA_CORRIGE"] < C["LARGADA_MAX_DESVIO"]


def teste_vigia_de_derrapagem():
    vezes, ms, minimo, fracao, fator, solta, agarrou, longe = C["DERRAPA"]
    assert isinstance(vezes, int) and 0 <= vezes <= 3
    assert 80 <= ms <= 300
    # Abaixo de ~40 graus/s a folga das engrenagens entra na conta.
    assert minimo * 1000.0 / ms >= 40
    # Girando parado, sem derrapar, o robô faz ~0,85 do giro das rodas
    # (rotina B, 14/11): o limiar tem de ficar bem abaixo disso.
    assert 0.2 <= fracao <= 0.6
    assert 0.5 <= fator < 1.0
    assert 50 <= solta <= 500 and agarrou > 0
    # Um giro mal afinado passa até ~11 graus do alvo (14/11) antes de voltar.
    assert longe >= 12
