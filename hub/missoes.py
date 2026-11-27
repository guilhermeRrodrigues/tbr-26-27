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


def coleta1():
    andar(56, RAPIDO)
    virar_para(90)
    andar(24)
    anexo_ate_travar("anexo2", ANTI_HORARIO, forca=67, teto_ms=1500)
    andar(-25, RAPIDO)
    # A volta, com a missão feita: giros RELAMPAGO (o menu volta ao PRECISO no
    # fim da saída). Algum @G da volta passou de 6 graus ou deu "travado"?
    # Apague esta linha.
    modo_giro(RELAMPAGO)
    virar_para(0)
    andar(-15)
    virar_para(-90)
    voltar_base()
    parar_tudo()
    esperar(2500)
    




def coleta2():
    andar(20)
    anexo_ate_travar("anexo2", ANTI_HORARIO, forca=42, teto_ms=1500)
    andar(-40, RAPIDO)
    parar_tudo()
    esperar(2500)
    




# O mesmo alvo da saída 1, (56, -24) com rumo 90, sem parar para girar:
# reta pela linha da saída 1 (longe da caixa da M5) emendada numa curva para o sul.
CURVA_RAIO = 12      # cm; a reta é 56 - R e a descida depois da curva é 24 - R


# A m4_e_m8 passa por baixo do arco na diagonal (rumo -40): os ganchos tiram as
# 3 caixas do rack. Depois vira para o rumo 0 e entrega os funcionários na M8.
# O que manda aqui é passar no arco sempre na mesma linha, não o tempo.
# Mesa, 26/11 (~20 corridas da versão em passos): a 400 mm/s a reta 1 acabava
# com 1 a 3 graus de erro e até 4 cm de lado, o giro sem ré em NORMAL acabava
# com até 3 graus, e o robô chegava no arco ainda corrigindo o rumo: bateu no
# pé do arco em 13 corridas, ora de um lado, ora do outro. Por isso tudo até o
# arco vai em NORMAL, os giros em LENTO e a passagem pelo arco em LENTO.
# Ajuste na mesa (uma coisa por corrida):
#   bateu no pé do arco / caixas fora do gancho, de um lado -> mexa SÓ no
#   M4_RETA1: cada 1 cm desloca a linha da diagonal 0,64 cm de lado no arco
#   (mais reta = a diagonal passa mais a leste/sul).
#   Antes de mexer, confira no log: erro da reta 1 e do giro abaixo de 1 grau.
#   Passou disso, o problema é a largada (gabarito) ou a bateria, não o cm.
M4_RETA1 = 37.7      # cm em NORMAL, do ponto de partida até o primeiro giro
M4_DIAG = 29         # cm em NORMAL, na diagonal antes do arco
M4_ARCO = 28         # cm em LENTO, passando por baixo do arco
M4_M8 = 25.5         # cm em NORMAL até perto da M8 (mais 10 no rumo 3)
M4_SOLTA = 10        # cm de ré reto na M8, antes de girar para voltar
M4_B_ALEM = 0        # cm além do ponto B onde o robô gira para voltar pelo arco


def m4_e_m8_precisa():
    # A versão que para em cada giro (19,2 s na mesa em 26/11, passou no arco
    # e voltou à base). Fica de reserva para a versão contínua, abaixo.
    andar_no_rumo(M4_RETA1, 0)
    virar_para(-40, LENTO, sem_re=True)
    # Os pontos A, C e B da diagonal ficam guardados (pela odometria) para a
    # volta refazer de ré a mesma linha por baixo do arco.
    xa, ya, _ = posicao()        # A: começo da diagonal
    # A freada emendada de 300 para 150 mm/s gasta ~4 cm: o robô já está em
    # LENTO quando chega nos pés do arco.
    andar_no_rumo(M4_DIAG, -40, parar=False)
    xc, yc, _ = posicao()        # C: antes do arco, onde começa o LENTO
    andar_no_rumo(M4_ARCO, -40, LENTO)
    xb, yb, _ = posicao()        # B: depois do arco
    virar_para(0, LENTO, sem_re=True)
    andar(M4_M8, parar=False)
    andar_no_rumo(10, 3)
    # A volta. Primeiro reto de ré, para soltar os funcionários sem girar
    # encostado neles; depois de ré até B, e de B a C pela linha da ida, em
    # LENTO, por baixo do arco. Ir direto para a base (como era) passava uns
    # 6 cm ao lado dessa linha e pegava no pé do arco.
    # O giro parado em B raspou no arco? Aumente o M4_B_ALEM: o robô gira esse
    # tanto mais longe do arco, na mesma linha (0,766 e 0,643 = cos e sen de 40).
    andar(-M4_SOLTA)
    ir_para(xb + 0.766 * M4_B_ALEM, yb + 0.643 * M4_B_ALEM, de_re=True)
    ir_para(xc, yc, LENTO, de_re=True)
    ir_para(xa, ya, de_re=True)
    # Só depois do arco os giros passam a RELAMPAGO (o menu volta ao PRECISO).
    modo_giro(RELAMPAGO)
    voltar_base(de_re=True)


# A m4_e_m8 CONTÍNUA: o mesmo caminho da versão precisa, sem parar nos giros.
# Na ida nenhuma roda anda para trás (o anexo solta) e as curvas são abertas
# (as caixas caem com giro brusco). A reta por baixo do arco continua em LENTO.
# A volta é o mesmo caminho de ré, também sem parar, e depois do arco um arco
# só até a base.
#
# Mesa, 26/11, primeira corrida (curva de raio 25 em duas partes, 35 + 5
# graus): a curva aberta NÃO atrasa o rumo no robô de verdade (acabou os 35
# graus em -35,3), ao contrário do gêmeo. A segunda parte foi cortada no meio
# e a reta seguinte saiu 1,3 grau torta; o robô passou 2,6 cm à esquerda e
# bateu no pé do arco. Por isso cada giro agora é UMA curva só, e as retas
# saem da conta geométrica (sem o atraso do gêmeo).
#
# O log imprime "m4 lado" três vezes: quantos cm o robô está à DIREITA (+) ou
# à ESQUERDA (-) da linha da versão precisa, que é a que passa certo no arco.
#   "m4 lado ida" fora de +-0,5 -> M4C_RETA1: some (lado / 0,64) com o sinal
#       trocado. Ex.: lado -1,3 -> aumente 2 cm.
#   "m4 lado volta" fora de +-1 -> M4C_RE: some (lado / 0,64).
#       Ex.: lado +1,3 -> aumente 2 cm.
#   Caixa caiu na primeira curva -> aumente M4C_R1 (e acerte o M4C_RETA1 pelo
#       "m4 lado ida" da corrida seguinte).
# Mesa, 26/11, corridas 2 a 4. A 2 (RETA1 30,6) passou no arco com lado -0,3
# e rumo -40,0 e voltou à base em 11,8 s; só a caixa azul caiu. Nas 3 e 4
# (RETA1 29,7, um teste de 0,6 cm à esquerda) o robô travou no arco: a reta
# emendada depois da curva chegou no arco com o rumo em -43 (3 graus torto) e
# 1 a 1,4 cm à esquerda. O rumo balança nessa reta quando ela é emendada na
# curva (na corrida 2 calhou de estar em -40,0 no fim). Por isso a curva para
# a diagonal agora PARA no fim (o firmware segura o rumo -40) e a diagonal
# parte de um rumo firme; custa ~0,5 s. O resto continua sem parar.
# Corridas 5 a 7 (curva parando; RETA1 30,6 e 29,9): lado entre -0,1 e +0,4,
# rumo -41, e as caixas bateram nos ganchos sem enfiar (o robô travou no
# arco). O "m4 lado" não separa a corrida que passou (-0,3) das que travaram:
# o erro que decide não aparece na odometria. Suspeita: a posição de largada
# (o log mostra o robô recolocado com +0,7, +2,3 e -4,6 graus de diferença, e
# 1 grau na largada vale 1,2 cm no arco). Antes de mexer em centímetro, MEDIR:
# com M4C_MEDE maior que zero o robô para esse tanto de cm depois de entrar no
# trecho LENTO, antes dos ganchos, e espera um toque no botão central para
# continuar. Meça com a régua quanto cada gancho está fora do centro da alça.
M4C_MEDE = 0         # cm; 0 = não para (corrida normal). Era 8: a parada dava salto de rumo de ~6 graus na reta seguinte
M4C_RETA1 = 30.6     # cm em NORMAL até o começo da primeira curva
M4C_R1 = 25          # cm de raio da curva de 40 graus para a diagonal
M4C_DIAG = 23        # cm em NORMAL na diagonal, antes do arco
M4C_ARCO = 27        # cm em LENTO, passando por baixo do arco
M4C_R2 = 12          # cm de raio da curva de 40 graus para a M8
M4C_M8 = 22.9        # cm em NORMAL até perto da M8 (mais 10 no rumo 3)
M4C_RE = 29.5        # cm de ré reto na M8, até o começo da curva de volta
M4C_R3 = 15          # cm de raio da curva de ré de 43 graus para a diagonal
M4C_VOLTA = 30       # cm de ré em NORMAL na diagonal, por baixo do arco


def _m4_lado(onde):
    # Distância (cm) do robô à linha da diagonal da versão precisa: a de rumo
    # -40 que passa em x=42,1 y=1,7 (log de 26/11). + = à direita de quem vai.
    # No log: "m4 lado ida" e "ida2" (antes e depois do arco) e "volta".
    x, y, r = posicao()
    print("m4 lado", onde, (x - 42.1) * 0.643 - (y - 1.7) * 0.766, r)


def m4_e_m8():
    andar_no_rumo(M4C_RETA1, 0, parar=False)
    curva(M4C_R1, -40)
    andar_no_rumo(M4C_DIAG, -40, parar=False)
    _m4_lado("ida")
    if M4C_MEDE:
        andar_no_rumo(M4C_MEDE, -40, LENTO)
        esperar()
    andar_no_rumo(M4C_ARCO - M4C_MEDE, -40, LENTO, parar=False)
    _m4_lado("ida2")
    curva(M4C_R2, 40, parar=False)
    andar(M4C_M8, parar=False)
    andar_no_rumo(10, 3)
    # A volta: ré reto (solta os funcionários sem girar encostado neles), a
    # curva de ré para a diagonal e a diagonal por baixo do arco, sem parar.
    andar(-M4C_RE, parar=False)
    curva(-M4C_R3, -43, parar=False)
    _m4_lado("volta")
    andar_no_rumo(-M4C_VOLTA, -40, parar=False)
    # Depois do arco, um arco só de ré até a base, com o giro em RELAMPAGO.
    modo_giro(RELAMPAGO)
    voltar_base(de_re=True, arco=True)


def m5():
    andar(5)
    andar(-5)
    andar_no_rumo(102, 0)
    virar_ate_travar(-50, ms=300, centro=True)
    #andar(-7, vel=MAXIMO)
    #andar(7, vel=MAXIMO)
    andar(-10, vel=MAXIMO)
    virar_para(0)
    andar_no_rumo(35, 6)
    virar_para(70)
    andar(5)
    anexo("anexo2", vel=RAPIDO, segundos=1)
    voltar_base()

    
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
