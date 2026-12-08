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


# Log v3 como o hub imprime: `>>>`, `@S,ini`, a largada, os comandos, `@S,fim`, `<<<`.
V3 = """\
# tbr git=abc1234 sujo=sim blob=deadbeef
>>> 1 Coleta (partida em 0.0 s)
@S,ini,1,Coleta,0.0,7800,90000
Largada: referencia da mesa fixada (direcao 0)
@R,preciso,47.0,0,400,1433,47.3,0.22,1,livre
T   1491 ms  andar(47, 400, parar=False)  x=47.3 y=0.3 rumo=-0.2 erro=0.2
@S,fim,1,Coleta,10.0,1,7800,95000
<<< 1 levou 10.0 s | partida 10.0 s | restam 110.0 s
>>> 2 M3 (partida em 14.0 s)
@S,ini,2,M3,14.0,7800,90000
Largada no gabarito: direcao 0 (o giroscopio via +4.5)
@W,giro assentou a -3.00 grau do alvo
@R,preciso,27.0,-40,150,2089,27.0,-15.84,1,emendada
T   2094 ms  andar_no_rumo(27, -40, 150, parar=False)  x=86.2 y=38.7 rumo=-24.2 erro=-15.8
@G,preciso,0,40.0,3000,-11.50,0.00,0
ABORTADA pelo botao central
@S,fim,2,M3,7.1,0,7700,95000
<<< 2 levou 7.1 s | partida 21.1 s | restam 98.9 s
"""


def teste_v3_cada_saida_conta_uma_vez_e_a_abortada_nao_vira_completa():
    d = analisar.ler_texto(V3, nome="dia/1")
    assert [(s["rotulo"], s["ok"], s["motivo"]) for s in d.saidas] == [
        ("1", True, "ok"), ("2", False, "abortada")]
    assert d.versoes == {"dia/1": {"git": "abc1234", "sujo": "sim", "blob": "deadbeef"}}


def teste_v3_largada_do_gabarito_e_passos():
    d = analisar.ler_texto(V3, nome="dia/1")
    coleta, m3 = d.saidas
    assert coleta["largada"] is None and m3["largada"] == 4.5
    assert [l["desvio"] for l in d.largadas] == [4.5]
    assert m3["n_falhas"] == 1 and abs(m3["max_erro"] - 15.84) < 1e-9
    (p,) = m3["passos"]
    assert (p["nome"], p["t_ms"], p["x"], p["y"], p["rumo"], p["erro"]) == (
        "andar_no_rumo", 2094, 86.2, 38.7, -24.2, -15.8)
    assert p["args"] == "27, -40, 150, parar=False"
    assert p["avisos"] == ["giro assentou a -3.00 grau do alvo"]
    assert coleta["passos"][0]["avisos"] == []


def teste_orcamento_da_partida_e_largada_x_resultado():
    d = analisar.ler_texto(V3, nome="dia/1")
    (g,) = analisar.partidas(d)
    assert [s["rotulo"] for s in g] == ["1", "2"]
    txt = analisar.relatorio(d)
    assert "Versões do código nos logs: abc1234+sujo" in txt
    total = next(l for l in txt.splitlines() if "| total" in l)
    # 4,0 s na base, 17,1 s de robô, fim em 21,1 s, folga de 98,9 s.
    assert [c.strip() for c in total.split("|")[4:9]] == ["4.0", "17.1", "21.1", "incompleta",
                                                         "+98.9"]
    linha = next(l for l in txt.splitlines() if "+4.5" in l)
    assert "abortada" in linha and "15.8" in linha


def teste_partida_nova_quando_o_relogio_volta():
    d = analisar.ler_texto(V3 + V3.replace("# tbr", "# outra"), nome="dia/1")
    assert [len(g) for g in analisar.partidas(d)] == [2, 2]


def teste_fim_da_saida_com_motivo_e_desvios():
    # Campos que a vigia de desvio acrescenta no fim do @S,fim.
    d = analisar.ler_texto(V3.replace("@S,fim,2,M3,7.1,0,7700,95000",
                                      "@S,fim,2,M3,7.1,0,7700,95000,desvio,2"))
    assert d.saidas[1]["motivo"] == "desvio" and d.saidas[1]["n_desvios"] == 2


def teste_csv_de_passos(tmp_path):
    d = analisar.ler_texto(V3, nome="dia/1")
    analisar.exportar_csv(d, tmp_path)
    linhas = (tmp_path / "passos.csv").read_text(encoding="utf-8").splitlines()
    assert linhas[0].startswith("arquivo,saida,i,nome,args")
    assert len(linhas) == 3 and linhas[2].startswith("dia/1,2,1,andar_no_rumo,")


def teste_largada_corrigida_no_log():
    # A largada corrigida põe um sufixo na linha do gabarito; torto demais sai no AVISO.
    corrigida = V3.replace("(o giroscopio via +4.5)", "(o giroscopio via +4.5) CORRIGE +4")
    d = analisar.ler_texto(corrigida, nome="dia/1")
    m3 = d.saidas[1]
    assert m3["largada"] == 4.5 and m3["corrigida"] == 4.0
    assert d.saidas[0]["corrigida"] is None
    linha = next(l for l in analisar.relatorio(d).splitlines() if "| +4.5" in l)
    assert [c.strip() for c in linha.split("|")[3:5]] == ["+4.5", "+4"]
    fora = V3.replace("Largada no gabarito: direcao 0 (o giroscopio via +4.5)",
                      "AVISO: largada -9.0 graus fora de -4: sem compensar")
    d = analisar.ler_texto(fora, nome="dia/1")
    assert d.saidas[1]["largada"] == -9.0 and d.saidas[1]["corrigida"] == "fora"
    assert "não (torto demais)" in analisar.relatorio(d)


def teste_leitura_de_costume_por_saida_ignora_a_relargada():
    def m3(t, leitura, ok):
        return ("@S,ini,2,M3,%.1f,7800,90000\n"
                "Largada no gabarito: direcao 0 (o giroscopio via %+.1f)\n"
                "@S,fim,2,M3,5.0,%d,7700,95000\n" % (t, leitura, ok))

    coleta = "@S,ini,1,Coleta,0.0,7800,90000\n@S,fim,1,Coleta,10.0,1,7800,95000\n"
    # Três partidas: a M3 lê -1,0 / +0,4 / +3,0; na última ela é relargada (+0,1).
    txt = (coleta + m3(14, -1.0, 1) + coleta + m3(14, 0.4, 1)
           + coleta + m3(14, 3.0, 0) + m3(30, 0.1, 1))
    d = analisar.ler_texto(txt, nome="dia/1")
    rel = analisar.relatorio(d)
    rel = rel[rel.index("## 9."):]
    linha = next(l for l in rel.splitlines() if l.startswith("| 2 ") and "M3" in l)
    assert [c.strip() for c in linha.split("|")[3:8]] == ["3", "+0.4", "-1.0", "+3.0",
                                                         "-1.0 a +0.4"]
