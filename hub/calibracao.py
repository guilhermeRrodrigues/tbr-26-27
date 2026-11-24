# Robô TBR 2026 — calibração gravada no hub (storage v3)
# =====================================================
# O hub guarda bytes que sobrevivem a desligar e a regravar o programa
# (hub.system.storage). Cada BLOCO tem posição fixa e crc8 próprio: gravar os
# perfis (rotina K) não mexe na roda (rotina R), e um bloco corrompido só volta
# ao padrão do config.py sozinho.
#
#   cabeçalho  MAGIC, VERSAO
#   geom       roda, bitola (mm)                         rotinas R e B
#   cor        n, (preto, branco) x 2                     rotina C
#   preciso    os 9 campos de config.CAMPOS_PERFIL       rotina K
#   relampago  idem                                       rotina K
#
# O heading_correction do giroscópio NÃO fica aqui: o firmware o guarda
# sozinho (hub.imu.settings), e a rotina G grava lá.
#
# Roda NO HUB. Dialeto do hub: formatação com %, sem f-strings, sem anotações.

import ustruct

import config

MAGIC = 0xCB
# v3: robô novo da Final. A calibração v2 do CoopBot (roda 56, bitola ~100,
# perfis K dele) deixa de valer: refaça P, C, G, R, B e K.
VERSAO = 3
CABECALHO = "<BB"
# (nome, offset, formato). O byte depois de cada bloco é o crc8 dele.
BLOCOS = (
    ("geom", 2, "<ff"),
    ("cor", 11, "<BBBBB"),
    ("preciso", 17, "<HHHBBBBHH"),
    ("relampago", 32, "<HHHBBBBHH"),
)
TAMANHO = 47


def _crc8(dados, semente):
    crc = semente
    for b in dados:
        crc ^= b
        for _ in range(8):
            if crc & 0x80:
                crc = ((crc << 1) ^ 0x07) & 0xFF
            else:
                crc = (crc << 1) & 0xFF
    return crc


def _bloco(nome):
    for i in range(len(BLOCOS)):
        if BLOCOS[i][0] == nome:
            return i, BLOCOS[i][1], BLOCOS[i][2]
    raise ValueError("bloco de calibracao desconhecido: %s" % nome)


def padrao():
    """Valores do config.py, sem nada gravado."""
    cor = []
    for _ in config.SENSORES:
        cor.append((config.PRETO_PADRAO, config.BRANCO_PADRAO))
    return {
        "roda": config.RODA_MM,
        "bitola": config.BITOLA_MM,
        "cor": cor,
        "preciso": tuple(config.PERFIL_PRECISO),
        "relampago": tuple(config.PERFIL_RELAMPAGO),
    }


def _valido(nome, v):
    if nome == "geom":
        return (config.RODA_MIN <= v[0] <= config.RODA_MAX
                and config.BITOLA_MIN <= v[1] <= config.BITOLA_MAX)
    if nome == "cor":
        if v[0] != len(config.SENSORES) or v[0] > 2:
            return False
        for i in range(v[0]):
            if not 0 <= v[1 + 2 * i] < v[2 + 2 * i] <= 100:
                return False
        return True
    # perfil
    return (0 < v[0] <= 2000 and v[1] <= 2000 and v[2] <= 2000 and 1 <= v[4]
            and 1 <= v[5] <= 10 and 1 <= v[6] and 10 <= v[7] <= 2000 and 100 <= v[8] <= 20000)


def _ler_bloco(hub, nome):
    i, off, fmt = _bloco(nome)
    n = ustruct.calcsize(fmt)
    try:
        dados = bytes(hub.system.storage(off, read=n + 1))
    except Exception:
        return None
    if _crc8(dados[:n], MAGIC ^ i) != dados[n]:
        return None
    v = ustruct.unpack(fmt, dados[:n])
    return v if _valido(nome, v) else None


def carregar(hub):
    """(cal, gravados): cal = padrao() com o que estiver gravado por cima;
    gravados = nomes dos blocos que vieram do hub."""
    cal = padrao()
    gravados = []
    try:
        cab = ustruct.unpack(CABECALHO, bytes(hub.system.storage(0, read=2)))
    except Exception:
        return cal, gravados
    if cab[0] != MAGIC or cab[1] != VERSAO:
        return cal, gravados
    for nome, _, _ in BLOCOS:
        v = _ler_bloco(hub, nome)
        if v is None:
            continue
        gravados.append(nome)
        if nome == "geom":
            cal["roda"] = v[0]
            cal["bitola"] = v[1]
        elif nome == "cor":
            cal["cor"] = [(v[1 + 2 * i], v[2 + 2 * i]) for i in range(v[0])]
        else:
            cal[nome] = tuple(v)
    return cal, gravados


def salvar(hub, nome, valores):
    """Grava um bloco e confere lendo de volta. → True se gravou.

    geom: (roda, bitola); cor: [(preto, branco), ...] na ordem de
    config.SENSORES; preciso/relampago: os 9 campos de config.CAMPOS_PERFIL.
    """
    if nome == "cor":
        v = [len(valores)]
        for k in range(2):
            par = valores[k] if k < len(valores) else (0, 0)
            v.append(int(par[0]))
            v.append(int(par[1]))
        valores = v
    elif nome != "geom":
        valores = [int(x) for x in valores]
    i, off, fmt = _bloco(nome)
    if not _valido(nome, tuple(valores)):
        return False
    try:
        dados = ustruct.pack(fmt, *valores)
        cab = ustruct.unpack(CABECALHO, bytes(hub.system.storage(0, read=2)))
        if cab[0] != MAGIC or cab[1] != VERSAO:
            # 1ª gravação desta versão no hub (vazio, ou com a v2 do CoopBot):
            # zera tudo, para nenhuma sobra antiga passar por bloco válido.
            hub.system.storage(0, write=bytes(TAMANHO))
        hub.system.storage(0, write=ustruct.pack(CABECALHO, MAGIC, VERSAO))
        hub.system.storage(off, write=dados + bytes([_crc8(dados, MAGIC ^ i)]))
    except Exception:
        return False
    return _ler_bloco(hub, nome) is not None
