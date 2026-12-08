"""`tbr` — linha de comando do CoopBot.

    tbr verificar           confere o código do hub (sintaxe + dialeto MicroPython)
    tbr gravar [--usb]      verifica e grava o menu no hub (não roda)
    tbr rodar  [--usb]      verifica, grava, roda e mostra os print() do hub
    tbr rodar  --maker      os dois hubs: maker.py no Maker e o menu no robô, console junto
    tbr gravar --competicao build sem as rotinas de calibração (~37 % menos para enviar)
    tbr gravar --so-maker   só o 2º hub (Dispositivo Maker), com hub/maker.py
    tbr simular [N ...]     roda as saídas no PC com o tbr falso
    tbr analisar LOG...     tabelas a partir de logs do console (arquivos ou pastas)

`tbr rodar` grava todo o console do hub em logs/AAAA-MM-DD/HHMMSS.txt (com
--maker, HHMMSS_robo.txt e HHMMSS_maker.txt); `--sem-log` desliga.

Por BLE o envio é feito no próprio processo (uma varredura só, sem recompilar)
e cada etapa é cronometrada (⏱). Por USB continua o `pybricksdev run usb`.

Por BLE o hub é escolhido sozinho: o Maker é o hub NOME_MAKER e o robô é
qualquer outro hub Pybricks. Para forçar um: `tbr gravar --nome "Pybricks Hub"`.
"""

import argparse
import ast
import asyncio
import os
import subprocess
import sys
import time

from ferramentas import HUB

RAIZ = HUB.parent

PROGRAMA = HUB / "main.py"
PROGRAMA_MAKER = HUB / "maker.py"     # 2º hub: Dispositivo Maker (M8)


# --- verificar ---------------------------------------------------------------------
def _dialeto(caminho, arvore):
    """Problemas de dialeto do hub que o mpy-cross deixa passar."""
    problemas = []
    for no in ast.walk(arvore):
        if isinstance(no, ast.JoinedStr):
            problemas.append((no.lineno, "f-string: use formatação com %"))
        elif isinstance(no, ast.arg) and no.annotation is not None:
            problemas.append((no.lineno, "anotação de tipo em parâmetro"))
        elif isinstance(no, (ast.FunctionDef, ast.AsyncFunctionDef)) and no.returns is not None:
            problemas.append((no.lineno, "anotação de tipo no retorno"))
        elif isinstance(no, ast.AnnAssign):
            problemas.append((no.lineno, "anotação de tipo em variável"))
        elif isinstance(no, (ast.Import, ast.ImportFrom)):
            nomes = [a.name for a in no.names] if isinstance(no, ast.Import) else [no.module]
            for nome in nomes:
                if nome in ("struct", "math", "time", "os", "sys", "asyncio"):
                    problemas.append((no.lineno, "módulo '%s' não existe no hub "
                                      "(use u%s / pybricks.tools)" % (nome, nome)))
    return problemas


def verificar(silencioso=False):
    """Compila cada arquivo do hub com mpy-cross e confere o dialeto.
    → {"robo": blob, "maker": blob} se ok, False se não."""
    from pybricksdev.compile import compile_multi_file, mpy_cross_v6

    ok = True
    for caminho in sorted(HUB.glob("*.py")):
        texto = caminho.read_text(encoding="utf-8")
        proc, _ = mpy_cross_v6.mpy_cross_compile(caminho.name, texto)
        if proc.returncode != 0:
            ok = False
            msg = proc.stderr.decode("utf-8", "replace").strip().splitlines()
            print("ERRO %s: %s" % (caminho.name, " | ".join(msg[-2:])))
            continue
        for linha, msg in _dialeto(caminho, ast.parse(texto)):
            ok = False
            print("ERRO %s:%d: %s" % (caminho.name, linha, msg))
    if not ok:
        return False
    # Nome errado (ex.: `espera` em vez de `esperar`) compila, mas quebra o
    # programa no meio da saída. Rodar as saídas no simulador pega isso no PC.
    import contextlib
    import io

    from ferramentas import simular
    for i, (nome, funcao) in enumerate(simular.carregar_saidas(), 1):
        with contextlib.redirect_stdout(io.StringIO()):     # cala os print() das missões
            _, _, erro = simular.simular_saida(nome, funcao)
        if erro:
            ok = False
            print("ERRO na saída %d (%s): %s" % (i, nome, erro))
    if not ok:
        print("Dica: `tbr simular N` mostra os passos até o erro.")
        return False
    blob = asyncio.run(compile_multi_file(str(PROGRAMA), (6, 1)))
    blob_maker = asyncio.run(compile_multi_file(str(PROGRAMA_MAKER), (6, 1)))
    from ferramentas.hubconfig import constantes
    c = constantes()
    if len(blob) > c["PROGRAMA_MAX_BYTES"]:
        # Não impede: avisa antes de faltar memória no hub (MemoryError no boot).
        print("AVISO: programa com %d bytes, acima de PROGRAMA_MAX_BYTES (%d)."
              % (len(blob), c["PROGRAMA_MAX_BYTES"]))
    if not silencioso:
        print("OK: hub/ compila; programa empacotado com %d bytes (maker: %d)."
              % (len(blob), len(blob_maker)))
    # Os blobs já compilados vão direto para o envio (sem recompilar).
    return {"robo": blob, "maker": blob_maker}


# --- gravar / rodar ----------------------------------------------------------------
# Nome Bluetooth do 2º hub (Dispositivo Maker). O robô é qualquer outro hub
# Pybricks: com os dois ligados, o pybricksdev sozinho pegaria o primeiro que
# aparecesse.
NOME_MAKER = "overclockm8"
ROTULO = {"robo": "robô", "maker": "maker"}


# Sem --nome, depois do 1º candidato a robô a varredura continua este tempo:
# no pit há hubs de outras equipes, e o primeiro que anuncia não é o nosso.
ESPERA_OUTROS_S = 2.0


def _escolher_hub(candidatos, ler=input):
    """Com mais de um hub candidato a robô, pergunta qual. → BLEDevice ou None."""
    print("Mais de um hub Pybricks à vista (fora o %s):" % NOME_MAKER)
    for k, (local, dispositivo) in enumerate(candidatos, 1):
        print("  %d) %s (%s)" % (k, local, dispositivo.address))
    try:
        resposta = ler("Qual é o robô? [1-%d] " % len(candidatos)).strip()
    except EOFError:
        resposta = ""
    if resposta.isdigit() and 1 <= int(resposta) <= len(candidatos):
        return candidatos[int(resposta) - 1]
    print("ERRO: escolha inválida. Use --nome NOME para escolher direto.")
    return None


async def _varrer(quais, timeout=10.0, nome=None, ler=input):
    """{"robo"/"maker": BLEDevice} dos hubs pedidos, numa varredura só.
    Com `nome`, o hub pedido (um só) é o que tem esse nome ou endereço. Sem
    `nome`, o robô é qualquer hub Pybricks que não seja o Maker: havendo mais
    de um, a lista aparece e o usuário escolhe.

    É uma corrotina: no macOS o BLEDevice fica preso ao event loop do scanner,
    então a conexão tem de acontecer no MESMO asyncio.run da varredura."""
    from bleak import BleakScanner
    from pybricksdev.ble.pybricks import PYBRICKS_SERVICE_UUID

    loop = asyncio.get_running_loop()
    achados = {}
    candidatos = {}             # endereço -> (nome anunciado, BLEDevice)
    primeiro = []               # instante do 1º candidato a robô

    def visto(dispositivo, adv):
        if PYBRICKS_SERVICE_UUID not in adv.service_uuids or adv.local_name is None:
            return
        if nome is not None:
            if (adv.local_name.lower() != nome.lower()
                    and dispositivo.address.upper() != nome.upper()):
                return
            papel = quais[0]
        else:
            papel = "maker" if adv.local_name.lower() == NOME_MAKER.lower() else "robo"
        if papel not in quais:
            return
        if papel == "robo" and nome is None:
            if dispositivo.address not in candidatos:
                candidatos[dispositivo.address] = (adv.local_name, dispositivo)
                if not primeiro:
                    primeiro.append(loop.time())
            return
        if papel not in achados:
            achados[papel] = dispositivo
            print("Hub do %s: %s (%s)" % (ROTULO[papel], adv.local_name,
                                          dispositivo.address), flush=True)

    def completo():
        for q in quais:
            if q == "robo" and nome is None:
                if not primeiro or loop.time() - primeiro[0] < ESPERA_OUTROS_S:
                    return False
            elif q not in achados:
                return False
        return True

    async with BleakScanner(detection_callback=visto):
        fim = loop.time() + timeout
        while not completo() and loop.time() < fim:
            await asyncio.sleep(0.1)
    if candidatos:
        lista = list(candidatos.values())
        escolhido = lista[0] if len(lista) == 1 else _escolher_hub(lista, ler)
        if escolhido is None:
            return None
        achados["robo"] = escolhido[1]
        print("Hub do %s: %s (%s)%s" % (ROTULO["robo"], escolhido[0], escolhido[1].address,
                                        "  (use --nome %s para pular a espera)" % escolhido[0]
                                        if len(lista) == 1 else ""), flush=True)
    for q in quais:
        if q not in achados and nome is not None:
            print("ERRO: hub '%s' não encontrado. Está ligado?" % nome)
        elif q not in achados:
            print("ERRO: hub do %s não encontrado%s. Está ligado?"
                  % (ROTULO[q], " (%s)" % NOME_MAKER if q == "maker"
                     else " (qualquer hub Pybricks que não seja o %s)" % NOME_MAKER))
    return achados if len(achados) == len(quais) else None


def _cmd(programa, rodar, nome=None, usb=False):
    cmd = [sys.executable, "-m", "pybricksdev", "run", "usb" if usb else "ble"]
    if nome:
        cmd += ["--name", nome]
    cmd += ["--start", "--wait"] if rodar else ["--no-start"]
    cmd.append(str(programa))
    print("$ " + " ".join(cmd), flush=True)
    return cmd


# Sem buffer: com `| tee arquivo` o console do hub aparece na hora, e não só
# quando o programa termina.
_ENV = dict(os.environ, PYTHONUNBUFFERED="1")


def _usb(args, rodar):
    """Cabo USB: continua pelo `pybricksdev run usb` (subprocesso)."""
    programa = PROGRAMA_MAKER if args.so_maker else PROGRAMA
    if not rodar or getattr(args, "sem_log", False):
        return subprocess.call(_cmd(programa, rodar, args.nome, True), env=_ENV)
    caminho = _caminho_log("")
    with open(str(caminho), "w", encoding="utf-8") as log:
        log.write(_cabecalho_log())
        proc = subprocess.Popen(_cmd(programa, True, args.nome, True), env=_ENV, text=True,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, bufsize=1)
        try:
            for linha in proc.stdout:
                sys.stdout.write(linha)
                sys.stdout.flush()
                log.write(linha)
                log.flush()
            codigo = proc.wait()
        except KeyboardInterrupt:
            proc.terminate()
            codigo = proc.wait()
    _avisar_logs([caminho])
    return codigo


def _git(*args):
    try:
        r = subprocess.run(["git", "-C", str(RAIZ)] + list(args), capture_output=True,
                           text=True, timeout=5)
    except (OSError, subprocess.SubprocessError):
        return None
    return r.stdout.strip() if r.returncode == 0 else None


def _cabecalho_log(blob=None):
    """Primeira linha de todo log: a versão do código que rodou. `sujo` diz se
    hub/ tinha mudança não commitada; `blob` é o sha1 curto do programa enviado
    (identifica o que rodou mesmo com a árvore suja). O `tbr analisar` lê."""
    import hashlib
    sujo = _git("status", "--porcelain", "--", "hub")
    linha = "# tbr git=%s sujo=%s" % (_git("rev-parse", "--short", "HEAD") or "?",
                                      "?" if sujo is None else ("sim" if sujo else "nao"))
    if blob is not None:
        linha += " blob=%s" % hashlib.sha1(blob).hexdigest()[:8]
    return linha + "\n"


def _caminho_log(sufixo, carimbo=None):
    """logs/AAAA-MM-DD/HHMMSS<sufixo>.txt na raiz do repo (a pasta é criada)."""
    agora = carimbo or time.localtime()
    pasta = RAIZ / "logs" / time.strftime("%Y-%m-%d", agora)
    pasta.mkdir(parents=True, exist_ok=True)
    return pasta / (time.strftime("%H%M%S", agora) + sufixo + ".txt")


def _avisar_logs(caminhos):
    for c in caminhos:
        print("Log gravado em %s" % c, flush=True)
    print("Para ver as tabelas: tbr analisar %s" % " ".join(str(c) for c in caminhos),
          flush=True)


def _ble(papeis, blobs, rodar, sem_log, nome=None):
    """Acha os hubs `papeis` e grava (e roda) neles por BLE, tudo num asyncio.run só.

    Com dois hubs o Maker vai primeiro: o robô só começa quando o Maker diz
    "MAKER esperando" (ou termina/falha), senão um aviso logo no início
    poderia passar sem ninguém ouvir. Gravando sem rodar, um depois do outro.
    """
    from ferramentas import envio

    dois = len(papeis) > 1
    logs, abertos = {}, {}

    async def sessao():
        with envio.etapa("varredura"):
            achados = await _varrer(papeis, nome=nome)
        if achados is None:
            return None
        if rodar and not sem_log:
            agora = time.localtime()
            for papel in papeis:
                logs[papel] = _caminho_log("_" + papel if dois else "", agora)
                abertos[papel] = open(str(logs[papel]), "w", encoding="utf-8")
                abertos[papel].write(_cabecalho_log(blobs[papel]))
        maker_pronto = asyncio.Event()
        tarefas = []
        for papel in papeis:
            dispositivo, blob = achados[papel], blobs[papel]
            if papel == "robo" and dois:
                try:
                    await asyncio.wait_for(maker_pronto.wait(), 60)
                except asyncio.TimeoutError:
                    print("AVISO: o Maker não disse que está ouvindo em 60 s; "
                          "seguindo com o robô.")

            def ao_receber(linha, papel=papel):
                linha = linha.rstrip()
                print(("[%s] %s" % (ROTULO[papel], linha)) if dois else linha, flush=True)
                if papel in abertos:
                    abertos[papel].write(linha + "\n")
                    abertos[papel].flush()
                if papel == "maker" and "MAKER esperando" in linha:
                    maker_pronto.set()

            tarefas.append(asyncio.ensure_future(envio.enviar(
                dispositivo, blob, rodar, ao_receber, ROTULO[papel],
                maker_pronto if papel == "maker" else None)))
        return await asyncio.gather(*tarefas, return_exceptions=True)

    t0 = time.perf_counter()
    try:
        resultados = asyncio.run(sessao())
    except KeyboardInterrupt:
        resultados = [130]
    finally:
        for f in abertos.values():
            f.close()
    if resultados is None:
        return 1
    if not rodar:
        print(("⏱ total %.1f s" % (time.perf_counter() - t0)).replace(".", ","))
    codigo = 0
    for papel, r in zip(papeis, resultados):
        if isinstance(r, BaseException):
            print("ERRO no hub do %s: %s: %s" % (ROTULO[papel], type(r).__name__, r))
            codigo = 1
        elif r:
            codigo = r
    if logs:
        _avisar_logs([logs[p] for p in papeis if p in logs])
    return codigo


def _pybricksdev(args, rodar, blobs):
    if args.maker and (args.usb or args.nome):
        print("ERRO: --maker usa os dois hubs por Bluetooth; para um hub só por "
              "cabo ou por nome, use --so-maker ou tire o --maker.")
        return 1
    if args.usb:
        return _usb(args, rodar)
    papeis = ["maker", "robo"] if args.maker else ["maker" if args.so_maker else "robo"]
    return _ble(papeis, blobs, rodar, getattr(args, "sem_log", False), args.nome)


def _preparar(args):
    """verificar + a build do envio: sem --musica, sem a melodia; com --competicao,
    sem rotinas_cal. → blobs ou None."""
    blobs = verificar()
    if not blobs:
        return None
    if not getattr(args, "musica", False):
        from ferramentas import envio
        antes = len(blobs["robo"])
        blobs["robo"] = envio.sem_musica(blobs["robo"])
        print("Sem a musica (use --musica para incluir): %d bytes (era %d)."
              % (len(blobs["robo"]), antes))
    if getattr(args, "competicao", False):
        if args.usb or args.so_maker:
            print("ERRO: --competicao é só para o robô por Bluetooth (sem --usb/--so-maker).")
            return None
        from ferramentas import envio, simular
        if not simular.carregar_saidas():
            print("ERRO: --competicao sem nenhuma saída em saidas.SAIDAS deixaria o "
                  "menu vazio.")
            return None
        antes = len(blobs["robo"])
        blobs["robo"] = envio.build_competicao(blobs["robo"])
        print("Build de competição: %d bytes (era %d; sem rotinas de calibração)."
              % (len(blobs["robo"]), antes))
    return blobs


def gravar(args):
    blobs = _preparar(args)
    if not blobs:
        return 1
    codigo = _pybricksdev(args, False, blobs)
    if codigo == 0:
        print("Gravado. No hub: botão central para iniciar o programa.")
    return codigo


def rodar(args):
    blobs = _preparar(args)
    if not blobs:
        return 1
    return _pybricksdev(args, True, blobs)


# --- main ----------------------------------------------------------------------------
def main(argv=None):
    # Linha a linha também com `| tee`: senão as mensagens do PC saem fora de
    # ordem com o console do hub.
    sys.stdout.reconfigure(line_buffering=True)
    p = argparse.ArgumentParser(prog="tbr", description="Ferramentas do CoopBot (TBR 2026)")
    sub = p.add_subparsers(dest="comando", required=True)

    sub.add_parser("verificar", help="confere o código do hub")
    for nome, ajuda in (("gravar", "grava o menu no hub"),
                        ("rodar", "grava, roda e mostra a saída do hub")):
        sp = sub.add_parser(nome, help=ajuda)
        sp.add_argument("--usb", action="store_true", help="usa o cabo USB em vez de BLE")
        sp.add_argument("--nome", help="nome Bluetooth do hub (ou porta serial com --usb)")
        sp.add_argument("--maker", action="store_true",
                        help="os DOIS hubs: maker.py no %s e o menu no robô" % NOME_MAKER)
        sp.add_argument("--so-maker", action="store_true",
                        help="só o hub do Maker (%s), com maker.py" % NOME_MAKER)
        sp.add_argument("--competicao", action="store_true",
                        help="build enxuta, sem as rotinas de calibração (envio mais rápido)")
        sp.add_argument("--musica", action="store_true",
                        help="inclui a melodia do buzzer (tema de Mario); sem a flag não vai ao hub")
        if nome == "rodar":
            sp.add_argument("--sem-log", action="store_true",
                            help="não grava o console em logs/AAAA-MM-DD/")
    sp = sub.add_parser("analisar", help="tabelas a partir de logs do console do hub")
    sp.add_argument("logs", nargs="*", help="arquivos de log ou pastas (recursivo em *.txt)")
    sp.add_argument("--comparar", nargs=2, metavar=("A", "B"),
                    help="giros lado a lado entre dois logs/pastas")
    sp.add_argument("--csv", metavar="PASTA", help="exporta giros.csv, retas.csv e saidas.csv")
    sp = sub.add_parser("simular", help="roda as saídas no PC")
    sp.add_argument("saidas", nargs="*", type=int, help="números das saídas (padrão: todas)")
    sp.add_argument("--resumo", action="store_true", help="só os tempos, sem os passos")

    args = p.parse_args(argv)
    if args.comando == "verificar":
        return 0 if verificar() else 1
    if args.comando == "gravar":
        return gravar(args)
    if args.comando == "rodar":
        return rodar(args)
    if args.comando == "analisar":
        from ferramentas import analisar
        return analisar.main(args.logs, args.comparar, args.csv)
    if args.comando == "simular":
        from ferramentas import simular
        return simular.main(args.saidas, detalhado=not args.resumo)
    return 2


if __name__ == "__main__":
    sys.exit(main())
