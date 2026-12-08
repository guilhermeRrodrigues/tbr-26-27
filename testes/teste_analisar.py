"""Testes do `tbr analisar` (ferramentas/analisar.py) com logs reais e sintéticos."""

from pathlib import Path

from ferramentas import analisar, cli

LOGS = Path(__file__).parent / "dados" / "logs"


def _antigo():
    return analisar.ler([LOGS])


def teste_percentil_nearest_rank():
    v = [5, 1, 4, 2, 3]
    assert analisar.percentil(v, 50) == 3
    assert analisar.percentil(v, 95) == 5
    assert analisar.percentil(v, 20) == 1
    assert analisar.percentil([], 50) is None


def teste_antigo_contagens():
    d = _antigo()
    assert len(d.giros) == 104
    assert abs(sum(g["fino_ms"] for g in d.giros) / 1000.0 - 45.2) < 0.2
    # 114 linhas `DIAG fino pulso` nos 12 logs (o resumo pedia 112; o arquivo tem 114)
    assert len(d.pulsos) == 114
    assert sum(p["morto"] for p in d.pulsos) == 6
    assert abs(analisar.percentil([g["erro"] for g in d.giros], 95) - 0.49) < 0.02


def teste_antigo_saidas_e_largadas():
    d = _antigo()
    assert any(s["rotulo"] == "2" and s["dur"] for s in d.saidas)
    assert any(s["ok"] is False for s in d.saidas)         # ABORTADA
    assert d.largadas and d.avisos


def teste_relatorio_antigo_roda():
    txt = analisar.relatorio(_antigo())
    assert "Giros por faixa" in txt and "Pulsos" in txt and "Saídas" in txt


NOVO_A = """\
@S,ini,2,M2,0.0,7800,90000
@G,PRECISO,90,89.5,800,0.2,1.0,1
@G,RELAMPAGO,10,9,300,-0.6,0.8,1,extra
@R,PRECISO,50,0,300,1200,49.5,0.4,1,livre
@R,PRECISO,30,0,300,900,30,-1.2,1,travar
@A,anexo1,subir,400,1
@T,mola,1,0.3,500
@W,teto estourado 1500
@K,perfil,PRECISO,kp=2.0,kd=0.1
@K,conf,PRECISO,20,0.1,0.4,0.9,1.2
@S,fim,2,M2,12.5,1,7700,88000
"""
NOVO_B = NOVO_A.replace("800,0.2", "700,0.1")


def teste_formato_novo():
    d = analisar.ler_texto(NOVO_A)
    assert len(d.giros) == 2 and {g["perfil"] for g in d.giros} == {"PRECISO", "RELAMPAGO"}
    assert [r["tipo"] for r in d.retas] == ["livre", "travar"]
    assert d.saidas[0]["dur"] == 12.5 and d.saidas[0]["ok"] is True
    assert d.saidas[0]["giro"] == 1100 and d.saidas[0]["reta"] == 2100
    assert d.saidas[0]["anexo"] == 400
    assert len(d.truques) == 1 and len(d.k_perfis) == 1 and d.k_total == 2
    txt = analisar.relatorio(d)
    assert "PRECISO" in txt and "passou p95" in txt and "teto estourado" in txt
    assert "mola" in txt


def teste_novo_tolera_campos_faltando():
    d = analisar.ler_texto("@G,PRECISO,90\n@R,PRECISO\n@S,fim,1,TL\n@A,anexo1")
    assert len(d.giros) == 1 and len(d.retas) == 1
    analisar.relatorio(d)


def teste_comparar_e_csv(tmp_path, capsys):
    a, b = tmp_path / "a.txt", tmp_path / "b.txt"
    a.write_text(NOVO_A, encoding="utf-8")
    b.write_text(NOVO_B, encoding="utf-8")
    assert analisar.main([], [str(a), str(b)]) == 0
    saida = capsys.readouterr().out
    assert "Δt50" in saida and "-0.10" in saida          # 800 ms -> 700 ms
    assert analisar.main([str(a)], None, str(tmp_path / "csv")) == 0
    for nome in ("giros.csv", "retas.csv", "saidas.csv"):
        assert (tmp_path / "csv" / nome).read_text(encoding="utf-8").count("\n") >= 2


# Rastro sintético de dois giros (rotina T): um de +90 que passa 3 graus, volta e
# prende a 1,5 grau antes de um tranco final; um de -10 que entra direto.
RASTRO = """\
  virar_para( +90): 1500 ms, erro +0.40
@C,90,0,90.00,0.0
@C,90,20,89.00,50.0
@C,90,400,10.00,200.0
@C,90,600,-3.00,20.0
@C,90,800,-1.50,0.0
@C,90,1000,-1.50,0.0
@C,90,1200,-1.50,0.0
@C,90,1220,-0.40,8.0
@C,90,1300,-0.40,0.0
@C,-10,0,-10.00,0.0
@C,-10,20,-9.00,-30.0
@C,-10,200,-0.50,-1.0
@C,-10,300,-0.30,0.0
"""


def teste_rastro_separa_passa_e_volta_do_prende_e_solta(tmp_path):
    d = analisar.ler_texto(RASTRO)
    assert [r["alvo"] for r in d.rastros] == [90, -10]
    a, b = (analisar.resumo_rastro(r["pontos"]) for r in d.rastros)
    assert a["entra"] == 1220 and a["passou"] == 3.0 and a["t_passou"] == 600
    assert a["parado_longe"] == 600 and a["trancos"] == 1 and a["erro"] == -0.4
    assert b["entra"] == 200 and b["passou"] == 0.0 and b["t_passou"] is None
    assert b["parado_longe"] == 0 and b["trancos"] == 0
    txt = analisar.relatorio(d)
    assert "Rastro dos giros" in txt and "1 de 2 giros com trancos" in txt
    # O mesmo alvo repetido (outra rodada da T) abre um rastro novo.
    assert len(analisar.ler_texto(RASTRO + RASTRO).rastros) == 4
    f = tmp_path / "r.txt"
    f.write_text(RASTRO, encoding="utf-8")
    assert analisar.main([str(f)], None, str(tmp_path / "csv")) == 0
    assert (tmp_path / "csv" / "rastros.csv").read_text(encoding="utf-8").count("\n") == 14


def teste_cli_analisar(capsys):
    assert cli.main(["analisar", str(LOGS)]) == 0
    assert "Giros por faixa" in capsys.readouterr().out


def teste_caminho_log(tmp_path, monkeypatch):
    import time
    monkeypatch.setattr(cli, "RAIZ", tmp_path)
    c = cli._caminho_log("_robo", time.strptime("2026-11-11 13:05:09", "%Y-%m-%d %H:%M:%S"))
    assert c == tmp_path / "logs" / "2026-11-11" / "130509_robo.txt"
    assert c.parent.is_dir()


def teste_cabecalho_do_log_traz_a_versao():
    import re
    c = cli._cabecalho_log(b"programa")
    assert re.match(r"^# tbr git=[0-9a-f]{7,} sujo=(sim|nao) blob=[0-9a-f]{8}\n$", c)
    assert " blob=" not in cli._cabecalho_log()       # por cabo não há blob
