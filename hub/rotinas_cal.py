# Robô TBR 2026 — rotinas de calibração do menu (v3)
# ==================================================
# Cada rotina aparece no menu com uma letra:
#   P  Portas   gira cada motor, confere o sinal do giro pelo giroscópio e mostra
#               os sensores (reta de ré, você confere a olho)
#   C  Cor      mede preto/branco de cada sensor passando sobre uma linha
#   G  Giro     escala do giroscópio (heading_correction): 10 voltas À MÃO
#               para cada lado contra o gabarito
#   R  Reta     anda 50 cm; você mede e corrige o diâmetro da roda
#   B  Bitola   gira 3 voltas pelos encoders e compara com o giroscópio
#   A  Anexo    mede, girando o anexo à mão, quantos graus ele abre a partir do
#               batente. Não grava nada.
#   D  Deriva   robô PARADO: quanto o rumo anda sozinho, solto e segurando
#   T  Teste    bateria de giros: erro e tempo de cada um
#   Z  Zero     fixa o rumo da MESA com o robô no gabarito (largada compensada)
#   K  Sintonia afina os perfis PRECISO e RELAMPAGO girando ±90 no lugar
#               (~4 min) e grava; os perfis valem NA HORA, sem reiniciar
#   S  Show     os truques do giroscópio (empurre e ele volta, tique-taque,
#               10 voltas, quadrado...): ◀ ▶ escolhem, central roda, X sai.
#               É também o teste de aceite. Precisa de ~60 x 40 cm livres.
#
# Os valores são gravados no hub (calibracao.py, storage v3). R e B ENCERRAM o
# programa depois de gravar: a geometria só vale no próximo início. Durante a
# rotina: setas ◀ ▶ respondem, o central confirma. Ordem para um robô novo:
# P, C, G, R, B, K e S.
#
# Roda NO HUB. Dialeto do hub: formatação com %, sem f-strings, sem anotações.

from pybricks.parameters import Axis, Button, Color, Stop
from pybricks.tools import wait, StopWatch

import calibracao
import config
import tbr
# A rotina C mora em rotina_cor.py: a build de competição leva só ela.
from rotina_cor import _soltar_botoes, _esperar_central, _ok, cor

try:
    from urandom import randint
except ImportError:
    randint = None

VOLTAS_GIRO = 10
# heading_correction aceito: o firmware só aceita 360±15.
HC_MIN, HC_MAX = 345.0, 375.0
HC_DIVERGENCIA_MAX = 0.3            # graus por volta entre horário e anti-horário
DERIVA_S = 30                       # fase solta (coast)
# Fase segurando: medida pelos encoders, inteiros. 1 grau de motor = roda /
# (2 x bitola) ~ 0,25 grau de rumo; em 60 s a resolução é ~0,25 grau/min.
DERIVA_HOLD_S = 60
TESTE_GIROS = (90, -90, 180, -180, 45, -45, 30, -30, 135, -135, 10, -10)
TESTE_ASSENTA_MS = 300              # depois do giro: assenta, e o rastro (@C) continua
RETA_CM = 50
BITOLA_GRAUS = 1080                 # 3 voltas


def _gravar_geom(roda, bitola):
    # A geometria entra no DriveBase só quando ele nasce: gravou, encerra o
    # programa (SystemExit não é Exception: o menu não a segura).
    gravou = calibracao.salvar(tbr.hub, "geom", (roda, bitola))
    _ok(gravou)
    if gravou:
        print("REINICIE o programa: a geometria nova vale a partir do proximo inicio.")
        raise SystemExit


def _ajustar(valor, minimo, maximo):
    # ◀ ▶ mudam o número mostrado na matriz; o central confirma.
    _soltar_botoes()
    while True:
        tbr.hub.display.number(valor)
        b = tbr.hub.buttons.pressed()
        if Button.LEFT in b and valor > minimo:
            valor -= 1
        elif Button.RIGHT in b and valor < maximo:
            valor += 1
        elif Button.CENTER in b:
            _soltar_botoes()
            return valor
        wait(180)


def _rumo_rodas():
    # Rumo só pelos encoders (graus): o que o robô girou DE VERDADE enquanto o
    # giroscópio o segura (rotina D).
    return ((tbr._roda_esq.angle() - tbr._roda_dir.angle()) * tbr.cal["roda"]
            / (2.0 * tbr.cal["bitola"]))


def portas():
    """Gira cada motor, um por vez, confere o giro e mostra os sensores."""
    print("=== Portas ===")
    print("Cada roda deve girar PARA A FRENTE; o robo deve andar 10 cm RETO e")
    print("PARA A FRENTE (se for de re, so o seu olho ve: confira).")
    tbr.parar_tudo()
    for porta, motor in ((config.PORTA_RODA_DIR, tbr._roda_dir),
                         (config.PORTA_RODA_ESQ, tbr._roda_esq)):
        tbr.hub.display.char(tbr._letra(porta))
        print("Roda porta %s girando 360 graus" % tbr._letra(porta))
        motor.run_angle(300, 360)
        wait(400)
    for a in tbr._anexos:
        if a.motor is None:
            print("Anexo %s (porta %s): AUSENTE" % (a.nome, tbr._letra(a.porta)))
            continue
        tbr.hub.display.char(tbr._letra(a.porta))
        print("Anexo %s (porta %s): +90 e volta" % (a.nome, tbr._letra(a.porta)))
        a.motor.run_angle(300, 90)
        a.motor.run_angle(300, -90)
        wait(300)
    # Reta de 10 cm e giro de 90 graus SÓ pelos encoders: com o giroscópio
    # ligado, rodas trocadas viram realimentação positiva e o robô rodopia
    # antes do teste. O giroscópio tem de ver +90 (horário); -90 = rodas
    # trocadas no config; perto de 0 = o sentido de UMA roda está trocado (a
    # reta de 10 cm vira giro no lugar e o giro vira reta).
    tbr.zerar_rumo()
    tbr.usar_giroscopio(False)
    try:
        tbr.hub.display.char("^")
        h0 = tbr.hub.imu.heading()
        tbr.andar(10, tbr.LENTO)
        wait(300)
        inicio = tbr.hub.imu.heading()
        tbr.girar(90, tbr.LENTO)
        wait(300)
        visto = tbr.hub.imu.heading() - inicio
    finally:
        tbr.parar_tudo()
        tbr.usar_giroscopio(True)
    print("Reta de 10 cm: o giroscopio viu %+.0f graus (deve ser ~0)" % (inicio - h0))
    if 60 < visto < 120:
        print("Giro OK: comandado +90, giroscopio viu %+.0f" % visto)
        print("Se a reta de 10 cm foi DE RE: troque so PORTA_RODA_DIR <-> PORTA_RODA_ESQ.")
        tbr.hub.display.char("V")
        tbr.hub.speaker.beep(900, 150)
    else:
        if -120 < visto < -60:
            print("GIRO INVERTIDO: comandado +90, giroscopio viu %+.0f." % visto)
            print("Reta PARA A FRENTE: troque PORTA_RODA_DIR <-> PORTA_RODA_ESQ e")
            print("SENTIDO_RODA_DIR <-> SENTIDO_RODA_ESQ em config.py.")
            print("Reta DE RE: inverta os dois SENTIDO_RODA_* (so eles).")
        else:
            print("GIRO ESTRANHO: comandado +90, giroscopio viu %+.0f." % visto)
            print("Se a reta de 10 cm girou no lugar, o SENTIDO_RODA_* de UMA roda")
            print("esta trocado; senao, roda patinando ou motor solto.")
        tbr.hub.display.char("X")
        tbr.hub.light.on(Color.RED)
        tbr.hub.speaker.beep(200, 600)
    wait(1500)

    nomes = [n for n, _ in config.SENSORES if n in tbr._sensores]
    if not nomes:
        print("Nenhum sensor de cor conectado.")
        return
    print("Sensores %s: ◀ ▶ trocam, central sai" % nomes)
    _soltar_botoes()
    k = 0
    cores = (Color.ORANGE, Color.BLUE, Color.CYAN, Color.VIOLET)
    while True:
        b = tbr.hub.buttons.pressed()
        if Button.LEFT in b:
            k = (k - 1) % len(nomes)
            _soltar_botoes()
        elif Button.RIGHT in b:
            k = (k + 1) % len(nomes)
            _soltar_botoes()
        elif Button.CENTER in b:
            break
        tbr.hub.light.on(cores[k % len(cores)])
        tbr.hub.display.number(min(tbr.reflexao_crua(nomes[k]), 99))
        wait(100)
    _soltar_botoes()


def giro():
    """Escala do giroscópio: gire o robô À MÃO VOLTAS_GIRO voltas para cada lado."""
    print("=== Giro ===")
    print("Robo APOIADO no tapete, encostado no GABARITO. Central para INICIAR.")
    tbr.parar_tudo()
    tbr.hub.display.char("G")
    _esperar_central()
    b0 = tbr.hub.imu.rotation(-Axis.Z, calibrated=False)
    tbr.hub.light.on(Color.BLUE)
    print("1) Gire %d voltas no sentido HORARIO, sempre apoiado e sem pressa," % VOLTAS_GIRO)
    print("   volte ao gabarito e aperte o central.")
    _esperar_central()
    b1 = tbr.hub.imu.rotation(-Axis.Z, calibrated=False)
    tbr.hub.light.on(Color.CYAN)
    print("2) Agora %d voltas ANTI-HORARIO, de volta ao gabarito, e central." % VOLTAS_GIRO)
    _esperar_central()
    b2 = tbr.hub.imu.rotation(-Axis.Z, calibrated=False)
    # A média dos dois sentidos cancela o bias que entra durante as voltas.
    hor = abs(b1 - b0) / VOLTAS_GIRO
    anti = abs(b1 - b2) / VOLTAS_GIRO
    por_volta = (hor + anti) / 2.0
    diverg = abs(hor - anti)
    print("Horario %.2f | anti-horario %.2f | media %.2f graus brutos por volta"
          % (hor, anti, por_volta))
    print("Divergencia %.2f graus/volta; residuo depois de gravar: +-%.2f graus/volta"
          % (diverg, diverg / 2.0))
    if diverg > HC_DIVERGENCIA_MAX:
        print("Divergencia acima de %.1f: o robo escorregou, saiu do gabarito ou a" % HC_DIVERGENCIA_MAX)
        print("contagem de voltas errou. Repita.")
        _ok(False)
        return
    if HC_MIN <= por_volta <= HC_MAX:
        # Persiste sozinho no hub (não usa o storage). Imprime a tupla inteira:
        # o layout de settings() muda entre versões do firmware.
        tbr.hub.imu.settings(heading_correction=por_volta)
        print("IMU settings:", tbr.hub.imu.settings())
        _ok(True)
    else:
        print("Fora de %d-%d: contagem de voltas errada?" % (HC_MIN, HC_MAX))
        _ok(False)


def reta():
    """Anda RETA_CM; você mede quanto andou de verdade e corrige a roda."""
    print("=== Reta ===")
    print("Marque a posicao do eixo das rodas. Central para andar %d cm." % RETA_CM)
    tbr.hub.display.char("R")
    _esperar_central()
    tbr.zerar_rumo()
    tbr.andar(RETA_CM, tbr.LENTO)
    tbr.parar_tudo()
    print("Meca quanto ele andou. Na matriz: diferenca em MILIMETROS")
    print("(real - %d0). ◀ ▶ ajustam, central grava." % RETA_CM)
    erro_mm = _ajustar(0, -99, 99)
    real = RETA_CM * 10 + erro_mm
    nova = tbr.cal["roda"] * real / (RETA_CM * 10.0)
    print("roda: %.2f -> %.2f mm" % (tbr.cal["roda"], nova))
    _gravar_geom(nova, tbr.cal["bitola"])


def bitola():
    """Gira BITOLA_GRAUS só pelos encoders e compara com o giroscópio."""
    print("=== Bitola ===")
    print("Robo no tapete, com espaco para girar. Central para comecar.")
    tbr.hub.display.char("B")
    _esperar_central()
    tbr.zerar_rumo()
    tbr.usar_giroscopio(False)
    try:
        inicio = tbr.hub.imu.heading()
        tbr.girar(BITOLA_GRAUS, tbr.LENTO)
        wait(500)
        medido = abs(tbr.hub.imu.heading() - inicio)
    finally:
        tbr.parar_tudo()
        tbr.usar_giroscopio(True)
    print("Comandado %d graus, giroscopio mediu %.1f" % (BITOLA_GRAUS, medido))
    if medido < 90:
        _ok(False)
        return
    nova = tbr.cal["bitola"] * BITOLA_GRAUS / medido
    print("bitola: %.1f -> %.1f mm (1 grau de roda = %.2f graus de rumo)"
          % (tbr.cal["bitola"], nova, tbr.cal["roda"] / nova))
    _gravar_geom(tbr.cal["roda"], nova)


def anexo():
    """Mede quantos graus um anexo gira do batente até onde deve abrir."""
    print("=== Anexo ===")
    lista = [a for a in tbr._anexos if a.motor is not None]
    if not lista:
        print("Nenhum anexo conectado.")
        return
    print("Escolha o anexo com ◀ ▶ (numero na matriz) e aperte o central:")
    for k in range(len(lista)):
        print("  %d = %s (porta %s)" % (k + 1, lista[k].nome, tbr._letra(lista[k].porta)))
    k = 0
    _soltar_botoes()
    while True:
        tbr.hub.display.number(k + 1)
        b = tbr.hub.buttons.pressed()
        if Button.LEFT in b:
            k = (k - 1) % len(lista)
            _soltar_botoes()
        elif Button.RIGHT in b:
            k = (k + 1) % len(lista)
            _soltar_botoes()
        elif Button.CENTER in b:
            break
        wait(50)
    a = lista[k]
    print("1) Encoste o %s no BATENTE e aperte o central." % a.nome)
    a.motor.stop()                      # solto: mexe à mão
    tbr.hub.display.char("A")
    _esperar_central()
    a.motor.reset_angle(0)
    print("2) Leve o anexo A MAO ate onde ele deve ficar e aperte o central.")
    print("   (a matriz mostra dezenas de graus com sinal: -22 = -220 graus)")
    ultimo = None
    while Button.CENTER not in tbr.hub.buttons.pressed():
        g = a.motor.angle()
        tbr.hub.display.number(max(-99, min(99, int(g / 10))))
        if ultimo is None or abs(g - ultimo) >= 10:
            print("   %s: %d graus" % (a.nome, g))
            ultimo = g
        wait(50)
    _soltar_botoes()
    g = a.motor.angle()
    print("%s: %d graus a partir do batente (anexo_ir_para(\"%s\", %d))" % (a.nome, g, a.nome, g))
    if a.tipo == "linear" and a.graus_cm:
        print("   = %.1f cm (graus_por_cm %s)" % (g / float(a.graus_cm), a.graus_cm))
    tbr.hub.light.on(Color.GREEN)
    tbr.hub.speaker.beep(900, 200)
    wait(1500)


def deriva():
    """Robô PARADO: quanto o rumo anda sozinho, solto (coast) e segurando (HOLD)."""
    print("=== Deriva ===")
    print("Robo parado no tapete, nada encostado. Central e NAO toque por %d s."
          % (DERIVA_S + DERIVA_HOLD_S))
    tbr.hub.display.char("D")
    _esperar_central()
    # Fase 1: tudo em coast, o firmware pode reestimar o bias.
    tbr.parar_tudo()
    wait(1500)
    h0 = tbr.db.angle()
    cron = StopWatch()
    parado_ms = 0
    while cron.time() < DERIVA_S * 1000:
        tbr.hub.display.number(min(99, DERIVA_S + DERIVA_HOLD_S - cron.time() // 1000))
        if tbr.hub.imu.stationary():
            parado_ms += 100
        wait(100)
    solto = (tbr.db.angle() - h0) * 60000.0 / cron.time()
    print("Solto:     %+.2f graus/min no giroscopio (parado %d%% do tempo)"
          % (solto, parado_ms * 100 // (DERIVA_S * 1000)))
    # Fase 2: segurando o rumo (HOLD). O giroscópio não vê a própria deriva: o
    # robô gira de verdade para segui-la, e quem vê são as rodas.
    tbr.zerar_rumo()
    tbr.virar_para(0)
    r0 = _rumo_rodas()
    cron.reset()
    while cron.time() < DERIVA_HOLD_S * 1000:
        tbr.hub.display.number(min(99, DERIVA_HOLD_S - cron.time() // 1000))
        wait(100)
    segurando = (_rumo_rodas() - r0) * 60000.0 / cron.time()
    resolucao = tbr.cal["roda"] / (2.0 * tbr.cal["bitola"]) * 60000.0 / cron.time()
    tbr.parar_tudo()
    print("Segurando: %+.2f graus/min de giro REAL (pelas rodas; resolucao %.2f)"
          % (segurando, resolucao))
    pior = max(abs(solto), abs(segurando))
    print("Em 2 min de partida: ~%.1f graus. Bom: < 0,3 graus/min." % (pior * 2))
    tbr.hub.display.number(max(-99, min(99, int(round(pior * 10)))))
    tbr.hub.light.on(Color.GREEN if pior < 0.3 else Color.YELLOW if pior < 1.0 else Color.RED)
    print("(a matriz mostra decimos de grau por minuto)")
    _esperar_central()


def teste_giro():
    """Bateria de giros: o erro final que o giroscópio vê e o tempo de cada um."""
    print("=== Teste de giro ===")
    print("Robo no tapete com espaco para girar, alinhado a uma marca.")
    print("Central para comecar; no fim ele volta a direcao inicial.")
    tbr.hub.display.char("T")
    _esperar_central()
    tbr.parar_tudo()
    wait(1000)
    tbr.zerar_rumo()
    erros = []
    tempos = []
    for alvo in TESTE_GIROS:
        rastro = []
        tbr._rastro = rastro
        try:
            cron = StopWatch()
            ok = tbr.virar_para(alvo)
            ms = cron.time()
            # Assenta (o erro medido é o que ficou) e o rastro segue no HOLD.
            while cron.time() < ms + TESTE_ASSENTA_MS:
                t = cron.time()
                ultimo = rastro[-1][0] if rastro else -tbr._RASTRO_MS
                if len(rastro) < tbr._RASTRO_MAX and t - ultimo >= tbr._RASTRO_MS:
                    rastro.append((t, int((tbr._alvo - tbr.db.angle()) * 100),
                                   int(tbr.db.state()[3] * 10)))
                wait(5)
        finally:
            tbr._rastro = None
        erro = tbr._norm180(tbr.rumo() - alvo)
        erros.append(abs(erro))
        tempos.append(ms)
        print("  virar_para(%+4d): %4d ms, erro %+.2f%s" % (alvo, ms, erro, "" if ok else " FALHOU"))
        # Rastro: @C,alvo,ms,erro (graus, alvo - rumo),taxa (graus/s). `tbr analisar` lê.
        for t, e, taxa in rastro:
            print("@C,%d,%d,%.2f,%.1f" % (alvo, t, e / 100.0, taxa / 10.0))
    tbr.virar_para(0)
    wait(300)
    tbr.parar_tudo()
    erros.sort()
    print("Erro medio %.2f | maximo %.2f graus | tempo medio %d ms"
          % (sum(erros) / len(erros), erros[-1], sum(tempos) // len(tempos)))
    print("Confira a marca no chao: o robo deve estar de novo na direcao inicial.")
    print("(o giroscopio nao ve o proprio erro de escala: a marca e a prova real)")
    tbr.hub.display.number(min(99, int(round(erros[-1] * 10))))
    _esperar_central()


def referencia():
    """Fixa o rumo da MESA: robô no gabarito, apontando para a direção 0."""
    print("=== Referencia da mesa ===")
    print("Robo no GABARITO, na direcao da 1a saida. Central e solte o robo.")
    tbr.hub.display.char("Z")
    _esperar_central()
    tbr.parar_tudo()
    wait(1200)
    tbr.definir_mesa(0)
    print("Referencia fixada: as proximas largadas sao medidas contra ela.")
    tbr.hub.light.on(Color.GREEN)
    tbr.hub.speaker.beep(900, 200)
    wait(800)


# --- K: sintonia automática ---------------------------------------------------------
# Gira no lugar ±90 com cada candidato de perfil e mede pelo giroscópio quanto
# leva para ASSENTAR (a até POUSO_TOL do alvo, girando a menos de K_TAXA, por
# K_ASSENTAR_MS), quanto passa do alvo e o erro que fica. Busca por
# coordenadas: um campo por vez, fica o valor de menor nota. A nota é o tempo
# de assentar (ms) mais as multas: não assentou, erro acima de K_ERRO_OK e
# passou acima do limite do perfil. Os perfis gravados valem na hora.
K_JANELA_MS = 1500
K_ASSENTAR_MS = 100
K_FICAR_MS = 250            # assentado tanto tempo: o giro acabou, pula o resto
K_SOLTO_MS = 150            # _k_rearmar: solto, e depois segurando o rumo de novo
K_REARMAR_MS = 400
# Instável: o erro passou do giro pedido mais K_INSTAVEL. O candidato leva a
# pior nota, o robô solta e a busca segue; K_INSTAVEIS_MAX deles e a K aborta
# (aí o suspeito é a fiação: rotina P).
K_INSTAVEL = 20.0
K_INSTAVEIS_MAX = 3
K_SOLTO_INSTAVEL_MS = 800
_k_instaveis = [0]


class _KInstavel(Exception):
    pass
K_TAXA = config.POUSO_PARADO_VEL    # graus/s: o mesmo "parado" do _esperar
K_GIROS = (90, -90, 90, -90, 90, -90)     # 6: o prende-e-solta do atrito é ruidoso
K_CONF_GIROS = (90, -90, 30, -30, 180, -180, 90, -90, 30, -30)
# Erro sem multa: o mesmo pouso aceito na linguagem (a equipe aceita 1 grau;
# multar abaixo disso faria a K escolher perfis mais lentos).
K_ERRO_OK = config.POUSO_TOL
K_MULTA_NAO_ASSENTOU = 2000
K_MULTA_ERRO = 2000         # por grau acima de K_ERRO_OK
K_MULTA_PASSOU = 1000       # por grau acima do limite do perfil
K_PASSOU_MAX = {tbr.PRECISO: 0.5, tbr.RELAMPAGO: 1.0}
# CoopBot, 12/11: o DriveBase usa o kp cheio também com erro pequeno, e o
# robô para onde kp x erro não vence mais o atrito de girar no lugar (kp 150%:
# ~1,5 grau; 300%: ~0,4). O kp vem primeiro; o ki só fura o resto. zona fica
# 0 (zona >= 1 desliga o integral justo abaixo de 1 grau) e taxa_i não pesa:
# ela só corta o integral com erro acima dela.
# kd age sobre a velocidade que o giroscópio mede (com atraso): no CoopBot,
# kd 250 já não assentava e 400 disparou o robô. Não estende.
K_KD = (50, 100, 150, 200)
# acel: o robô novo (14/11) é mais pesado que o CoopBot e passava 3 a 11 graus
# do alvo com 1000: a lista desce até 600 (o valor de agora também concorre).
K_BUSCA_PRECISO = (
    ("kp", (200, 300, 400, 550, 700)),
    ("ki", (0, 25, 50, 100, 200)),
    ("kd", K_KD),
    ("acel", (600, 1500, 2500)),
)
# A vel do PRECISO fica a do perfil (200 no robô novo, baixada a pedido da
# equipe para o giro ficar suave): num 90 graus, 300 economizaria ~0,05 s e
# chegaria mais rápido ao fim, passando mais do alvo.
K_PRECISO_INICIO = (("zona", 0), ("taxa_i", 10))
# O melhor ficou na ponta de cima da lista: tenta x K_ESTENDER_X, até 2 vezes,
# enquanto melhorar (o robô novo pode pedir mais que o CoopBot).
K_ESTENDER = {"kp": 2000, "ki": 2000}     # campo: teto (calibracao._valido)
K_ESTENDER_X = 1.35
K_ESTENDER_VEZES = 2
# vel: o motor grande (~1000 graus/s) leva o rumo a no máximo 1000 x roda /
# bitola graus/s. No robô novo (roda 60, bitola 130; a efetiva da rotina B é
# 153,77) são ~390 a 460 graus/s: acima disso a trajetória foge do robô. (No
# CoopBot, roda 56 e bitola ~100, eram ~570.)
K_BUSCA_RELAMPAGO = (
    ("acel", (3000, 5000, 8000)),
    ("vel", (350, 400)),
)


def _k_campo(nome):
    return config.CAMPOS_PERFIL.index(nome)


def _k_aplicar(perfil, p):
    tbr._perfis[perfil] = tuple(p)
    tbr._aplicado = None
    tbr._aplicar_perfil(perfil)
    tbr._ajustar(None, None, p[7], p[8])


def _k_extremos(base):
    # Aplica (sem girar) o maior e o menor valor de cada lista: se o firmware
    # recusar algum, a exceção sai no 1º segundo, não no meio da busca.
    for pegar in (max, min):
        p = list(base)
        for campo, valores in K_BUSCA_PRECISO + K_BUSCA_RELAMPAGO:
            i = _k_campo(campo)
            p[i] = pegar(valores + (p[i],))
        _k_aplicar(tbr.PRECISO, p)
        wait(100)
    _k_aplicar(tbr.PRECISO, base)


def _k_giro(rel):
    """Um giro relativo a partir do HOLD → (ms até assentar ou None, passou, erro final)."""
    alvo = tbr._alvo + rel
    tbr.db.turn(rel, then=Stop.HOLD, wait=False)
    tbr._alvo = alvo
    s = 1 if rel > 0 else -1
    cron = StopWatch()
    passou = 0.0
    inicio = None               # começo do trecho assentado em curso
    fim = []                    # (t, erro) dos últimos K_ASSENTAR_MS
    while True:
        tbr._checar()
        t = cron.time()
        e = alvo - tbr.db.angle()
        taxa = tbr.db.state()[3]
        if -e * s > passou:
            passou = -e * s
        if abs(e) > abs(rel) + K_INSTAVEL:
            raise _KInstavel()
        fim.append((t, e))
        while fim[0][0] < t - K_ASSENTAR_MS:
            fim.pop(0)
        if abs(e) <= config.POUSO_TOL and abs(taxa) <= K_TAXA:
            if inicio is None:
                inicio = t
        else:
            inicio = None
        if (inicio is not None and t - inicio >= K_FICAR_MS) or t >= K_JANELA_MS:
            break
        wait(5)
    if inicio is not None and t - inicio < K_ASSENTAR_MS:
        inicio = None
    erro = sum(x[1] for x in fim) / len(fim)
    return inicio, passou, erro


def _k_rearmar():
    # O pbio só zera o integrador quando o controle MUDA de tipo (control.c,
    # set_control_type): girando em HOLD, o integral de um candidato ruim
    # passaria para o próximo, e ele desenrola devagar (taxa_i). Solta e volta
    # a segurar o rumo inteiro _alvo: cada candidato começa limpo.
    tbr.db.stop()
    wait(K_SOLTO_MS)
    tbr._alvo = tbr._perto(tbr._alvo, tbr.db.angle())
    tbr.db.turn(tbr._alvo, then=Stop.HOLD, wait=False, absolute=True)
    cron = StopWatch()
    while cron.time() < K_REARMAR_MS:
        tbr._checar()
        wait(10)


def _k_rodar(perfil, p, giros):
    _k_aplicar(perfil, p)
    _k_rearmar()
    res = []
    try:
        for rel in giros:
            res.append(_k_giro(rel))
    except _KInstavel:
        tbr.db.stop()
        wait(K_SOLTO_INSTAVEL_MS)       # para de chacoalhar
        _k_instaveis[0] += 1
        print("  candidato INSTAVEL (o robo disparou): solto e sigo")
        if _k_instaveis[0] >= K_INSTAVEIS_MAX:
            tbr.parar_tudo()
            tbr._girar_ao_contrario()
            print("%d candidatos instaveis." % _k_instaveis[0])
            raise tbr.SaidaAbortada()
        return [(None, 99.0, 99.0)] * len(giros)
    return res


def _k_nota(perfil, giros):
    # → (nota, t médio, passou máximo, |erro| máximo)
    lim = K_PASSOU_MAX[perfil]
    nota = 0.0
    soma_t = 0
    passou = 0.0
    erro = 0.0
    for t, ps, e in giros:
        if t is None:
            t = K_JANELA_MS
            nota += K_MULTA_NAO_ASSENTOU
        soma_t += t
        nota += (t + K_MULTA_ERRO * max(0.0, abs(e) - K_ERRO_OK)
                 + K_MULTA_PASSOU * max(0.0, ps - lim))
        passou = max(passou, ps)
        erro = max(erro, abs(e))
    n = len(giros)
    return nota / n, soma_t // n, passou, erro


def _k_buscar(perfil, base, busca, cont):
    base = list(base)
    for campo, valores in busca:
        i = _k_campo(campo)
        melhor = None
        # O valor de agora sempre concorre: a busca nunca troca para pior.
        valores = sorted(set(tuple(valores) + (base[i],)))
        extra = 0
        k = 0
        while k < len(valores):
            v = valores[k]
            k += 1
            p = list(base)
            p[i] = v
            cont[0] += 1
            tbr.hub.display.number(cont[0] % 100)
            nota, t, passou, erro = _k_nota(perfil, _k_rodar(perfil, p, K_GIROS))
            print("@K,cand,%s,%s,%d,%d,%.2f,%.2f,%d" % (perfil, campo, v, t, passou, erro, nota))
            if melhor is None or nota < melhor[0]:
                melhor = (nota, v)
            if (k == len(valores) and campo in K_ESTENDER and melhor[1] == v
                    and extra < K_ESTENDER_VEZES):
                novo = min(K_ESTENDER[campo], int(v * K_ESTENDER_X))
                if novo > v:
                    valores.append(novo)
                    extra += 1
        base[i] = melhor[1]
        print("  %s: %s = %d (nota %d)" % (perfil, campo, melhor[1], melhor[0]))
    return base


def _k_pct(vals, q):
    vals = sorted(vals)
    return vals[int(round(q * (len(vals) - 1)))]


def _k_confirmar(perfil, p):
    giros = _k_rodar(perfil, p, K_CONF_GIROS)
    erros = [abs(g[2]) for g in giros]
    tempos = [(K_JANELA_MS if g[0] is None else g[0]) / 1000.0 for g in giros]
    print("@K,conf,%s,%d,%.2f,%.2f,%.2f,%.2f"
          % (perfil, len(giros), _k_pct(erros, 0.5), _k_pct(erros, 0.95),
             _k_pct(tempos, 0.5), _k_pct(tempos, 0.95)))
    print("  %s: passou max %.2f | nao assentou %d de %d"
          % (perfil, max(g[1] for g in giros), sum(1 for g in giros if g[0] is None), len(giros)))


def _k_mostrar(perfil, p):
    print("@K,perfil,%s,%s" % (perfil, ",".join("%s=%d" % (config.CAMPOS_PERFIL[i], p[i])
                                               for i in range(len(p)))))


def sintonia():
    """Afina PRECISO e RELAMPAGO girando ±90 no lugar, grava e aplica na hora."""
    print("=== Sintonia (K) ===")
    print("Robo NO CHAO, ~40 cm livres em volta, maos fora. Ele gira +-90")
    print("sozinho por ate ~5 min. Central comeca; durante, o central ABORTA e")
    print("volta aos perfis de antes sem gravar nada.")
    mv = tbr.hub.battery.voltage()
    print("Bateria %.2f V" % (mv / 1000.0))
    if mv < config.BATERIA_AVISO_MV:
        print("AVISO: bateria abaixo de %.1f V: carregue antes, a sintonia sai para"
              % (config.BATERIA_AVISO_MV / 1000.0))
        print("a bateria fraca (central comeca mesmo assim).")
        tbr.hub.speaker.beep(300, 400)
    tbr.hub.display.char("K")
    _esperar_central()
    antes = {tbr.PRECISO: tbr._perfis[tbr.PRECISO], tbr.RELAMPAGO: tbr._perfis[tbr.RELAMPAGO]}
    tbr.parar_tudo()
    tbr.hub.light.on(Color.YELLOW)
    wait(800)                           # a mão sai do robô
    tbr.zerar_rumo()
    tbr.hub.light.on(Color.BLUE)
    cont = [0]
    _k_instaveis[0] = 0
    feito = False
    try:
        tbr.virar_para(0)
        p = list(tbr._perfis[tbr.PRECISO])
        for campo, v in K_PRECISO_INICIO:
            p[_k_campo(campo)] = v
        _k_extremos(p)
        p = _k_buscar(tbr.PRECISO, p, K_BUSCA_PRECISO, cont)
        r = list(p)
        r[_k_campo("vel")] = antes[tbr.RELAMPAGO][_k_campo("vel")]   # a acel varre nesta
        kd = p[_k_campo("kd")]
        niveis = sorted(set(K_KD + (kd,)))
        j = niveis.index(kd)
        busca_r = K_BUSCA_RELAMPAGO + (("kd", tuple(niveis[max(0, j - 1):j + 2])),)
        r = _k_buscar(tbr.RELAMPAGO, r, busca_r, cont)
        tbr.hub.light.on(Color.CYAN)
        _k_confirmar(tbr.PRECISO, p)
        _k_confirmar(tbr.RELAMPAGO, r)
        feito = True
    except tbr.SaidaAbortada:
        print("ABORTADO: perfis de antes restaurados, nada gravado.")
    finally:
        tbr.parar_tudo()
        if not feito:
            tbr._perfis[tbr.PRECISO] = antes[tbr.PRECISO]
            tbr._perfis[tbr.RELAMPAGO] = antes[tbr.RELAMPAGO]
        tbr._aplicado = None
        tbr._aplicar_perfil(tbr._modo)
        tbr._despejar()
    _soltar_botoes()
    if not feito:
        tbr.hub.light.on(Color.RED)
        wait(1000)
        return
    _k_mostrar(tbr.PRECISO, p)
    _k_mostrar(tbr.RELAMPAGO, r)
    print("Bateria no fim %.2f V" % (tbr.hub.battery.voltage() / 1000.0))
    gravou = (calibracao.salvar(tbr.hub, "preciso", p)
              and calibracao.salvar(tbr.hub, "relampago", r))
    if gravou:
        tbr.hub.light.on(Color.GREEN)
        tbr.hub.speaker.beep(900, 200)
        print("Gravado. Os perfis novos JA valem (nao precisa reiniciar).")
    else:
        tbr.hub.light.on(Color.RED)
        tbr.hub.speaker.beep(200, 400)
        print("NAO gravado (valor fora da faixa ou falha no storage); valem so ate desligar.")
    wait(1000)


# --- S: show ----------------------------------------------------------------------
# Cada truque começa com o robô SOLTO e parado (tire a mão quando a luz ficar
# amarela): o rumo 0 é para onde ele aponta. Todos voltam ao rumo 0 e o erro
# impresso é o que o giroscópio vê depois de assentar 300 ms; o erro de escala
# do giroscópio só a marca no chão mostra.
SHOW_ASSENTAR_MS = 300
SHOW_SORTEIOS = 8
SHOW_SORTEIO_FIXO = (137, -62, 15, -171, 98, -120, 45, 170)


def _show_giro(alvo, vel):
    # (ms do comando, erro depois de assentar) de um virar_para.
    cron = StopWatch()
    ok = tbr.virar_para(alvo, vel)
    ms = cron.time()
    wait(SHOW_ASSENTAR_MS)
    erro = tbr._norm180(tbr.rumo() - alvo)
    return ms, erro, ok


def _show_resumo(nome, erros, tempos, mostrar_tempo=False):
    erros = sorted(abs(e) for e in erros)
    medio_ms = sum(tempos) // len(tempos)
    print("%s: erro medio %.2f | maximo %.2f graus | tempo medio %d ms"
          % (nome, sum(erros) / len(erros), erros[-1], medio_ms))
    if mostrar_tempo:
        tbr.hub.display.number(min(99, medio_ms // 10))
    else:
        tbr.hub.display.number(min(99, int(round(erros[-1] * 10))))


def _show_segura():
    print("Empurre, gire, puxe: ele volta. A matriz mostra o rumo. Central termina.")
    tbr.virar_para(0)
    _soltar_botoes()
    pior = 0.0
    while Button.CENTER not in tbr.hub.buttons.pressed():
        r = tbr.rumo()
        pior = max(pior, abs(r))
        tbr.hub.display.number(max(-99, min(99, int(round(r)))))
        tbr.hub.light.on(Color.GREEN if abs(r) < 0.5 else
                         Color.YELLOW if abs(r) < 5 else Color.RED)
        wait(50)
    _soltar_botoes()
    wait(SHOW_ASSENTAR_MS)
    print("Segura: maior desvio %.1f graus, voltou a %+.2f" % (pior, tbr.rumo()))


def _show_tique_taque(vel, nome, mostrar_tempo):
    erros = []
    tempos = []
    for i in range(10):
        alvo = 90 if i % 2 == 0 else 0
        ms, erro, ok = _show_giro(alvo, vel)
        erros.append(erro)
        tempos.append(ms)
        if mostrar_tempo:
            tbr.hub.display.number(min(99, ms // 10))
        print("  %s para %+4d: %4d ms, erro %+.2f%s" % (nome, alvo, ms, erro, "" if ok else " FALHOU"))
    _show_resumo(nome, erros, tempos, mostrar_tempo)


def _show_tique():
    _show_tique_taque(tbr.PRECISO, "tique-taque", False)


def _show_relampago():
    print("A matriz mostra o tempo de cada giro em centesimos de segundo.")
    _show_tique_taque(tbr.RELAMPAGO, "relampago", True)


def _show_voltas():
    cron = StopWatch()
    ok = tbr.girar(3600, tbr.RELAMPAGO)
    ms = cron.time()
    wait(SHOW_ASSENTAR_MS)
    erro = tbr.rumo()
    print("10 voltas: %d ms, erro %+.2f graus%s. Confira a marca no chao."
          % (ms, erro, "" if ok else " FALHOU"))
    tbr.hub.display.number(max(-99, min(99, int(round(erro * 10)))))


def _show_quadrado():
    for _ in range(4):
        tbr.andar(30)
        tbr.girar(90)
    wait(SHOW_ASSENTAR_MS)
    x, y, r = tbr.posicao()
    print("Quadrado: odometria (%.1f, %.1f) cm, rumo %+.2f. Confira a marca no chao."
          % (x, y, r))


def _sorteio():
    if randint is None:
        return SHOW_SORTEIO_FIXO
    alvos = []
    ant = 0
    while len(alvos) < SHOW_SORTEIOS:
        a = randint(-179, 180)
        if abs(tbr._norm180(a - ant)) >= 30:
            alvos.append(a)
            ant = a
    return alvos


def _show_aleatorios():
    erros = []
    tempos = []
    for alvo in list(_sorteio()) + [0]:
        ms, erro, ok = _show_giro(alvo, tbr.NORMAL)
        erros.append(erro)
        tempos.append(ms)
        tbr.hub.display.number(max(-99, min(99, int(round(erro * 10)))))
        print("  para %+4d: %4d ms, erro %+.2f%s" % (alvo, ms, erro, "" if ok else " FALHOU"))
    _show_resumo("aleatorios", erros, tempos)


def _show_zigue_zague():
    # Para em cada perna: giros secos de 90 graus. (Emendas com mudança de rumo
    # em sequência, parar=False, ainda não: o arco termina girando.)
    for i in range(4):
        tbr.andar_no_rumo(15, 45 if i % 2 == 0 else -45)
    tbr.voltar_base(tbr.NORMAL, de_re=True)
    tbr.virar_para(0)
    wait(SHOW_ASSENTAR_MS)
    x, y, r = tbr.posicao()
    print("Zigue-zague: de volta em (%.1f, %.1f) cm, rumo %+.2f" % (x, y, r))


# (nome, função): a ordem é a do submenu (1 a 7).
SHOW_TRUQUES = (
    ("empurre e eu volto", _show_segura),
    ("tique-taque 90 x10", _show_tique),
    ("10 voltas e volta ao 0", _show_voltas),
    ("quadrado de 30 cm", _show_quadrado),
    ("giros aleatorios", _show_aleatorios),
    ("zigue-zague", _show_zigue_zague),
    ("giro relampago x10", _show_relampago),
)


def _show_truque(k):
    nome, funcao = SHOW_TRUQUES[k]
    print(">>> truque %d: %s" % (k + 1, nome))
    tbr.parar_tudo()
    tbr.hub.light.on(Color.YELLOW)
    tbr.hub.display.number(k + 1)
    wait(800)                           # a mão sai do robô
    tbr.zerar_rumo()
    completo = False
    try:
        funcao()
        completo = True
    except tbr.SaidaAbortada:
        tbr.hub.light.on(Color.RED)
        print("ABORTADO pelo botao central")
    finally:
        tbr.parar_tudo()
        tbr.modo_giro(tbr.PRECISO)
        tbr._despejar()
    _soltar_botoes()
    if completo:
        tbr.hub.light.on(Color.GREEN)
        tbr.hub.speaker.beep(900, 150)
        wait(1200)                      # o resultado fica na matriz
    return completo


def show():
    """Os truques do giroscópio: ◀ ▶ escolhem 1 a 7 (X sai), central roda."""
    print("=== Show ===")
    for k in range(len(SHOW_TRUQUES)):
        print("  %d = %s" % (k + 1, SHOW_TRUQUES[k][0]))
    print("  X = volta ao menu. Durante um truque, o central aborta.")
    n = len(SHOW_TRUQUES) + 1
    k = 0
    _soltar_botoes()
    while True:
        if k < n - 1:
            tbr.hub.display.number(k + 1)
        else:
            tbr.hub.display.char("X")
        tbr.hub.light.on(Color.MAGENTA)
        b = tbr.hub.buttons.pressed()
        if Button.LEFT in b:
            k = (k - 1) % n
            _soltar_botoes()
        elif Button.RIGHT in b:
            k = (k + 1) % n
            _soltar_botoes()
        elif Button.CENTER in b:
            _soltar_botoes()
            if k == n - 1:
                return
            if _show_truque(k):
                k += 1                  # o próximo truque (o último leva ao X)
        wait(50)


# Entradas do menu: (letra, nome, função)
ROTINAS = (
    ("P", "Portas", portas),
    ("C", "Cor", cor),
    ("G", "Giro", giro),
    ("R", "Reta", reta),
    ("B", "Bitola", bitola),
    ("A", "Anexo", anexo),
    ("D", "Deriva", deriva),
    ("T", "Teste de giro", teste_giro),
    ("Z", "Referencia da mesa", referencia),
    ("K", "Sintonia", sintonia),
    ("S", "Show", show),                # último: ◀ a partir da saída 1 chega nele
)
