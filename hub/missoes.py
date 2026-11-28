# Robô TBR 2026 — as 9 missões da mesa (Middle 2), Final Nacional
# ===============================================================
# Uma função por missão, VAZIA: a resolução é escrita pela equipe com os
# comandos do tbr.py (referência em docs/linguagem.md). A docstring resume a
# regra e a pontuação do manual (DP-Middle v4 + Atualizações Oficiais v5).
# As resoluções do CoopBot estão na branch `coopbot`.
#
# Sistema de coordenadas (o mesmo do tbr.py):
#   origem = centro do eixo das rodas na posição de partida, dentro da base
#   x = para LESTE (para onde o robô aponta ao sair), y = para NORTE
#   rumo 0 = leste, 90 = sul, -90 = norte, 180 = oeste (positivo = horário)
#
# Os anexos são chamados pelo nome declarado em config.ANEXOS:
#   anexo("anexo1", 90), anexo_ate_travar("anexo2"), anexo_cm("elevador", 12)

from tbr import *


# Coleta 1 sem giros parados: reta, curva de 90 para o sul e descida até a
# carga (o alvo das corridas boas da versão andar/virar/andar: x=57 y=-23,4
# rumo 90 no log). A volta é um arco só de ré até a base (sobe ~10 cm ao norte
# da linha). A versão antiga (~15,5 s) está no git, antes do commit desta.
# Na mesa a curva sai quase no desenho (x ~ reta + raio); o gêmeo errava ~3 cm.
# Mesa, 27/11: com reta 41,2 chegou em x=54 y=-27,2 e faltou pouco para as 3
# caixas (pedido: mais para leste). Reta 44,2 chegou em x=57 (ainda curto);
# 45,7 em x=59,1 (passou). Daí 45,0.
# Ajuste (pela linha T da chegada, "andar(4)"):
#   x fora (leste/oeste) -> C1_RETA;  y fora (norte/sul) -> C1_DESCE.
C1_RETA = 45.0       # cm em RAPIDO até a curva
C1_RAIO = 12         # cm, curva de 90 que para no fim (rumo firme na descida)
C1_DESCE = 14.3      # cm da curva até a carga (os últimos C1_FECHA já fechando)
C1_FECHA = 4         # cm finais com o anexo2 já fechando
C1_SOBE = 27         # cm de ré reta (para o norte) logo depois de pegar as caixas
C1_RE = 25           # cm de ré no rumo 0 (para oeste), depois de virar para 0
C1_R_M5 = 8          # cm de raio do arco de ré que pega o bloco da M5
#   Volta: ré C1_SOBE, vira para 0, ré C1_RE emendada num arco de ré de 180
#   pelo norte (a frente, com o anexo2 abaixado, varre o bloco da M5): 120
#   graus na velocidade normal e os 60 finais em LENTO, para não jogar o bloco.
#   O arco termina ~2R ao sul, de frente para a base, e a reta fecha na base.
#   No gêmeo, a ré embalada leva o robô ~13 cm mais a oeste antes de girar.
#   O arco de ré direto até a base não tinha espaço para o bloco (27/11).


def coleta1():
    andar(C1_RETA, RAPIDO, parar=False)
    curva(C1_RAIO, 90)
    andar(C1_DESCE - C1_FECHA, parar=False)
    # O anexo2 começa a fechar nos últimos cm; o robô só sai depois de fechado.
    anexo_ate_travar("anexo2", ANTI_HORARIO, forca=67, teto_ms=1500, esperar=False)
    andar(C1_FECHA)
    esperar_anexos()
    modo_giro(RELAMPAGO)
    # Sai das caixas de ré antes de girar (girar encostado nelas as arrastava).
    andar(-C1_SOBE, RAPIDO)
    virar_para(0)
    andar(-C1_RE, RAPIDO, parar=False)
    # De 0 para 180 anti-horário (a frente passa pelo norte), sem parar,
    # desacelerando: o fim do giro em LENTO.
    curva(-C1_R_M5, -120, parar=False)
    curva(-C1_R_M5, -60, LENTO)
    # De frente para a base: volta reta e rápida (corrige o ponto).
    voltar_base()
    # Na base: termina no rumo -90.
    virar_para(-90)
    # Solto para a equipe ajeitar à mão; a próxima saída o segura (era o
    # parar_tudo + esperar(2500)).
    soltar_anexo("anexo2")


# Coleta 2: o anexo2 com força 42 nunca travava e gastava o teto inteiro de
# 1,5 s (girava de 475 a 560 graus). Agora gira um ângulo fixo.
# Ajuste: a carga não ficou presa no vídeo -> C2_GIRO maior (o @A do log diz se
# chegou; "travado" = bateu antes). Ré de 40 ia 20 cm além da largada.
C2_FECHA = 4         # cm finais da chegada com o anexo2 já fechando
C2_GIRO = 480        # graus de motor do anexo2 (sentido anti-horário)
C2_RE = 22           # cm de ré: a largada + 2 de folga


def coleta2():
    andar(20 - C2_FECHA, RAPIDO, parar=False)
    anexo("anexo2", -C2_GIRO, forca=42, esperar=False)
    andar(C2_FECHA)
    esperar_anexos()
    andar(-C2_RE, RAPIDO)
    soltar_anexo("anexo2")


# M3 (m4_e_m8), versão definitiva. Passa por baixo do arco na diagonal (rumo
# -40) e os ganchos tiram as 3 caixas; depois vira para o rumo 0, entrega os
# funcionários na M8 e volta de ré à base, passando de novo por baixo do arco.
# Sem parar nos giros: cada giro é uma curva só, a reta de baixo do arco vai em
# LENTO e a volta refaz de ré a mesma linha da ida (pontos A, C e B da odometria).
#
# Ajuste (uma coisa por corrida, pelo log):
#   "m4 lado ida" fora de +-0,5 cm  -> M4C_RETA1. Cada 1 cm na reta muda o
#       lado no arco em ~0,64 cm (mais reta = a diagonal passa mais a leste).
#   "m4 lado volta" fora de +-1 cm  -> M4C_RE, mesma conta.
#   Caixa caindo na primeira curva  -> M4C_R1 maior.
# O log imprime "m4 lado" (cm à direita (+) ou à esquerda (-) da linha que
# passa certo no arco, e o rumo) em ida, ida2 e volta.
#
# Histórico (git): a versão com paradas nos giros e a versão em passos de
# reserva foram tiradas do arquivo; estão nos commits 626a5dc e 14ce93a.
# A parada de medição (M4C_MEDE, antes dos ganchos) dava salto de rumo de ~6
# graus na reta seguinte, e por isso foi removida.
M4C_RETA1 = 30.6     # cm em NORMAL, da largada até o começo da primeira curva
M4C_R1 = 25          # cm de raio da curva de 40 graus para a diagonal
M4C_DIAG = 23        # cm em NORMAL na diagonal, antes do arco
M4C_ARCO = 27        # cm em LENTO, por baixo do arco
M4C_R2 = 12          # cm de raio da curva de 40 graus para a M8
M4C_M8 = 22.9        # cm em NORMAL até perto da M8 (mais 10 no rumo 3)
M4C_RE = 29.5        # cm de ré reto na M8, até o começo da curva de volta
M4C_R3 = 15          # cm de raio da curva de ré de 43 graus para a diagonal
M4C_VOLTA = 30       # cm de ré em NORMAL na diagonal, por baixo do arco


def _m4_lado(onde):
    # Distância (cm) à linha da diagonal que passa certo no arco: rumo -40 por
    # x=42,1 y=1,7 (log de 26/11). + = à direita de quem vai.
    x, y, r = posicao()
    print("m4 lado", onde, (x - 42.1) * 0.643 - (y - 1.7) * 0.766, r)


def m4_e_m8():
    andar_no_rumo(M4C_RETA1, 0, parar=False)
    curva(M4C_R1, -40)
    andar_no_rumo(M4C_DIAG, -40, parar=False)
    _m4_lado("ida")
    andar_no_rumo(M4C_ARCO, -40, LENTO, parar=False)
    _m4_lado("ida2")
    curva(M4C_R2, 40, parar=False)
    andar(M4C_M8, parar=False)
    andar_no_rumo(10, 3)
    # Volta: ré reto (solta os funcionários sem girar encostado neles), curva
    # de ré para a diagonal e a diagonal por baixo do arco, sem parar.
    andar(-M4C_RE, parar=False)
    curva(-M4C_R3, -43, parar=False)
    _m4_lado("volta")
    andar_no_rumo(-M4C_VOLTA, -40, parar=False)
    # Depois do arco, um arco só de ré até a base, com o giro em RELAMPAGO.
    modo_giro(RELAMPAGO)
    voltar_base(de_re=True, arco=True)


# Saída 4: M5 (reta de 102 e giro até travar) e M2 (anexo2 no rumo 70).
# Log 26/11 (versão anterior, no git): 21,3 s. Tirado o virar_para(0) (o
# andar_no_rumo(35, 6) já gira de -50 direto para 6), a reta de 102 em RAPIDO
# e a volta de ré (de frente o giro era de ~119 graus; de ré, ~63), com o
# anexo2 girando parado antes dela. O arco de ré até a base subiria ~R=75 cm
# ao norte: não.
# Mesa, 28/11: 102 -> 99,5 (pedido), depois +1,5 -> 101.
# Alvos (linhas T): batente x~100,8 y~0,4; depois do andar(5), x~131,7
# y~-16,6. Ajuste: x do batente fora -> M5_RETA.
M5_RETA = 101        # cm em RAPIDO até a M5
M5_GIRO = -55        # rumo do giro até travar com o bloco da M5 (era -50)
M5_ANEXO = 2.0       # s de teto do anexo2 girando até travar na M2


def m5():
    andar(5)
    andar(-5)
    andar_no_rumo(M5_RETA, 0, RAPIDO)
    virar_ate_travar(M5_GIRO, ms=300, centro=True)
    andar(-10, vel=MAXIMO)
    andar_no_rumo(35, 6)
    virar_para(70)
    andar(5)
    # O anexo2 gira ali, parado, antes do giro de volta (não pode girar
    # enquanto o robô vira; girar só na ré era tarde demais na mesa, 28/11).
    # Mesa, 28/11: por tempo não bastava (1 s; 1,6 s girou só 41 graus,
    # -1 -> 40, freado pela carga). Agora gira até travar, com força total; o
    # teto é M5_ANEXO. Sentido anti-horário (o horário era o errado, 28/11).
    a0 = angulo_anexo("anexo2")
    anexo_ate_travar("anexo2", ANTI_HORARIO, forca=100, teto_ms=int(M5_ANEXO * 1000))
    print("m5 anexo2: %d -> %d" % (a0, angulo_anexo("anexo2")))
    modo_giro(RELAMPAGO)
    voltar_base(de_re=True)

    
def m9():
    andar(segundos=5  , vel=MAXIMO)
    esperar(1000)
    andar(segundos=-0.9, vel=MAXIMO)

# A ida da m213 num movimento só: arco de 90 para o sul, uma reta curta e arco
# de 90 de volta ao rumo 0, emendados sem parar (~1,8 s no gêmeo, contra 4,5 a
# 6,5 s de andar/girar/andar/girar/andar). O alvo é o mesmo ponto da versão em
# passos (x=9,3 y=-21 no log), já no rumo 0. Ajuste na mesa:
#   parou curto/passado para o SUL  (y) -> mexa só no M213_RETA;
#   parou curto/passado para o LESTE (x) -> mexa no M213_RAIO (cada 1 cm de
#   raio dá ~2 cm em x E em y: compense o y tirando 2 cm da reta).
# Os dois arcos não podem ser colados (reta 0): o robô não inverte o giro na
# hora, e é na reta que ele faz isso. A reta vai na velocidade do arco
# (M213_VEL) para entrar no segundo arco sem frear.
# Mesa, 26/11 (duas corridas iguais): com a reta de 5,5 parou em x=9,4
# y=-18,5, no rumo certo e 2,4 cm curto para o sul. Daí a reta de 7,9.
M213_RAIO = 6.4      # cm
M213_RETA = 7.9      # cm
M213_VEL = 220       # mm/s da reta entre os arcos
# Quanto o braço DESCE para bater na gangorra, em graus de motor a partir de
# onde ele está em cima (encostado no batente pelo giro LENTO da ida).
# Mesa, 26/11: ele trava entre 193 e 208 graus abaixo disso (chão/gangorra no
# fim do curso), e pedir mais que isso custava de 1,8 a 3,5 s parado forçando.
# Não bateu na gangorra? Aumente (até uns 185). Ainda força embaixo? Diminua.
M213_DESCE = 165
# A subida, ainda parado, para a esta folga do batente de cima (não força nele).
M213_FOLGA = 15
# Subir o braço no lugar enganchava na ponta da gangorra e virava ela de volta
# (já era assim na versão original). Com o braço ainda abaixado, o robô anda
# isto para a FRENTE: o braço sai pela ponta (a do boneco) e só então sobe.
# De ré não serve: o braço correria por cima da gangorra até a outra ponta.
# Ainda enganchou? Aumente. Arrastou a gangorra junto? Diminua o M213_DESCE.
M213_SAI = 4         # cm


def m213():
    # Ao iniciar, o braço sobe inteiro (1 s RAPIDO + 2 s LENTO) com o robô
    # parado, e o robô fica esperando: só anda com um toque no botão central.
    anexo("anexo1", vel=RAPIDO, segundos=1)
    anexo("anexo1", vel=LENTO, segundos=2)
    esperar()
    curva(M213_RAIO, 90, parar=False)
    andar(M213_RETA, M213_VEL, parar=False)
    curva(M213_RAIO, -90)
    # Desce para bater na gangorra, sai de cima dela andando para a frente com
    # o braço abaixado e só então sobe (parado, até perto do batente de cima).
    # Os ângulos são medidos a partir de onde o braço está agora (em cima).
    cima = angulo_anexo("anexo1")
    anexo_ir_para("anexo1", cima - M213_DESCE, RAPIDO)
    print("m213 braco: em cima %d, embaixo %d" % (cima, angulo_anexo("anexo1")))
    andar(M213_SAI)
    anexo_ir_para("anexo1", cima - M213_FOLGA, RAPIDO)
    # O resto do recolher (até o batente de cima) vai durante a volta.
    anexo("anexo1", vel=RAPIDO, segundos=1, esperar=False)
    # A volta num movimento só: um arco de ré que sai do rumo em que o robô
    # está e passa pela origem, sem girar parado antes. O RELAMPAGO solta o
    # limite de giro do arco (o menu volta ao PRECISO no fim da saída).
    modo_giro(RELAMPAGO)
    voltar_base(de_re=True, arco=True)


def m213_passos():
    # A versão anterior (anda, gira, anda, gira, anda), guardada de reserva.
    # O anexo já sobe (1 s) enquanto o robô anda e gira; o esperar_anexos()
    # garante o 1 s inteiro antes de lançar o trecho LENTO.
    anexo("anexo1", vel=RAPIDO, segundos=1, esperar=False)
    andar(5.5)
    virar_para(90)
    esperar_anexos()
    anexo("anexo1", vel=LENTO, segundos=2, esperar=False)
    andar(21)
    virar_para(0)
    andar(2.5)
    # Garante que o giro LENTO de 2 s (lançado lá em cima) acabou: um anexo()
    # novo corta o que estiver em curso. Hoje sobra tempo; isto só protege se
    # o trecho andar/virar/andar ficar mais rápido.
    esperar_anexos()
    # Os 2 s viram teto: acaba quando o braço bate no fim de curso (o @A do
    # log mostra quanto levou). Cortou cedo demais? Tire o ate_travar.
    anexo("anexo1", vel=RAPIDO, segundos=-2, ate_travar=True)
    # Recolhe durante a volta.
    anexo("anexo1", vel=RAPIDO, segundos=1, esperar=False)
    # A volta, com a missão feita: giro RELAMPAGO (o menu volta ao PRECISO no
    # fim da saída).
    modo_giro(RELAMPAGO)
    voltar_base(de_re=True)

    


   


def rascunho():
    andar(90)
    virar_para(90)
    andar(15)
    virar_para(0)
    andar(52)
    virar_para(-20)
    esperar(1000)
    virar_para(0)
    andar(20)
    virar_para(-40)
    andar(35)
    esperar(1000)
    virar_para(90)


def m8_maker():
    """M8 Missão Maker — até 68 pts (DP-Middle p.17-19).

    7 pts por trabalhador TOCANDO a Área Industrial. O Dispositivo Maker
    detecta o trabalhador e libera o Bloco; depois de TOCAR o tapete, o robô
    pode levá-lo: Área Industrial 20 ou Área Escolar 40.
    """
    pass
    avisar_maker()


def m9_patio():
    """M9 Entrada Inclusiva — 52 pts (DP-Middle p.20-21).

    Robô termina SOBRE o pátio elevado (100% do peso no pátio).
    """
    pass
