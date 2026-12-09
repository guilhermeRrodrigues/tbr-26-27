# Robô TBR 2026 — configuração (linguagem v3)
# ============================================
# Tudo que descreve o HARDWARE e os limites de movimento mora aqui. As missões
# nunca usam números de porta ou de geometria: elas falam com o tbr.py.
#
# Robô novo da Final Nacional (em montagem): 2 motores grandes, rodas de 60 mm,
# sem sensor de cor (removido da linguagem) e dois anexos. Bitola ainda
# estimada. Trocou o hardware? Mude só este arquivo e rode P, G, R, B e K.
#
# Roda NO HUB (MicroPython/Pybricks). Dialeto do hub: formatação com %, sem
# f-strings, sem anotações de tipo.

from pybricks.parameters import Port, Direction

# Assinatura impressa no boot: no `tbr rodar` confirma qual programa subiu.
NOME_PROGRAMA = "TBR2026 v3"

# --- Rodas (as ÚNICAS portas obrigatórias) -----------------------------------
# Os motores de tração ficam ESPELHADOS: um dos dois é invertido para os dois
# empurrarem o robô para a frente com o mesmo sinal. A rotina P confere tudo:
# cada roda tem de girar para a frente e o giroscópio tem de ver +90 num giro
# para a direita. Se acusar "X", troque as portas DIR <-> ESQ (e os sentidos).
PORTA_RODA_DIR = Port.B
PORTA_RODA_ESQ = Port.F
SENTIDO_RODA_DIR = Direction.CLOCKWISE
SENTIDO_RODA_ESQ = Direction.COUNTERCLOCKWISE

# --- Anexos (0 a 4) -------------------------------------------------------------
# (nome, porta, sentido, tipo, graus_por_cm, curso_cm)
#   tipo "giro":   braço, garra, alavanca. Comandado em graus de motor.
#   tipo "linear": elevador, cremalheira, fuso. Além dos graus, anexo_cm() leva
#                  a uma altura em cm (0 a curso_cm), com graus_por_cm graus de
#                  motor por cm. Em "giro" os dois últimos números ficam 0.
# A missão chama pelo nome: anexo("garra", 90), anexo_cm("elevador", 12).
# Porta vazia só avisa no boot; mexer num anexo ausente dá erro com o nome dele.
ANEXOS = (
    ("anexo1", Port.A, Direction.CLOCKWISE, "giro", 0, 0),
    ("anexo2", Port.E, Direction.CLOCKWISE, "giro", 0, 0),
)
VEL_ANEXO = 500             # graus/s de motor
ANEXO_TETO_MS = 3000        # anexo_ate_travar: desiste depois disto
ANEXO_RECOLHER_TETO_MS = 1500   # anexo_recolher: desiste depois disto
# Detector de travada (ate_travar/recolher): ignora os primeiros
# ANEXO_ARRANQUE_MS (o motor ainda arranca) e dá por travado quando a
# velocidade fica abaixo de ANEXO_PARADO_VEL graus/s por ANEXO_PARADO_MS.
ANEXO_ARRANQUE_MS = 150
ANEXO_PARADO_VEL = 30
ANEXO_PARADO_MS = 100
# anexo(graus)/anexo_ir_para parado (abaixo de ANEXO_PARADO_VEL) antes do alvo
# por ANEXO_PRESO_MS: a até ANEXO_PERTO graus do alvo chegou; mais longe, travou.
ANEXO_PRESO_MS = 250
ANEXO_PERTO = 5             # graus de motor
ANEXO_RECOLHER_AVISO = 30   # graus: recolher achou o batente longe do 0, avisa

# --- Geometria padrão (vale até a calibração gravada) ---------------------------
# Roda de 60 mm, transmissão direta (a rotina R mede). Bitola ESTIMADA: a
# rotina B mede. 1 grau de roda vira roda/bitola graus de rumo: bitola maior =
# rumo mais fino (0,54 grau com 112 mm).
RODA_MM = 60.0
# Com use_gyro a bitola ESCALA O GANHO do giro (o firmware converte o erro de
# rumo em graus de roda por ela): em 14/11, 112, 130 e 153,77 passaram do alvo
# 0, 5 e 17 graus. Os perfis da rotina K valem para a bitola com que ela rodou:
# mudou a BITOLA_MM, rode a K de novo.
BITOLA_MM = 130.0           # medida com régua em 14/11 (centro a centro)
# Faixas de sanidade: valor fora delas no storage é tratado como corrompido.
RODA_MIN, RODA_MAX = 40.0, 100.0
BITOLA_MIN, BITOLA_MAX = 50.0, 250.0

# --- Retas (mm/s, mm/s^2) ---------------------------------------------------------
# Motor grande ~1000 graus/s em vazio = ~520 mm/s com roda de 60 mm. Acima de
# ~80% disso a roda de fora satura e o giroscópio perde a correção do rumo
# (pybricks support#1032): RAPIDO fica abaixo. A rotina K mede o máximo com a
# bateria do dia.
VEL_LENTO = 150
VEL_NORMAL = 300
VEL_RAPIDO = 400
VEL_MIN = 40                # abaixo disto é argumento trocado (vírgula?)
ACEL_RETA = 800
# Tolerância do "chegou" da distância (inteiros: o firmware só aceita inteiros).
TOL_RETA_MM = 2
TOL_RETA_VEL = 20           # mm/s

# --- Giro: os dois perfis do controle nativo -------------------------------------
# O giro e o rumo das retas são do DriveBase do firmware (controle em C a cada
# 5 ms). Um PERFIL é a afinação desse controle, e a rotina K mede e grava os
# dois no hub. Os valores abaixo são o ponto de partida antes da 1ª sintonia.
#
#   PRECISO    (padrão)  o mais rápido que assenta (a POUSO_TOL) SEM passar do alvo
#   RELAMPAGO            o mais rápido que assenta passando até ~1 grau
#
# Ordem dos campos (igual no storage e no @K):
#   kp, ki, kd  % do kp/kd PADRÃO do firmware no rumo (ki em % do kp padrão;
#               o firmware nasce com ki = 0, o servo comum usa 50)
#   zona        integral_deadzone, graus inteiros (0 = o integral puxa até o fim)
#   taxa_i      integral_rate, graus/s (quão rápido o integral cresce)
#   tol, tol_v  target_tolerances do rumo: graus (inteiro, >= 1) e graus/s
#   vel, acel   velocidade (graus/s) e aceleração (graus/s^2) do giro
CAMPOS_PERFIL = ("kp", "ki", "kd", "zona", "taxa_i", "tol", "tol_v", "vel", "acel")
PERFIL_PRECISO = (150, 30, 100, 0, 5, 1, 5, 200, 1000)
PERFIL_RELAMPAGO = (250, 60, 120, 0, 20, 1, 10, 300, 1500)
# Velocidade do giro com vel=LENTO (graus/s). NORMAL e RAPIDO usam a do perfil.
GIRO_LENTO = 60
# Giro em torno do CENTRO DO ROBÔ: virar_para(90, centro=True). O DriveBase
# gira no meio do EIXO DAS RODAS; com as rodas fora do meio do robô, a frente
# (ou a traseira) varre um arco grande e o robô termina deslocado. Com
# centro=True ele anda GIRO_CENTRO_CM até pôr o eixo onde estava o centro, gira
# no lugar e volta GIRO_CENTRO_CM no rumo novo: o centro termina onde estava.
#   GIRO_CENTRO_CM  cm do meio do eixo das rodas até o centro do robô, medido
#                   na régua ao longo do comprimento. + = centro À FRENTE do
#                   eixo (rodas atrás), - = atrás. 0 = ainda não medido
#                   (centro=True gira no eixo e avisa).
#   GIRO_CENTRO_VEL mm/s das duas retinhas.
#   GIRO_CENTRO_TOL cm: a ida que parar mais longe que isto do ponto encostou
#                   em algo, e o robô NÃO gira (devolve False).
GIRO_CENTRO_CM = 0.0
GIRO_CENTRO_VEL = 300
GIRO_CENTRO_TOL = 1.0
# Giro SEM RÉ: virar_para(-40, sem_re=True). No giro no lugar a roda de dentro
# anda para trás; aqui o robô faz um arco para a frente com raio de meia bitola
# + esta folga (mm), e a roda de dentro avança só a folga x radianos. Com
# folga 0 ela ficaria parada na conta, mas o controle a faria oscilar em torno
# de zero (e recuar um pouco).
GIRO_SEM_RE_FOLGA_MM = 5.0
# "Chegou" de um giro (o mesmo "assentar" que a rotina K mede): a até
# POUSO_TOL do alvo, girando a menos de POUSO_PARADO_VEL, por POUSO_PARADO_MS.
# Se parar a até POUSO_PERTO graus sem assentar, o comando segue depois de
# POUSO_MS parado (ou feito pelo firmware) e avisa o resíduo; o robô continua
# SEGURANDO o rumo. 1 grau nos dois perfis (decisão da equipe em 14/11: tempo
# vale mais que o último meio grau; a reta seguinte corrige o resto andando).
# Robô da Final, 7-8/12: parado, o HOLD não vence o atrito de 1,4 a 3,9 graus
# (o rumo nem se mexe). Por isso: até 4 graus parado é "perto" (era 2: entre 2
# e 4 dava "travado" e a reta seguinte NÃO andava) e 150 ms bastam (eram 250).
POUSO_TOL = 1.0             # graus
POUSO_PERTO = 4.0           # graus
POUSO_MS = 150
POUSO_PARADO_MS = 60
POUSO_PARADO_VEL = 3        # graus/s: abaixo disto o robô parou de girar
# Giro CURTO (até GIRO_SEM_ESPERA graus, ex.: o rumo que sobra no fim de uma
# curva, ou o robô já quase na reta certa): o firmware recebe o alvo e segura,
# e a linguagem espera só a trajetória dele chegar lá (~0,1 s, + a margem), sem
# esperar o robô assentar. O rumo segurado passa a ser o alvo, e a reta
# seguinte corrige andando. Antes, esperava 0,5 a 1,3 s com o robô parado.
# O giro que CRAVA o rumo no fim de uma emenda que passou por curva usa este
# mesmo caminho até 3 x POUSO_PERTO (12 graus): encostado numa missão o robô
# não gira, e esperar dava "travado" (M3 na M8, 09/12).
GIRO_SEM_ESPERA = 3.0       # graus
GIRO_CURTO_MARGEM_MS = 40
# Giro PRESO: além de POUSO_PERTO, se o rumo não andar POUSO_LONGE_MIN graus em
# POUSO_LONGE_MS, o robô está encostado em algo: o giro desiste ("travado"),
# solta as rodas e avisa, em vez de esperar o teto (3 s ou mais). Um giro que
# volta devagar, aos trancos, anda mais que isso e não dispara.
POUSO_LONGE_MS = 800
POUSO_LONGE_MIN = 0.2       # graus
# ...mas parado DEPOIS do alvo (passou) não é encosto: é o HOLD que não vence
# o atrito para voltar os últimos graus (M4, 14/11: passava 2-3 e ficava). Até
# POUSO_PASSOU_MAX graus além, o giro segue SEGURANDO o rumo, com um @W, e a
# reta seguinte corrige andando. Soltar as rodas aí fazia o andar seguinte
# regirar o resíduo parado, travar igual e NÃO andar.
POUSO_PASSOU_MAX = 6.0      # graus
# Os rumos são GRAUS INTEIROS: o firmware não aceita fração (89,7 viraria 89;
# a linguagem arredonda para 90 e avisa).

# --- Largada: o rumo da MESA ----------------------------------------------------
# A 1ª saída (ou a rotina Z, no gabarito) fixa a referência da mesa: a direção
# nominal da saída é o múltiplo de LARGADA_PASSO mais perto (0, 90, 180, -90)
# ou o 3º item da tupla em saidas.SAIDAS.
#
# LARGADA_COMPENSADA: em quem a largada confia para o rumo inicial.
#   False (padrão)  GABARITO. O robô foi posto no gabarito, que erra menos que
#                   a deriva do giroscópio entre saídas (~1 grau: diário de
#                   05/11, saída 6). O rumo inicial é 0 e a referência da mesa
#                   é renovada a cada largada. A mira só acusa erro grosso.
#   True            A OLHO. O giroscópio mede quanto o robô foi solto torto e o
#                   1º movimento corrige (até LARGADA_MAX_DESVIO). Vale a pena
#                   só no começo da partida: a deriva cresce com o tempo.
LARGADA_COMPENSADA = False
LARGADA_PASSO = 90
LARGADA_MAX_DESVIO = 8.0    # graus: mais torto que isto é saída diagonal (avisa)
LARGADA_REF_MAX_S = 600     # referência da mesa mais velha que isto não vale
# Largada CORRIGIDA (só no gabarito, e só nas saídas com o 4º item em
# saidas.SAIDAS, a leitura ESPERADA do giroscópio naquela largada): leitura a
# mais de LARGADA_CORRIGE graus do esperado é robô torto, e ele gira no lugar
# até o rumo de costume antes de sair (até LARGADA_MAX_DESVIO). Dentro da faixa
# a largada é a de sempre. 0 desliga em todas as saídas.
# 2,0: em 07 e 08/12 a M3 não completou nenhuma vez lendo 2,2 ou mais (0 de 7).
LARGADA_CORRIGE = 2.0
# Mira no menu: com uma saída selecionada, a luz mostra o desvio medido pelo
# giroscópio. Compensada: verde abaixo de LARGADA_MIRA_OK com o giroscópio
# parado, amarela abaixo de LARGADA_MIRA_PERTO, vermelha acima. No gabarito a
# deriva entra no desvio, então verde vai até LARGADA_MIRA_PERTO e amarela até
# LARGADA_MAX_DESVIO: vermelho = robô fora do gabarito. Numa saída com leitura
# esperada o desvio é contado a partir dela, e amarela = o robô vai corrigir.
LARGADA_MIRA = True
LARGADA_MIRA_OK = 0.5
LARGADA_MIRA_PERTO = 2.0

# --- Vigia de desvio de rota (tbr._desvio) ----------------------------------------
# Conferida no fim de cada movimento. Com DESVIO_VIGIA ela só CONTA e avisa
# (`@W,desvio ...` e desvios()): nenhum movimento muda. Parar no desvio é
# escolha da saída, com exigir_rota(). False: a vigia some.
# Limiares tirados dos logs de 07 e 08/12:
#   DESVIO_RUMO  reta com parar=False no mesmo rumo. Rodadas boas: até 7,2
#                graus (92 passos); batidas: 12,3 ou mais.
#   DESVIO_CM    reta com parar=True que para "ok" antes do fim. Normal: até
#                0,9 cm; batidas: 2,4 ou mais. Vale o maior entre DESVIO_CM e
#                DESVIO_PCT do pedido (uma reta boa de 82 cm ficou 2,7 curta).
DESVIO_VIGIA = True
DESVIO_RUMO = 10.0          # graus
DESVIO_CM = 1.5             # cm
DESVIO_PCT = 0.05           # fração da reta pedida

# --- Vigia de derrapagem (só giros parados) ---------------------------------------
# A cada janela a linguagem compara quanto as RODAS viraram o rumo (pelos
# encoders) com quanto o ROBÔ virou (giroscópio). Rodas virando e o robô bem
# menos é derrapagem: as rodas são soltas até pararem de patinar e o resto do
# giro é reemitido mais devagar e com os ganhos do PRECISO. No log:
# `@W,derrapou a <graus que faltam> do rumo: segue a <%>`.
# NÃO vale no `curva` (09/12 16h45 valia): soltar as rodas com o robô andando
# o faz seguir reto. Na Coleta 1 o arco de ré andou 24 cm em vez de 17 (3 de 3
# corridas) e na M5 a curva do gancho passou 4 cm e bateu na M7.
# Sem derrapagem nada muda. Não vê as duas rodas patinando IGUAL numa reta (o
# rumo não muda), nem o robô travado com as rodas paradas (isso continua
# "travado"/"encostou").
# Uma tupla só (cada nome custa bytes no hub). Ordem dos campos:
#   vezes    reduções por movimento; a tentativa depois da última vai até o
#            fim sem vigia. 0 DESLIGA a vigia inteira.
#   ms       tamanho da janela
#   minimo   graus de rumo que as rodas têm de virar na janela para ela valer
#            (8 em 150 ms = 53 graus/s; abaixo disso, arco aberto ou fim de
#            giro, a folga das engrenagens enganaria a conta)
#   fracao   derrapou = o robô virou menos que isto do que as rodas viraram.
#            Girando parado, sem carga, ele faz ~0,85 (rotina B, 14/11: bitola
#            efetiva 153,77 contra 130), e no gêmeo a pior janela de um giro
#            bom chega a 0,64 (arrancada). Nas derrapagens de 09/12 o robô
#            girava a ~45 graus/s com 215 a 300 pedidos (~0,2). Disparou num
#            giro bom -> menor; não pegou uma derrapagem -> maior.
#   fator    a cada redução, velocidades x fator e aceleração do giro x
#            fator ao quadrado (é a aceleração que arranca a roda do piso)
#   solta    ms, no máximo, com as rodas soltas esperando voltarem a agarrar
#   agarrou  ...ou até o giro das rodas ficar a estes graus/s do giroscópio
#   longe    a vigia só vale ANTES do alvo e a mais que estes graus dele:
#            perto, o robô passa do alvo e volta, e nessa inversão as rodas
#            andam sem o rumo mudar (não é derrapagem); além do alvo, as
#            rodas estão freando e não podem ser soltas
#          vezes  ms  minimo fracao fator solta agarrou longe
DERRAPA = (2,     150, 8.0,  0.4,   0.7,  250,  30,     15)

# --- andar_com_forca: a reta mais forte e mais rápida -----------------------------
VEL_FORCA = 450             # mm/s
ACEL_FORCA = 2000           # mm/s^2
FORCA_TRAVOU_MS = 1500      # sem progresso por isto, desiste

# --- sacudir ---------------------------------------------------------------------
SACUDIR_CM = 1.0
SACUDIR_GRAUS = 6.0
SACUDIR_ACEL_RETA = 1500
SACUDIR_ACEL_GIRO = 1500

# --- Segurança --------------------------------------------------------------------
PERIODO_MS = 10             # período dos laços em Python
BOTAO_REPIQUE_MS = 50       # esperar(): central solto por isto antes de seguir
STALL_ABORTA_MS = 700       # travado por mais que isto => aborta o movimento
PROGRESSO_MIN_MM = 10       # andou menos que isto em STALL_ABORTA_MS => aborta
TETO_MIN_MS = 2000          # nenhum movimento tem teto menor que isto
TETO_FATOR = 3              # teto = TETO_FATOR x tempo teórico + TETO_MIN_MS
GIRO_INVERTIDO = 30.0       # graus: erro crescendo além do inicial = rodas trocadas
BATERIA_AVISO_MV = 7600     # abaixo disto: aviso no boot e a cada saída
MEMORIA_AVISO = 20000       # bytes livres abaixo disto: aviso
PROGRAMA_MAX_BYTES = 52300  # limite do hub (26/11: recusou 52462 bytes); `tbr verificar` avisa acima disto

# --- Caixa-preta ------------------------------------------------------------------
# TELEMETRIA: linhas @G (giro), @R (reta), @A (anexo), @S (saída), @W (aviso),
# guardadas durante o comando e impressas no fim dele (imprimir no meio custa
# tempo). `tbr rodar` grava o console em logs/ e `tbr analisar` faz as tabelas.
TELEMETRIA = True
# CRONOMETRO: cada comando imprime "T <ms> ms comando(args)" e a pose.
CRONOMETRO = True

# Duração da partida (s). O cronômetro começa na 1ª saída e só zera com o item
# N do menu.
PARTIDA_S = 120
# Menu: N e as rotinas (letras) só rodam com o central segurado este tempo.
MENU_SEGURAR_MS = 1000

# --- Dispositivo Maker (M8): 2º hub, programa hub/maker.py ---------------------
# O robô avisa por Bluetooth (broadcast BLE, sem conexão) que entregou os
# trabalhadores: avisar_maker() no tbr.py. Com o aviso, o hub do Maker solta o
# Bloco. Canal e sinal são só nossos: outro time transmitindo no mesmo canal
# teria de mandar exatamente o mesmo texto para disparar a trava.
MAKER_CANAL = 47            # 0 a 255, igual nos dois hubs
MAKER_SINAL = "CB-M8"       # texto enviado pelo robô
# Porta do 2º hub (não confundir com as do robô).
MAKER_PORTA_TRAVA = Port.B      # motor da trava
# Espera depois do aviso antes de soltar, para o robô sair da frente da rampa.
MAKER_ATRASO_MS = 0
# Giro da trava: positivo = horário (direita, olhando para o disco do motor).
# Invertido para -90 (anti-horário) a pedido da equipe em 04/11. Se a viga
# bater na rampa em vez de subir, volte para 90.
MAKER_TRAVA_GRAUS = -90
MAKER_TRAVA_VEL = 300       # graus/s
