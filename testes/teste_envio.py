"""Envio ao hub: blob multi-arquivo e build de competição (sem hub)."""

from ferramentas import envio
from ferramentas.cli import verificar


def _blobs():
    blobs = verificar(silencioso=True)
    assert blobs and set(blobs) == {"robo", "maker"}
    return blobs


def teste_ler_e_montar_blob_ida_e_volta():
    blob = _blobs()["robo"]
    modulos = envio.ler_blob(blob)
    nomes = [n for n, _ in modulos]
    assert nomes[0] == "__main__"
    assert {"tbr", "config", "rotinas_cal", "saidas"} <= set(nomes)
    assert envio.montar_blob(modulos) == blob


def teste_build_competicao_troca_so_rotinas_cal():
    blob = _blobs()["robo"]
    novo = envio.build_competicao(blob)
    antes, depois = dict(envio.ler_blob(blob)), dict(envio.ler_blob(novo))
    assert list(antes) == list(depois)
    for nome in antes:
        if nome != "rotinas_cal":
            assert antes[nome] == depois[nome]
    assert len(depois["rotinas_cal"]) < 300
    assert len(blob) - len(novo) > 10000
    assert "rotina_cor" not in depois


def teste_sem_musica_troca_so_o_modulo_musica():
    blob = _blobs()["robo"]
    novo = envio.sem_musica(blob)
    antes, depois = dict(envio.ler_blob(blob)), dict(envio.ler_blob(novo))
    assert list(antes) == list(depois)
    for nome in antes:
        if nome != "musica":
            assert antes[nome] == depois[nome]
    assert len(depois["musica"]) < len(antes["musica"])
    assert len(blob) - len(novo) > 100


def teste_etapa_imprime_tempo():
    linhas = []
    with envio.etapa("envio", saida=linhas.append) as info:
        info["extra"] = " — x"
    assert linhas[0].startswith("⏱ envio ") and linhas[0].endswith(" s — x")


def teste_ble_dois_hubs_maker_antes_e_logs(monkeypatch, tmp_path):
    import asyncio

    from ferramentas import cli

    ordem = []

    async def falso(dispositivo, blob, rodar, ao_receber, rotulo, pronto=None):
        ordem.append(("inicio", rotulo))
        ao_receber("MAKER esperando\r" if rotulo == "maker" else "ola do robo")
        await asyncio.sleep(0.01)
        if pronto is not None:
            pronto.set()
        ordem.append(("fim", rotulo))
        return 0

    async def varrer(quais, nome=None):
        return {q: q.upper() for q in quais}

    monkeypatch.setattr(envio, "enviar", falso)
    monkeypatch.setattr(cli, "_varrer", varrer)
    monkeypatch.setattr(cli, "RAIZ", tmp_path)
    codigo = cli._ble(["maker", "robo"], {"maker": b"m", "robo": b"r"}, True, False)
    assert codigo == 0
    assert ordem[0] == ("inicio", "maker")
    assert ordem.index(("inicio", "robô")) > 0
    logs = sorted(p.name for p in tmp_path.rglob("*.txt"))
    assert [n.split("_", 1)[1] for n in logs] == ["maker.txt", "robo.txt"]
    texto = next(p for p in tmp_path.rglob("*_robo.txt")).read_text()
    cabecalho, resto = texto.split("\n", 1)
    # tmp_path não é um repositório: git=? e sujo=?, mas o blob identifica o programa.
    assert cabecalho.startswith("# tbr git=") and cabecalho.endswith("blob=4dc7c9ec")
    assert resto == "ola do robo\n"


def teste_ble_erro_vira_codigo_1(monkeypatch, capsys):
    from ferramentas import cli

    async def falha(*a, **k):
        raise OSError("sem hub")

    async def varrer(quais, nome=None):
        return {"robo": "R"}

    monkeypatch.setattr(envio, "enviar", falha)
    monkeypatch.setattr(cli, "_varrer", varrer)
    assert cli._ble(["robo"], {"robo": b"r"}, False, True) == 1
    assert "ERRO no hub do robô: OSError: sem hub" in capsys.readouterr().out


def teste_ble_sem_hub_achado(monkeypatch):
    from ferramentas import cli

    async def varrer(quais, nome=None):
        return None

    monkeypatch.setattr(cli, "_varrer", varrer)
    assert cli._ble(["robo"], {"robo": b"r"}, False, True) == 1


# --- varredura: qual hub é o robô ----------------------------------------------------
class _Adv:
    def __init__(self, nome):
        from pybricksdev.ble.pybricks import PYBRICKS_SERVICE_UUID
        self.local_name = nome
        self.service_uuids = [PYBRICKS_SERVICE_UUID]


class _Disp:
    def __init__(self, endereco):
        self.address = endereco


def _scanner_falso(anuncios):
    """BleakScanner que anuncia `anuncios` [(nome, endereço)] ao entrar."""
    class Scanner:
        def __init__(self, detection_callback):
            self.cb = detection_callback

        async def __aenter__(self):
            for nome, endereco in anuncios:
                self.cb(_Disp(endereco), _Adv(nome))
            return self

        async def __aexit__(self, *exc):
            return False
    return Scanner


def _varrer(monkeypatch, anuncios, quais=("robo",), respostas=(), **kw):
    import asyncio

    import bleak

    from ferramentas import cli
    monkeypatch.setattr(bleak, "BleakScanner", _scanner_falso(anuncios))
    monkeypatch.setattr(cli, "ESPERA_OUTROS_S", 0.05)
    fila = list(respostas)
    perguntas = []

    def ler(texto):
        perguntas.append(texto)
        return fila.pop(0)
    achados = asyncio.run(cli._varrer(list(quais), timeout=1.0, ler=ler, **kw))
    return achados, perguntas


def teste_varrer_um_hub_so_nao_pergunta(monkeypatch):
    achados, perguntas = _varrer(monkeypatch, [("robo2", "AA")])
    assert achados["robo"].address == "AA" and perguntas == []


def teste_varrer_dois_hubs_pergunta_qual(monkeypatch):
    anuncios = [("outra_equipe", "AA"), ("robo2", "BB"), ("overclockm8", "CC")]
    achados, perguntas = _varrer(monkeypatch, anuncios, quais=("robo", "maker"),
                                 respostas=["2"])
    assert len(perguntas) == 1
    assert achados["robo"].address == "BB" and achados["maker"].address == "CC"


def teste_varrer_escolha_invalida_desiste(monkeypatch):
    achados, _ = _varrer(monkeypatch, [("a", "AA"), ("b", "BB")], respostas=["9"])
    assert achados is None


def teste_varrer_com_nome_ignora_os_outros(monkeypatch):
    achados, perguntas = _varrer(monkeypatch, [("a", "AA"), ("robo2", "BB")], nome="robo2")
    assert achados["robo"].address == "BB" and perguntas == []
