"""`tbr analisar` — lê logs do console do hub e imprime tabelas (markdown simples).

    tbr analisar LOG... [--comparar A B] [--csv PASTA]

Cada LOG é um arquivo ou uma pasta (recursivo em *.txt). Entende os dois formatos:

* antigo: `T <ms> ms  cmd(args)  x= y= rumo= erro=`, `DIAG giro ...`,
  `DIAG fino pulso ...`, `DIAG fim da reta ...`, `>>>`/`<<<`, `Largada`, `AVISO`;
* novo (linguagem v3): linhas `@S`, `@G`, `@R`, `@A`, `@K`, `@T`, `@W`, com campos
  separados por vírgula. Campos extras ou faltando são tolerados. A rotina T
  imprime também o rastro de cada giro, `@C,alvo,ms,erro,taxa` (~20 ms).

Percentis: "nearest rank" simples. Com os n valores ordenados, o percentil p é o
elemento de posição ceil(p/100 * n) (contando de 1). Sem interpolação, sem numpy.
Erros são tratados em módulo (|erro|).
"""

import csv
import math
import re
import sys
from pathlib import Path

FAIXAS = (("<10", 0, 10), ("10-45", 10, 45), ("45-120", 45, 120), (">120", 120, 1e9))
# Rastro (@C): a faixa do pouso (POUSO_TOL do config) e o "parado" do _esperar
# (POUSO_PARADO_VEL), em graus e graus/s.
RASTRO_TOL = 1.0
RASTRO_PARADO = 3.0
_NUM = r"[-+]?\d+(?:\.\d+)?"


# --- estatística ---------------------------------------------------------------------
def percentil(valores, p):
    """Percentil p (0-100) por nearest rank; None se não há valores."""
    if not valores:
        return None
    v = sorted(valores)
    k = max(1, int(math.ceil(p / 100.0 * len(v))))
    return v[k - 1]


def _f(texto, padrao=None):
    try:
        return float(texto)
    except (TypeError, ValueError):
        return padrao


def _i(texto, padrao=None):
    v = _f(texto)
    return padrao if v is None else int(v)


def _campo(campos, i):
    return campos[i].strip() if i < len(campos) else None


# --- leitura -------------------------------------------------------------------------
class Dados:
    """Tudo o que foi extraído de um ou mais logs."""

    def __init__(self):
        self.giros = []        # dict: fmt, perfil, ang, erro, t_ms, passou, fino_ms, ok, saida
        self.pulsos = []       # dict: n, ms, morto
        self.retas = []        # dict: fmt, tipo, t_ms, erro, cm, andou, ok, saida
        self.fins_reta = []    # dict: erro, ajuste_ms
        self.saidas = []       # dict: rotulo, nome, dur, ok, giro/reta/anexo/ajuste (ms), n_giros
        self.anexos = []       # dict: anexo, acao, t_ms, ok
        self.comandos = []     # dict: nome, t_ms (linhas T)
        self.largadas = []     # dict: desvio, compensada
        self.avisos = {}       # texto -> contagem
        self.truques = []      # dict: truque, i, erro, t_ms
        self.k_perfis = []     # linhas @K,perfil
        self.rastros = []      # dict: alvo, pontos [(ms, erro, taxa)] (linhas @C)
        self.k_conf = []       # dict
        self.k_total = 0
        self.linhas = 0
        self.arquivos = 0

    def somar_aviso(self, texto):
        chave = re.sub(_NUM, "N", texto.strip())
        self.avisos[chave] = self.avisos.get(chave, 0) + 1


def classificar(nome):
    if nome.startswith("virar"):
        return "giro"
    if nome.startswith("anexo"):
        return "anexo"
    if nome.startswith(("andar", "ir_para", "curva", "re", "recuar", "seguir", "linha")):
        return "reta"
    return "outro"


def _tipo_reta_antigo(nome, args):
    if "travar" in nome:
        return "travar"
    if "linha" in nome or "seguir" in nome:
        return "linha"
    if "parar=False" in args:
        return "emendada"
    return "livre"


def _novo_saida(rotulo, nome):
    return {"rotulo": rotulo, "nome": nome, "dur": None, "ok": None, "giro": 0.0, "reta": 0.0,
            "anexo": 0.0, "ajuste": 0.0, "n_giros": 0, "t_partida": None}


def ler_texto(texto, dados=None):
    """Interpreta o texto de um log e acumula em `dados` (criado se None)."""
    d = dados or Dados()
    d.arquivos += 1
    atual = None
    rastro = None               # rastro @C em curso (não atravessa arquivos)
    ultimo_fim_reta = None
    # Log v3: cada comando imprime as linhas @ E a linha "T ...". Nele a linha
    # T só conta como comando; giros, retas e tempos vêm das linhas @.
    novo = any(l.lstrip().startswith("@") for l in texto.splitlines())

    def fechar(dur=None, ok=None):
        nonlocal atual
        if atual is not None:
            if dur is not None:
                atual["dur"] = dur
            if ok is not None:
                atual["ok"] = ok
            d.saidas.append(atual)
        atual = None

    for bruta in texto.splitlines():
        linha = bruta.strip()
        if not linha:
            continue
        d.linhas += 1
        if linha.startswith("@"):
            campos = linha.split(",")
            tag = campos[0]
            if tag == "@S":
                modo = _campo(campos, 1)
                if modo == "ini":
                    fechar()
                    atual = _novo_saida(_campo(campos, 2), _campo(campos, 3))
                    atual["t_partida"] = _f(_campo(campos, 4))
                elif modo == "fim":
                    if atual is None:
                        atual = _novo_saida(_campo(campos, 2), _campo(campos, 3))
                    ok = _campo(campos, 5)
                    fechar(_f(_campo(campos, 4)), None if ok is None else ok == "1")
            elif tag == "@G":
                g = {"fmt": "novo", "perfil": _campo(campos, 1) or "?",
                     "alvo": _f(_campo(campos, 2)), "ang": abs(_f(_campo(campos, 3), 0.0)),
                     "t_ms": _f(_campo(campos, 4)), "erro": _f(_campo(campos, 5)),
                     "passou": _f(_campo(campos, 6)), "ok": _campo(campos, 7),
                     "fino_ms": None, "saida": atual["rotulo"] if atual else None}
                if g["erro"] is not None:
                    g["erro"] = abs(g["erro"])
                d.giros.append(g)
                if atual is not None:
                    atual["giro"] += g["t_ms"] or 0
                    atual["n_giros"] += 1
            elif tag == "@R":
                r = {"fmt": "novo", "perfil": _campo(campos, 1), "cm": _f(_campo(campos, 2)),
                     "rumo": _f(_campo(campos, 3)), "vel": _f(_campo(campos, 4)),
                     "t_ms": _f(_campo(campos, 5)), "andou": _f(_campo(campos, 6)),
                     "erro": _f(_campo(campos, 7)), "ok": _campo(campos, 8),
                     "tipo": _campo(campos, 9) or "?", "saida": atual["rotulo"] if atual else None}
                if r["erro"] is not None:
                    r["erro"] = abs(r["erro"])
                d.retas.append(r)
                if atual is not None:
                    atual["reta"] += r["t_ms"] or 0
            elif tag == "@A":
                a = {"anexo": _campo(campos, 1), "acao": _campo(campos, 2),
                     "t_ms": _f(_campo(campos, 3)), "ok": _campo(campos, 4)}
                d.anexos.append(a)
                if atual is not None:
                    atual["anexo"] += a["t_ms"] or 0
            elif tag == "@K":
                d.k_total += 1
                if _campo(campos, 1) == "perfil":
                    d.k_perfis.append(",".join(campos[2:]))
                elif _campo(campos, 1) == "conf":
                    d.k_conf.append({"perfil": _campo(campos, 2), "n": _i(_campo(campos, 3)),
                                     "e50": _f(_campo(campos, 4)), "e95": _f(_campo(campos, 5)),
                                     "t50": _f(_campo(campos, 6)), "t95": _f(_campo(campos, 7))})
            elif tag == "@T":
                d.truques.append({"truque": _campo(campos, 1), "i": _i(_campo(campos, 2)),
                                  "erro": _f(_campo(campos, 3)), "t_ms": _f(_campo(campos, 4))})
            elif tag == "@W":
                d.somar_aviso(",".join(campos[1:]))
            elif tag == "@C":
                alvo, t = _f(_campo(campos, 1)), _f(_campo(campos, 2))
                e, taxa = _f(_campo(campos, 3)), _f(_campo(campos, 4))
                if t is None or e is None or taxa is None:
                    continue
                # Um giro novo: outro alvo, ou o tempo voltou a zero.
                if rastro is None or rastro["alvo"] != alvo or t <= rastro["pontos"][-1][0]:
                    rastro = {"alvo": alvo, "pontos": []}
                    d.rastros.append(rastro)
                rastro["pontos"].append((t, e, taxa))
            continue

        m = re.match(r"^T\s+(\d+) ms\s+(\w+)\((.*)\)\s*(.*)$", linha)
        if m:
            t, nome, args, pose = int(m.group(1)), m.group(2), m.group(3), m.group(4)
            erro = re.search(r"erro=(%s)" % _NUM, pose)
            erro = abs(float(erro.group(1))) if erro else None
            d.comandos.append({"nome": nome, "t_ms": t})
            if novo:
                continue
            cat = classificar(nome)
            if atual is not None and cat in ("giro", "reta", "anexo"):
                atual[cat] += t
            if cat == "reta" and nome.startswith("andar"):
                d.retas.append({"fmt": "antigo", "perfil": None, "cm": None, "rumo": None,
                                "vel": None, "t_ms": t, "andou": None, "erro": erro, "ok": None,
                                "tipo": _tipo_reta_antigo(nome, args),
                                "saida": atual["rotulo"] if atual else None})
            continue
        m = re.match(r"^DIAG giro (%s): grosso (\d+) ms \(sobrou (%s)\) \+ (?:fino|creep) (\d+) ms "
                     r"\(final (%s)" % (_NUM, _NUM, _NUM), linha)
        if m:
            fino = int(m.group(4))
            d.giros.append({"fmt": "antigo", "perfil": None, "alvo": None,
                            "ang": abs(float(m.group(1))), "t_ms": int(m.group(2)) + fino,
                            "grosso_ms": int(m.group(2)), "fino_ms": fino,
                            "erro": abs(float(m.group(5))), "passou": None, "ok": None,
                            "saida": atual["rotulo"] if atual else None})
            if atual is not None:
                atual["n_giros"] += 1
            continue
        m = re.match(r"^DIAG fino pulso (\d+): erro (%s) -> (%s) em (\d+) ms, guinada no freio (%s)"
                     % (_NUM, _NUM, _NUM), linha)
        if m:
            d.pulsos.append({"n": int(m.group(1)), "ms": int(m.group(4)),
                             "morto": float(m.group(5)) == 0})
            continue
        m = re.match(r"^DIAG fim da reta: erro (%s), ajuste (\d+) ms" % _NUM, linha)
        if m:
            ms = int(m.group(2))
            d.fins_reta.append({"erro": abs(float(m.group(1))), "ajuste_ms": ms})
            if atual is not None:
                atual["ajuste"] += ms
            continue
        m = re.match(r"^>>> (\S+) (.*?) \(partida em (%s) s\)" % _NUM, linha)
        if m:
            fechar()
            atual = _novo_saida(m.group(1), m.group(2))
            atual["t_partida"] = float(m.group(3))
            continue
        m = re.match(r"^<<< (\S+) levou (%s) s" % _NUM, linha)
        if m:
            if atual is None:
                atual = _novo_saida(m.group(1), "")
            fechar(float(m.group(2)), not (atual or {}).get("abortada"))
            continue
        if linha.startswith("ABORTADA"):
            if atual is not None:
                atual["abortada"] = True      # o `<<<` logo depois traz a duração
            continue
        m = re.match(r"^Largada: (%s) graus" % _NUM, linha)
        if m:
            d.largadas.append({"desvio": abs(float(m.group(1))),
                               "compensada": "compensado" in linha})
            continue
        m = re.match(r"^AVISO: largada (%s) graus" % _NUM, linha)
        if m:
            d.largadas.append({"desvio": abs(float(m.group(1))), "compensada": False})
        if linha.startswith("AVISO"):
            d.somar_aviso(linha[len("AVISO:"):])
    fechar()
    return d


def coletar_arquivos(caminhos):
    arquivos = []
    for c in caminhos:
        p = Path(c)
        if p.is_dir():
            arquivos.extend(sorted(p.rglob("*.txt")))
        elif p.is_file():
            arquivos.append(p)
        else:
            raise FileNotFoundError("não achei: %s" % c)
    return arquivos


def ler(caminhos):
    """Lê arquivos/pastas e devolve um Dados com tudo somado."""
    d = Dados()
    for arq in coletar_arquivos(caminhos):
        ler_texto(arq.read_text(encoding="utf-8", errors="replace"), d)
    return d


# --- apresentação --------------------------------------------------------------------
def tabela(cabecalho, linhas):
    """Tabela markdown simples; linhas é lista de listas (já como texto ou número)."""
    linhas = [[("" if c is None else str(c)) for c in l] for l in linhas]
    larg = [max(len(str(h)), *(len(l[i]) for l in linhas)) if linhas else len(str(h))
            for i, h in enumerate(cabecalho)]

    def fmt(cels):
        return "| " + " | ".join(c.ljust(larg[i]) for i, c in enumerate(cels)) + " |"

    out = [fmt([str(h) for h in cabecalho]), "|" + "|".join("-" * (w + 2) for w in larg) + "|"]
    out.extend(fmt(l) for l in linhas)
    return "\n".join(out)


def _n(v, casas=2):
    if v is None:
        return "-"
    return ("%." + str(casas) + "f") % v


def _s(ms):
    return "-" if ms is None else "%.1f" % (round(ms / 1000.0, 1) + 0.0)


def _faixa(g):
    for nome, a, b in FAIXAS:
        if a <= g["ang"] < b:
            return nome
    return FAIXAS[-1][0]


def _por_faixa(giros):
    out = {nome: [] for nome, _, _ in FAIXAS}
    for g in giros:
        out[_faixa(g)].append(g)
    return out


def _vals(giros, chave):
    return [g[chave] for g in giros if g.get(chave) is not None]


def secao_giros(d):
    out = ["## 1. Giros por faixa de |ângulo| (graus)", ""]
    antigos = [g for g in d.giros if g["fmt"] == "antigo"]
    novos = [g for g in d.giros if g["fmt"] == "novo"]
    if not d.giros:
        return out + ["(nenhum giro)", ""]
    if antigos:
        out += ["Formato antigo (erro final em graus, tempo em s):", ""]
        linhas = []
        for nome, gs in _por_faixa(antigos).items():
            e, t = _vals(gs, "erro"), _vals(gs, "t_ms")
            tt, tf = sum(t), sum(_vals(gs, "fino_ms"))
            linhas.append([nome, len(gs), _n(percentil(e, 50)), _n(percentil(e, 95)),
                           _n(max(e) if e else None), _s(percentil(t, 50)),
                           _s(percentil(t, 95)),
                           "%.0f%%" % (100.0 * tf / tt) if tt else "-"])
        out += [tabela(["faixa", "n", "erro p50", "erro p95", "erro máx", "t p50", "t p95",
                        "% no fino"], linhas), ""]
        e_all = _vals(antigos, "erro")
        out += ["Total antigo: %d giros, tempo no fino %.1f s de %.1f s; |erro final| p95 = %s"
                % (len(antigos), sum(_vals(antigos, "fino_ms")) / 1000.0,
                   sum(_vals(antigos, "t_ms")) / 1000.0, _n(percentil(e_all, 95))), ""]
    if novos:
        out += ["Formato novo, por perfil:", ""]
        linhas = []
        for perfil in sorted({g["perfil"] for g in novos}):
            for nome, gs in _por_faixa([g for g in novos if g["perfil"] == perfil]).items():
                if not gs:
                    continue
                e, t, p = _vals(gs, "erro"), _vals(gs, "t_ms"), _vals(gs, "passou")
                ok = sum(1 for g in gs if g["ok"] == "1")
                linhas.append([perfil, nome, len(gs), _n(percentil(e, 50)),
                               _n(percentil(e, 95)), _n(max(e) if e else None),
                               _s(percentil(t, 50)), _s(percentil(t, 95)),
                               _n(percentil(p, 95)), "%d/%d" % (ok, len(gs))])
        out += [tabela(["perfil", "faixa", "n", "erro p50", "erro p95", "erro máx", "t p50",
                        "t p95", "passou p95", "ok"], linhas), ""]
    return out


def secao_pulsos(d):
    out = ["## 2. Pulsos do ajuste fino (formato antigo)", ""]
    if not d.pulsos:
        return out + ["(nenhum)", ""]
    linhas = []
    for n in sorted({p["n"] for p in d.pulsos}):
        ps = [p for p in d.pulsos if p["n"] == n]
        linhas.append([n, len(ps), sum(p["morto"] for p in ps), _s(sum(p["ms"] for p in ps)),
                       _s(percentil([p["ms"] for p in ps], 50))])
    linhas.append(["total", len(d.pulsos), sum(p["morto"] for p in d.pulsos),
                   _s(sum(p["ms"] for p in d.pulsos)), "-"])
    return out + [tabela(["pulso", "n", "mortos", "tempo somado (s)", "t p50 (s)"], linhas), ""]


def secao_retas(d):
    out = ["## 3. Retas", ""]
    if not d.retas and not d.fins_reta:
        return out + ["(nenhuma)", ""]
    linhas = []
    for fmt in ("antigo", "novo"):
        for tipo in sorted({r["tipo"] for r in d.retas if r["fmt"] == fmt}):
            rs = [r for r in d.retas if r["fmt"] == fmt and r["tipo"] == tipo]
            t, e = _vals(rs, "t_ms"), _vals(rs, "erro")
            linhas.append([fmt, tipo, len(rs), _s(sum(t)), _s(percentil(t, 50)),
                           _s(percentil(t, 95)), _n(percentil(e, 50)), _n(percentil(e, 95))])
    if linhas:
        out += [tabela(["formato", "tipo", "n", "tempo total (s)", "t p50", "t p95",
                        "erro rumo p50", "erro rumo p95"], linhas), ""]
    if d.fins_reta:
        e = [f["erro"] for f in d.fins_reta]
        a = [f["ajuste_ms"] for f in d.fins_reta]
        out += ["DIAG fim da reta: n=%d, erro antes do ajuste p50/p95 = %s/%s, "
                "ajuste p50/p95 = %s/%s s, ajuste total = %s s" % (
                    len(e), _n(percentil(e, 50), 1), _n(percentil(e, 95), 1),
                    _s(percentil(a, 50)), _s(percentil(a, 95)), _s(sum(a))), ""]
    return out


def secao_saidas(d):
    out = ["## 4. Saídas", ""]
    if not d.saidas:
        return out + ["(nenhuma)", ""]
    linhas = []
    for s in d.saidas:
        gasto = s["giro"] + s["reta"] + s["anexo"]
        outros = (s["dur"] * 1000 - gasto) if s["dur"] is not None else None
        linhas.append([s["rotulo"], s["nome"], "-" if s["dur"] is None else "%.1f" % s["dur"],
                       {True: "sim", False: "abortada", None: "?"}[s["ok"]],
                       "%s (%d)" % (_s(s["giro"]), s["n_giros"]), _s(s["reta"]),
                       _s(s["ajuste"]) if s["ajuste"] else "-", _s(s["anexo"]), _s(outros)])
    return out + [tabela(["saída", "nome", "dur (s)", "ok", "giros (n)", "retas",
                          "ajuste parado*", "anexos", "resto"], linhas),
                  "", "* ajuste parado (`DIAG fim da reta`) já está dentro do tempo das retas; "
                  "tempos em s; 'resto' = duração - giros - retas - anexos.", ""]


def secao_largadas(d):
    out = ["## 5. Largadas e avisos", ""]
    if d.largadas:
        des = [l["desvio"] for l in d.largadas]
        comp = sum(1 for l in d.largadas if l["compensada"])
        out += ["Largadas: %d (%d compensadas, %d sem compensar); |desvio| p50/p95/máx = "
                "%s/%s/%s graus" % (len(des), comp, len(des) - comp, _n(percentil(des, 50), 1),
                                    _n(percentil(des, 95), 1), _n(max(des), 1)), ""]
    else:
        out += ["Largadas: nenhuma", ""]
    if d.avisos:
        top = sorted(d.avisos.items(), key=lambda kv: (-kv[1], kv[0]))[:10]
        out += [tabela(["avisos (top 10)", "n"], [[k, v] for k, v in top]), ""]
    else:
        out += ["Avisos: nenhum", ""]
    return out


def secao_truques(d):
    out = ["## 6. Truques (@T) e sintonia (@K)", ""]
    if not (d.truques or d.k_total):
        return out + ["(nenhum)", ""]
    if d.truques:
        linhas = []
        for tr in sorted({t["truque"] for t in d.truques}, key=str):
            ts = [t for t in d.truques if t["truque"] == tr]
            e = [abs(v) for v in _vals(ts, "erro")]
            linhas.append([tr, len(ts), _n(percentil(e, 50)), _n(percentil(e, 95)),
                           _s(percentil(_vals(ts, "t_ms"), 50))])
        out += [tabela(["truque", "n", "erro p50", "erro p95", "t p50 (s)"], linhas), ""]
    if d.k_total:
        out += ["Linhas @K: %d; perfis sintonizados: %d" % (d.k_total, len(d.k_perfis))]
        out += ["  " + p for p in d.k_perfis]
        out.append("")
    if d.k_conf:
        out += [tabela(["perfil", "n", "erro p50", "erro p95", "t p50", "t p95"],
                       [[c["perfil"], c["n"], _n(c["e50"]), _n(c["e95"]), _n(c["t50"]),
                         _n(c["t95"])] for c in d.k_conf]), ""]
    return out


def resumo_rastro(pontos, tol=RASTRO_TOL, parado=RASTRO_PARADO):
    """O que o rastro de um giro mostra. pontos: [(ms, erro, taxa)], erro = alvo - rumo.

    → dict: entra (ms até a 1ª vez a até `tol` do alvo), passou (graus além do
    alvo, 0 se não passou) e t_passou, parado_longe (ms parado fora de `tol`
    depois de começar a girar), trancos (vezes que voltou a girar depois de
    parar: o prende-e-solta do atrito), erro e t do fim.
    """
    e0 = pontos[0][1]
    s = 1.0 if e0 >= 0 else -1.0
    entra = next((t for t, e, _ in pontos if abs(e) <= tol), None)
    passou, t_passou = 0.0, None
    for t, e, _ in pontos:
        if -e * s > passou:
            passou, t_passou = -e * s, t
    moveu = next((i for i, p in enumerate(pontos) if abs(p[2]) > parado), None)
    parado_longe = 0.0
    trancos = 0
    if moveu is None:
        # Nem começou a girar (preso desde o início): o rastro todo é parado.
        if abs(pontos[-1][1]) > tol:
            parado_longe = pontos[-1][0] - pontos[0][0]
    else:
        parou = None
        for i in range(max(1, moveu), len(pontos)):
            t, e, taxa = pontos[i]
            quieto = abs(taxa) <= parado
            if quieto and abs(e) > tol:
                parado_longe += t - pontos[i - 1][0]
            if quieto and parou is None:
                parou = i
            elif parou is not None and not quieto and abs(pontos[i - 1][2]) <= parado:
                trancos += 1
    return {"entra": entra, "passou": passou, "t_passou": t_passou,
            "parado_longe": parado_longe, "trancos": trancos,
            "erro": pontos[-1][1], "t": pontos[-1][0]}


def secao_rastros(d):
    out = ["## 7. Rastro dos giros (@C, rotina T)", ""]
    if not d.rastros:
        return out + ["(nenhum)", ""]
    linhas = []
    resumos = []
    for r in d.rastros:
        z = resumo_rastro(r["pontos"])
        resumos.append(z)
        linhas.append(["%g" % r["alvo"] if r["alvo"] is not None else "?", len(r["pontos"]),
                       "-" if z["entra"] is None else "%d" % z["entra"],
                       _n(z["passou"]), "-" if z["t_passou"] is None else "%d" % z["t_passou"],
                       "%d" % z["parado_longe"], z["trancos"], _n(z["erro"]), "%d" % z["t"]])
    out += [tabela(["alvo", "amostras", "entra ±%g (ms)" % RASTRO_TOL, "passou", "passou em (ms)",
                    "parado fora (ms)", "trancos", "erro fim", "fim (ms)"], linhas), ""]
    entra = [z["entra"] for z in resumos if z["entra"] is not None]
    out += ["p50: entra ±%g em %s ms; passou %s grau; parado fora de ±%g %s ms; "
            "%d de %d giros com trancos (prende-e-solta)."
            % (RASTRO_TOL, _n(percentil(entra, 50), 0),
               _n(percentil([z["passou"] for z in resumos], 50)), RASTRO_TOL,
               _n(percentil([z["parado_longe"] for z in resumos], 50), 0),
               sum(1 for z in resumos if z["trancos"]), len(resumos)), ""]
    return out


def relatorio(d):
    cab = ["# tbr analisar: %d arquivo(s), %d linhas" % (d.arquivos, d.linhas), ""]
    partes = (secao_giros(d), secao_pulsos(d), secao_retas(d), secao_saidas(d),
              secao_largadas(d), secao_truques(d), secao_rastros(d))
    return "\n".join(cab + [l for p in partes for l in p])


def comparar(a, b, nome_a="A", nome_b="B"):
    """Tabela de giros lado a lado (erro e tempo), com a diferença B - A."""
    def diff(x, y, casas=2, esc=1.0):
        return "-" if x is None or y is None else ("%+." + str(casas) + "f") % ((y - x) / esc)

    linhas = []
    pa, pb = _por_faixa(a.giros), _por_faixa(b.giros)
    for nome, _, _ in FAIXAS:
        ga, gb = pa[nome], pb[nome]
        ea, eb = _vals(ga, "erro"), _vals(gb, "erro")
        ta, tb = _vals(ga, "t_ms"), _vals(gb, "t_ms")
        linhas.append([nome, len(ga), len(gb),
                       _n(percentil(ea, 50)), _n(percentil(eb, 50)),
                       diff(percentil(ea, 50), percentil(eb, 50)),
                       _n(percentil(ea, 95)), _n(percentil(eb, 95)),
                       diff(percentil(ea, 95), percentil(eb, 95)),
                       _s(percentil(ta, 50)), _s(percentil(tb, 50)),
                       diff(percentil(ta, 50), percentil(tb, 50), esc=1000.0),
                       _s(percentil(ta, 95)), _s(percentil(tb, 95)),
                       diff(percentil(ta, 95), percentil(tb, 95), esc=1000.0)])
    cab = ["faixa", "n " + nome_a, "n " + nome_b,
           "e50 " + nome_a, "e50 " + nome_b, "Δe50", "e95 " + nome_a, "e95 " + nome_b, "Δe95",
           "t50 " + nome_a, "t50 " + nome_b, "Δt50", "t95 " + nome_a, "t95 " + nome_b, "Δt95"]
    return "\n".join(["## Comparação de giros (%s x %s; erro em graus, tempo em s; Δ = B - A)"
                      % (nome_a, nome_b), "", tabela(cab, linhas), ""])


def exportar_csv(d, pasta):
    """Grava giros.csv, retas.csv, saidas.csv e rastros.csv em `pasta`. → lista de caminhos."""
    pasta = Path(pasta)
    pasta.mkdir(parents=True, exist_ok=True)
    pontos = [{"giro": i + 1, "alvo": r["alvo"], "ms": t, "erro": e, "taxa": taxa}
              for i, r in enumerate(d.rastros) for t, e, taxa in r["pontos"]]
    spec = (("giros.csv", d.giros, ["fmt", "perfil", "alvo", "ang", "t_ms", "grosso_ms",
                                    "fino_ms", "erro", "passou", "ok", "saida"]),
            ("retas.csv", d.retas, ["fmt", "tipo", "perfil", "cm", "rumo", "vel", "t_ms",
                                    "andou", "erro", "ok", "saida"]),
            ("saidas.csv", d.saidas, ["rotulo", "nome", "t_partida", "dur", "ok", "giro",
                                      "n_giros", "reta", "ajuste", "anexo"]),
            ("rastros.csv", pontos, ["giro", "alvo", "ms", "erro", "taxa"]))
    caminhos = []
    for nome, linhas, campos in spec:
        caminho = pasta / nome
        with open(str(caminho), "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=campos, extrasaction="ignore")
            w.writeheader()
            w.writerows(linhas)
        caminhos.append(caminho)
    return caminhos


def main(caminhos, comparar_ab=None, csv_pasta=None):
    try:
        if comparar_ab:
            a, b = ler([comparar_ab[0]]), ler([comparar_ab[1]])
            print(comparar(a, b, Path(comparar_ab[0]).name, Path(comparar_ab[1]).name))
            if not caminhos:
                return 0
        if not caminhos:
            print("ERRO: informe ao menos um log (arquivo ou pasta).")
            return 2
        d = ler(caminhos)
    except FileNotFoundError as e:
        print("ERRO: %s" % e)
        return 1
    print(relatorio(d))
    if csv_pasta:
        for c in exportar_csv(d, csv_pasta):
            print("CSV: %s" % c)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
