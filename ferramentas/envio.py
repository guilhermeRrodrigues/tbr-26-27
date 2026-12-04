"""Envio do programa ao hub por BLE, no mesmo processo do `tbr`.

Antes o `tbr` abria `python -m pybricksdev run ble` num subprocesso, que
varria o Bluetooth de novo e recompilava o programa. Aqui o hub achado na
varredura do `tbr` é usado direto, o blob é o que o `verificar` já compilou e
cada etapa é cronometrada (⏱).

Build de competição: `trocar_modulo` remonta o blob multi-arquivo trocando
`rotinas_cal` por um módulo mínimo sem rotinas, ~15 KB a menos no envio.
"""

import asyncio
import contextlib
import struct
import time

# Módulo que substitui rotinas_cal na build de competição. O main.py só usa
# ROTINAS; BUILD aparece no DIAG do boot. Sem sensor de cor, não sobra rotina.
STUB_ROTINAS = ('ROTINAS = ()\n'
                'BUILD = "competicao (sem rotinas)"\n')

# Módulo que substitui musica na build sem --musica: a melodia não vai ao hub.
# O main.py só chama comecar() e tick(); as duas não fazem nada aqui.
STUB_MUSICA = ('def comecar():\n'
               '    pass\n'
               '\n'
               'def tick():\n'
               '    pass\n')


# --- cronômetro ----------------------------------------------------------------------
@contextlib.contextmanager
def etapa(nome, saida=print):
    """Imprime `⏱ <nome> 1,8 s` no fim do bloco. O dict entregue aceita um
    complemento em ["extra"] (ex.: taxa de envio)."""
    info = {"extra": ""}
    t0 = time.perf_counter()
    try:
        yield info
    finally:
        dt = time.perf_counter() - t0
        saida("⏱ %s %s s%s" % (nome, ("%.1f" % dt).replace(".", ","), info["extra"]))


# --- blob multi-arquivo --------------------------------------------------------------
def ler_blob(blob):
    """[(nome, mpy)] do formato `[u32 tamanho][nome\\0][mpy]...` do pybricksdev."""
    modulos = []
    i = 0
    while i < len(blob):
        if i + 4 > len(blob):
            raise ValueError("blob truncado no tamanho (byte %d)" % i)
        (tam,) = struct.unpack_from("<I", blob, i)
        i += 4
        fim_nome = blob.index(b"\0", i)
        nome = blob[i:fim_nome].decode()
        i = fim_nome + 1
        if i + tam > len(blob):
            raise ValueError("blob truncado no módulo %s" % nome)
        modulos.append((nome, bytes(blob[i:i + tam])))
        i += tam
    return modulos


def montar_blob(modulos):
    partes = []
    for nome, mpy in modulos:
        partes.append(struct.pack("<I", len(mpy)) + nome.encode() + b"\0" + mpy)
    return b"".join(partes)


def compilar_stub(nome, texto):
    from pybricksdev.compile import mpy_cross_v6
    proc, mpy = mpy_cross_v6.mpy_cross_compile(nome + ".py", texto)
    if proc.returncode != 0:
        raise RuntimeError("stub %s não compila: %s" % (nome, proc.stderr.decode()))
    return mpy


def trocar_modulo(blob, nome, mpy_novo):
    """O blob com o módulo `nome` trocado por `mpy_novo` (os outros intactos)."""
    modulos = ler_blob(blob)
    if nome not in [n for n, _ in modulos]:
        raise ValueError("módulo %s não está no programa" % nome)
    return montar_blob([(n, mpy_novo if n == nome else m) for n, m in modulos])


def build_competicao(blob):
    return trocar_modulo(blob, "rotinas_cal", compilar_stub("rotinas_cal", STUB_ROTINAS))


def sem_musica(blob):
    """Sem a flag --musica: o módulo musica vai como stub (a melodia não é enviada)."""
    return trocar_modulo(blob, "musica", compilar_stub("musica", STUB_MUSICA))


# --- envio ---------------------------------------------------------------------------
def _classe_hub():
    from pybricksdev.connections.pybricks import PybricksHubBLE

    class HubComSaida(PybricksHubBLE):
        """Hub que entrega cada linha do console a uma função, em vez de print()."""
        ao_receber = None

        def _line_handler(self, line):
            if self.ao_receber is not None:
                self.ao_receber(line.decode("utf-8", "replace"))

    return HubComSaida


async def enviar(dispositivo, blob, rodar, ao_receber, rotulo="robô", pronto=None):
    """Conecta, grava `blob` e, se `rodar`, inicia e espera o programa acabar,
    entregando cada linha do console a `ao_receber`. `pronto` (asyncio.Event),
    se dado, é ligado quando tudo acaba, mesmo com erro (o Maker não segura o robô)."""
    hub = _classe_hub()(dispositivo)
    hub.ao_receber = ao_receber
    hub.print_output = False
    try:
        with etapa("conexão (%s)" % rotulo):
            await hub.connect()
        with etapa("envio (%s)" % rotulo) as info:
            t0 = time.perf_counter()
            await hub.download_user_program(blob)
            dt = max(time.perf_counter() - t0, 1e-6)
            info["extra"] = (" — %.1f KB a %.1f KB/s" % (len(blob) / 1000.0,
                                                        len(blob) / 1000.0 / dt)
                             ).replace(".", ",")
        if not rodar:
            return 0
        hub._enable_line_handler = True
        hub._stdout_buf.clear()
        await hub.start_user_program()
        await hub._wait_for_user_program_stop()
        return 0
    except asyncio.CancelledError:
        # Ctrl+C: para o programa no hub antes de desconectar.
        with contextlib.suppress(Exception):
            await asyncio.wait_for(hub.stop_user_program(), 2)
        raise
    finally:
        if pronto is not None:
            pronto.set()
        with contextlib.suppress(Exception):
            await asyncio.wait_for(hub.disconnect(), 5)
