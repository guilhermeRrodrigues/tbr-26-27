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
# 03/12: a largada mudou do meio da base para 6,5 cm mais ao sul (lado da M1,
# M3 e M2), então a descida encurta igual: C1_DESCE 14,3 -> 7,8. O resto fica:
# a ré C1_SOBE parte das caixas (mesmo lugar na mesa) e o voltar_base fecha na
# largada nova.
C1_RETA = 47      # cm em RAPIDO até a curva
C1_RAIO = 12         # cm, curva de 90 que para no fim (rumo firme na descida)
C1_DESCE = 7.8      # cm da curva até a carga (os últimos C1_FECHA já fechando)
C1_FECHA = 4         # cm finais com o anexo2 já fechando
# 10/12 (decisão da equipe, sem robô; conferir na mesa): a ré sai com o anexo2
# ainda terminando de fechar. Antes o robô esperava ele travar (esperar_anexos,
# ~0,45 s parado: o anexo trava 660 a 970 ms depois de começar, nos logs).
# Caixa ficou para trás -> C1_ESPERA maior (450 = como era) ou esperar_anexos().
C1_ESPERA = 200      # ms parado na carga antes da ré
# Volta (09/12 noite, sem robô; conferir na mesa). O caminho é o das corridas
# boas de 08/12, pedido de um jeito que o robô consegue fazer:
#   1. ré reta C1_SOBE para o norte (a equipe pediu ~20 cm antes de virar:
#      girar encostado nas caixas as arrastava) emendada num arco de ré de 90
#      que PARA no rumo 0. Acaba onde acabava a ré de 27 + giro parado
#      (x~52 y~7,6 rumo 0). Esse giro parado em RELAMPAGO levava 1,0 a 3,5 s e
#      em 09/12 derrapou em 9 de 9 corridas.
#   2. ré para oeste: C1_RE em NORMAL e C1_RE_U em LENTO, para entrar devagar
#      no U.
#   3. o U de ré pelo norte (a frente, com o anexo2 abaixado, varre o bloco da
#      M5): 120 graus de raio C1_R_M5 e 60 de raio C1_R_FIM em LENTO. Antes eram
#      dois arcos de raio 8 a 300 mm/s, que pedem ~590 mm/s da roda de fora (o
#      motor dá ~520): o rumo fechava e a distância ficava para trás. Em 08/12
#      isso dava, na prática, um arco de ~3,5 cm (11 a 13 cm andados em vez de
#      16,8) e um de ~9,5; com o piso liso de 09/12, nem isso. Agora os raios
#      pedidos são os que o robô fazia, com a roda de fora abaixo de 400 mm/s.
#   4. voltar_base de frente.
# Alvos na linha T (médias de 08/12):
#   curva(-7, -90, 180)      x~52   y~7,6  rumo 0
#   curva(-3.5, -120, 120)   x~27   y~1    rumo -120
#   curva(-9.5, -60, 150)    x~35,5 y~-2,3 rumo -178
# Ajuste:
#   arrasta as caixas ao sair -> C1_SOBE maior e C1_R_SAI menor, na mesma soma
#     (os dois juntos dão os 27 cm para o norte);
#   U muito a leste/oeste para o bloco da M5 -> C1_RE (menor = U mais a leste);
#   U fecha muito ao norte/sul -> C1_R_FIM (maior = acaba mais ao sul);
#   joga o bloco -> C1_V_M5 menor;
#   algum arco não fecha o rumo (erro > 5 na linha T) -> a vel dele menor.
# O arco de ré direto até a base não tinha espaço para o bloco (27/11).
C1_SOBE = 20         # cm de ré reta (para o norte) logo depois de pegar as caixas
C1_R_SAI = 7         # cm de raio do arco de ré que sai para o rumo 0
C1_V_SAI = 180       # mm/s nele (roda de fora ~380)
C1_RE = 12           # cm de ré no rumo 0 (para oeste) em NORMAL
C1_RE_U = 10.4       # cm seguintes em LENTO, até o começo do U (x~29,6)
C1_R_M5 = 3.5        # cm de raio dos primeiros 120 graus do U
C1_V_M5 = 120        # mm/s neles (roda de fora ~385)
C1_R_FIM = 9.5       # cm de raio dos 60 graus finais do U, em LENTO


def coleta1():
    andar(C1_RETA, RAPIDO, parar=False)
    curva(C1_RAIO, 90)
    andar(C1_DESCE - C1_FECHA, parar=False)
    # O anexo2 começa a fechar nos últimos cm e acaba de fechar já na ré.
    anexo_ate_travar("anexo2", ANTI_HORARIO, forca=67, teto_ms=1500, esperar=False)
    andar(C1_FECHA)
    esperar(C1_ESPERA)
    # Sai das caixas de ré antes de virar, e vira andando (ver a Volta acima).
    andar(-C1_SOBE, parar=False)
    curva(-C1_R_SAI, -90, C1_V_SAI)
    andar(-C1_RE, parar=False)
    andar(-C1_RE_U, LENTO, parar=False)
    # De 0 para 180 anti-horário (a frente passa pelo norte), sem parar.
    curva(-C1_R_M5, -120, C1_V_M5, parar=False)
    sem_cravar()                    # o voltar_base já gira para a base
    curva(-C1_R_FIM, -60, LENTO)
    # De frente para a base: volta reta e rápida (corrige o ponto).
    voltar_base()
    # Na base: termina no rumo -90.
    soltar_anexo("anexo2")


# Coleta 2: o anexo2 com força 42 nunca travava e gastava o teto inteiro de
# 1,5 s (girava de 475 a 560 graus). Agora gira um ângulo fixo.
# Ajuste: a carga não ficou presa no vídeo -> C2_GIRO maior (o @A do log diz se
# chegou; "travado" = bateu antes). Ré de 40 ia 20 cm além da largada.
C2_FECHA = 4         # cm finais da chegada com o anexo2 já fechando
C2_GIRO = 480        # graus de motor do anexo2 (sentido anti-horário)
C2_RE = 40           # cm de ré: a largada + 2 de folga
# 10/12 (decisão da equipe, sem robô; conferir na mesa): a ré sai com o anexo2
# ainda apertando a carga. Antes esperava o anexo acabar (esperar_anexos, ~0,75
# s parado, dos quais 250 ms só confirmavam que ele travou).
# Carga ficou para trás -> C2_ESPERA maior (750 = como era) ou esperar_anexos().
C2_ESPERA = 350      # ms parado na carga antes da ré


def coleta2():
    andar(20 - C2_FECHA, RAPIDO, parar=False)
    anexo("anexo2", -C2_GIRO, forca=42, esperar=False)
    andar(C2_FECHA)
    esperar(C2_ESPERA)
    andar(-C2_RE, RAPIDO)
    soltar_anexo("anexo2")
    


# M3, a ida até a M8 (_m4_ate_m8), usada pela m4_m1_m3. Passa por baixo do arco
# na diagonal (rumo -40) e os ganchos tiram as 3 caixas; depois vira para o rumo
# 0 e entrega os funcionários na M8. Sem parar nos giros: cada giro é uma curva
# só (a reta de baixo do arco ia em LENTO até 09/12; ver M4C_V_ARCO).
# (A m4_e_m8, que voltava de ré à base, saiu do menu em 04/12 e do arquivo em
# 09/12, com M4C_RE, M4C_R3 e M4C_VOLTA: está no git, até o commit 696f356. Os
# comentários abaixo que citam a volta dela e o M4C_RE ficam como histórico.)
#
# Ajuste (uma coisa por corrida, pelo log):
#   "m4 lado ida" fora de +-0,5 cm  -> M4C_RETA1. Cada 1 cm na reta muda o
#       lado no arco em ~0,64 cm (mais reta = a diagonal passa mais a leste).
#   "m4 lado volta" fora de +-1 cm  -> M4C_RE, mesma conta.
#   Caixa caindo na primeira curva  -> M4C_R1 maior.
# O log imprime "m4 lado" (cm à direita (+) ou à esquerda (-) da linha que
# passa certo no arco, e o rumo) em ida, ida2 e volta.
#
# Medição de 03/12 ("M3 mede", 6 largadas, folga na régua até cada pé): a folga
# total é ~1 cm (0,5 por lado) e o desvio foi +2,5 +1,5 +0,5 -2,5 +1,25 +1,25
# (+ = à direita), com o "m4 lado" sempre perto de zero: a odometria NÃO vê o
# erro da largada. Média +0,75 -> linha 0,75 cm à esquerda (RETA1 -1,2, DIAG
# +0,9, RE +1,2). O espalhamento (5 cm) é muito maior que a folga: só as
# constantes não garantem a passagem.
#
# Histórico (git): a versão com paradas nos giros e a versão em passos de
# reserva foram tiradas do arquivo; estão nos commits 626a5dc e 14ce93a.
# A parada de medição (M4C_MEDE, antes dos ganchos) dava salto de rumo de ~6
# graus na reta seguinte, e por isso foi removida.
# 04/12: o anexo ficou mais estreito (3 cm de folga por lado no arco) e na
# mesa o robô passava mais à direita, sem medida. Linha 1 cm à esquerda, pela
# mesma conta (RETA1 -1,6, DIAG +1,2, RE +1,6). Com a régua da "M3 mede" o
# valor exato: desvio = (folga esquerda - folga direita) / 2.
# 04/12, depois: passava muito à esquerda no arco -> linha 0,5 cm à direita
# (metade da anterior): RETA1 27,8 -> 28,6 e DIAG 25,1 -> 24,5. O M4C_RE não
# muda (a volta também anda 0,5 cm à direita, pelo mesmo arco); na saída 3 a
# ré M4N_RE encurta 0,6 (80 -> 79,4) para a parada ao lado da gangorra ficar
# no mesmo y (fica só ~0,8 cm mais a leste).
# De novo (pedido: um pouco mais à direita): mais 0,5 cm pela mesma conta,
# RETA1 28,6 -> 29,4, DIAG 24,5 -> 23,9 e M4N_RE 79,4 -> 78,8.
# E mais uma vez (+0,5 cm): RETA1 30,2, DIAG 23,3 e M4N_RE 78,2.
# 04/12 (pedido da mesa): a reta depois do arco 2,5 cm mais longa (M4C_M8
# 20,4 -> 22,9); a ré cresce igual (M4C_RE 29,8 -> 32,3) para a curva de
# volta começar no mesmo ponto e a volta passar no mesmo lugar do arco.
# 07/12, régua da "M3 mede": folga 3 à esquerda e 4 à direita -> o robô
# passava 0,5 cm à esquerda do meio. Linha 0,5 cm à direita: RETA1 30,2 ->
# 31,0 e DIAG 23,3 -> 22,7. E a volta: nos 6 logs de 04/12 o "m4 lado volta"
# deu +0,7 a +2,6 (média +1,5) com a ida em ~0, isto é, a ré passava 1,5 cm à
# direita da ida (mais 0,5 com a linha nova). M4C_RE 32,3 -> 35,4 (+2/0,643)
# leva a volta 2 cm à esquerda, para cima da linha da ida. A parada ao lado
# da gangorra fica no mesmo ponto: M4N_RE 78,2 -> 77,9 (mesma distância da
# gangorra) e M4N_LESTE 0 -> 2,5 (devolve os 2,5 cm que ela foi para oeste).
# 07/12, mesa: bateu no lado direito do arco. Linha inteira (ida e volta)
# 2,5 cm à esquerda: RETA1 31,0 -> 27,1 (-2,5/0,643) e DIAG 22,7 -> 25,7; o
# M4C_RE não muda. Parada da gangorra no mesmo ponto: M4N_RE 77,9 -> 80,9 e
# M4N_LESTE 2,5 -> 6,4.
# Depois, mais 2 cm à esquerda (pedido da mesa): RETA1 24,0, DIAG 28,1,
# M4N_RE 83,3 e M4N_LESTE 9,5. E 1 cm de volta à direita: RETA1 25,6, DIAG
# 26,9, M4N_RE 82,1 e M4N_LESTE 7,9.
# 03/12 16h40: o anexo da frente ficou 2,5 cm mais comprido. O robô para 2,5
# cm antes na M8 (M4C_M8 22,9 -> 20,4) e a ré encurta igual (M4C_RE 30,7 ->
# 28,2), para a curva de volta começar no mesmo ponto e a linha do arco não
# mudar. Na saída nova, o ponto de encostar na rampa recua igual (M4N_X).
# 10/12: a linha foi 2 cm à direita de manhã (batia no pé esquerdo) e voltou
# no mesmo dia, com a parada da gangorra e o ponto da rampa (2 cm ao sul): o
# robô largava com o dedo ainda no botão (largada ao apertar, de 09/12 à noite)
# e chegava fora do lugar, variando de corrida para corrida (4 passagens limpas
# e 1 batida no pé DIREITO com a linha deslocada). A largada voltou a ser ao
# soltar e as constantes, às de 09/12. Com a largada antiga, se ainda passar
# fora do meio: 1 cm à direita = RETA1 +1,6, DIAG -1,2, ARCO +1,2, M8 -1,6 (e
# +1,6 no 39,4 do _m4_lado); à esquerda, o contrário.
# 10/12 tarde (medida da mesa, já com a largada ao soltar): 1,5 cm à direita.
# Com 1,0 (14h29, 14h34 e 14h36) encostou ou bateu no pé ESQUERDO nas 3
# corridas; com 1,5 passou limpo (14h25). Fica em 1,5.
# RETA1 25,6 -> 27,9 e DIAG 26,9 -> 25,1; a reta de baixo do arco cresce o que
# a diagonal encurtou (M4C_ARCO 27 -> 28,8) e a da M8 encurta o que a primeira
# cresceu (M4C_M8 22,9 -> 20,6), para a entrega na M8 cair no mesmo ponto.
M4C_RETA1 = 27.9     # cm em NORMAL, da largada até o começo da primeira curva
M4C_R1 = 25          # cm de raio da curva de 40 graus para a diagonal
M4C_DIAG = 25.1      # cm em NORMAL na diagonal, antes do arco
M4C_ARCO = 28.8      # cm por baixo do arco, a M4C_V_ARCO
# 10/12 (decisão da equipe, sem robô; conferir na mesa): a ida por baixo do
# arco em NORMAL (era LENTO, 1,8 s; a volta já passa ali em NORMAL): ~0,8 s.
# Os últimos 6 cm continuam em LENTO, para a curva da M8 começar na velocidade
# de sempre: entrando nela em NORMAL o gêmeo entregava ~1 cm mais ao norte.
# Caixa que não sair dos ganchos -> 200, ou LENTO de volta.
M4C_V_ARCO = NORMAL  # mm/s por baixo do arco, na ida (menos os 6 cm finais)
M4C_R2 = 12          # cm de raio da curva de 40 graus para a M8
M4C_M8 = 20.6        # cm em NORMAL até perto da M8 (mais M4C_FIM no rumo 3)
# 09/12 (pedido da mesa): a entrega dos funcionários 2 cm mais funda (M4C_FIM
# 10 -> 12). Entrega curta ou funda demais -> M4C_FIM. A volta da saída 3 parte
# de onde o robô parou, então não muda; na m4_e_m8 a ré cresce igual (M4C_RE
# 35,4 -> 37,4).
M4C_FIM = 12         # cm finais até a M8, no rumo 3


def _m4_lado(onde, sul=0):
    # Distância (cm) à linha da diagonal que passa certo no arco: rumo -40 por
    # x=40,1 y=1,7 (log de 26/11; 03/12: 1,2 cm a oeste; 04/12: 1,6 a oeste e
    # depois 0,8 + 0,8 + 0,8 + 0,8 a leste; 07/12: 3,9 + 3,1 a oeste e 1,6 a leste;
    # 10/12: 2,3 a leste).
    # + = à direita.
    # sul = cm que a largada fica ao sul da de sempre (a linha sobe igual).
    x, y, r = posicao()
    print("m4 lado", onde, (x - 39.4) * 0.643 - (y - 1.7 - sul) * 0.766, r)


def _m4_ate_m8(sul=0):
    # Ida até a M8: para lá, sem ré nenhuma, e devolve o ponto "ida2" (logo
    # depois do arco), para a volta refazer a linha da ida.
    # sul = cm que a largada fica ao sul da de sempre. Para cair na MESMA
    # diagonal da mesa, a reta encurta sul/tan(40) e a diagonal alonga
    # sul/sen(40); daí em diante o caminho na mesa é o mesmo (na odometria,
    # tudo aparece `sul` cm mais ao norte).
    andar_no_rumo(M4C_RETA1 - sul * 1.192, 0, parar=False)
    curva(M4C_R1, -40)
    andar_no_rumo(M4C_DIAG + sul * 1.556, -40, parar=False)
    _m4_lado("ida", sul)
    andar_no_rumo(M4C_ARCO - 6, -40, M4C_V_ARCO, parar=False)
    andar_no_rumo(6, -40, LENTO, parar=False)
    _m4_lado("ida2", sul)
    ida2 = posicao()
    curva(M4C_R2, 40, parar=False)
    andar(M4C_M8, parar=False)
    andar_no_rumo(M4C_FIM, 3)
    # Funcionários entregues na Área Industrial: avisa o Dispositivo Maker
    # (o broadcast segue sozinho; o robô não espera).
    avisar_maker()
    return ida2


# M3 + M1 + rampa (item 3 do menu desde 04/12): a ida acima e a volta num V, em
# vez de ir para a base. Ré reta só na diagonal do arco (rumo -40), da M8
# até um vértice a oeste da gangorra; giro curto; e de frente para leste, por
# cima da barra da gangorra da M1 (a peça fixa baixa o lado leste), até o meio
# da rampa da M3, que é empurrada até as 3 áreas dos blocos. Termina lá.
# (A 1ª versão, com um U por dentro da base, era lenta: commit 2e066dd.)
#
# ATENÇÃO: os números saíram do DESENHO do mapa (erro de uns 4 cm) e do log de
# 03/12 15h47, não da mesa. A ré começa em x~82 y~33,5; cada cm de ré dá x-0,77
# e y-0,64. Pelo mapa: gangorra de x~0 a 21 em y~-39 a -41,5; rampa de x~41 a
# 50 em y~-29 a -51 (meio em y~-40); áreas dos blocos em x~68; parede oeste em
# x~-14 e sul em y~-52. Esperado: medição em x~16 y~-22; vértice em x~2 y~-33.
# Mesa, 03/12 16h18 (ré reta de 86): parou em x~22 y~-30 (odometria), no rumo
# -40, com a traseira a 6 cm da gangorra. Pedido: endireitar antes, para ficar
# no rumo 0 a uns 3 cm da gangorra. Daí a curva de ré no fim: ela anda
# 0,64 x raio para oeste e 0,23 x raio para o sul. Esperado: x~8 y~-36.
# 16h22 (ré 88): parou em x=9,2 y=-32,7 rumo -1,3, mas EM CIMA da faixa da
# gangorra (foto: centro ~2,5 cm ao norte do meio da faixa) e com a traseira
# na borda oeste. Para o lado direito ficar a 3 cm da faixa faltam ~9,5 cm
# para o norte: ré 88 -> 73 (também fica ~11,5 cm mais a leste; x~21 y~-23).
# 16h27 (ré 70): parada boa (x~20 y~-22 rumo 0, ao norte da gangorra).
# Resto até a rampa (ESTIMADO pela foto e pelo mapa, ainda sem medida da
# mesa): na odometria a faixa da gangorra vai de x~11 a ~30 com o meio em
# y~-35; a rampa deve começar em x~50, com o meio também em y~-35. O robô
# anda M4N_LESTE ao lado da gangorra, desce em diagonal por cima da ponta
# leste até (M4N_X, M4N_Y), vira para 0 e empurra.
# 16h29 (LESTE 8, X 42, EMPURRA 23): fez o desenho (diagonal no rumo 47 até
# x=42,1 y=-35,2; fim em x=64,8), mas passou longe da gangorra e só terminou
# a diagonal já em cima da rampa (no meio dela: o y está certo). Daí a
# diagonal 8 cm mais a oeste: LESTE 8 -> 0 e X 42 -> 34, com o mesmo fim
# (EMPURRA 23 -> 31).
# 04/12 17h42 (largada 3 cm ao sul; y na conta antiga): a curva de ré saiu no
# rumo certo (-41; ontem saía em -31 a -36 e a ré escorregava para o sul) e a
# parada foi em x=17,7 y=-16,4, uns 6 cm mais longe da gangorra que a parada
# boa: não fez a M1. A diagonal desceu no rumo 53 até o ponto certo pela
# odometria (x=31,4 y=-35,3), mas na mesa o robô ficou ~3 cm ao norte do meio
# da rampa e, no giro para o rumo 0, arrastou a gangorra (a roda direita cai
# em cima da faixa). Daí: ré 71 -> 80 (parada ~5,8 cm mais ao sul e ~6,9 mais
# a oeste: x~11 y~-22; a diagonal fica em ~38 graus) e M4N_Y -35 -> -38.
# 04/12 noite: parada, rampa e arco certos, mas no giro para o rumo 0 a
# TRASEIRA desce em cima da ponta da gangorra e a derruba. Girando parado, a
# traseira sempre termina atrás do robô, na linha da gangorra: o que a livra é
# girar mais a leste. Ponto do giro 4 cm a leste (M4N_X 31,5 -> 35,5), com o
# mesmo fim do empurrão (M4N_EMPURRA 31 -> 27). O limite é a frente tocar a
# rampa durante o giro (com o anexo de hoje, x~39,5 já ficava em cima dela).
# Depois (pedido da mesa): empurrar mais a rampa, M4N_EMPURRA 27 -> 32 (fim
# em x~67,5).
# M4N_MEDE = True para no fim dessa curva, paralelo à gangorra, para conferir.
# Ajuste: longe/perto da gangorra (norte/sul) -> M4N_PARA_Y; mais a leste ou
# oeste -> M4N_PARA_X (linha "m4n parada");
# ainda arrasta a gangorra no giro -> M4N_X maior (gira mais a leste, depois
# da ponta); rampa fora do meio -> M4N_Y (linha "m4n na rampa"); rampa curta
# ou longa -> M4N_EMPURRA.
M4N_MEDE = False     # True = para no rumo 0 ao lado da gangorra; False = inteira
M4N_R = 20           # cm de raio da curva de ré de 40 graus que deixa no rumo 0
# 07/12 (trocada em 09/12 pela volta contínua, ver M4V_ abaixo; hoje é só a
# reserva dela): a volta passou a ser por PONTOS da odometria. No log das 15h07 a curva
# de ré emendada depois da M8 travou (virou 13 dos 43 graus, erro -29,5) e a
# ré da diagonal virou o resto andando, torta por baixo do arco; a parada da
# gangorra caiu 14 cm ao norte. Agora: ré da M8 parando, ré até o ponto "ida2"
# da própria corrida (logo depois do arco), giro parado para -40 e ré nessa
# linha, que é a mesma da ida (o arco passa onde a ida passou). A ré acaba
# onde a curva de ré deixa o robô em y = M4N_PARA_Y, e uma reta no rumo 0
# leva até x = M4N_PARA_X. Sem M4N_RE nem M4N_LESTE: mudar a linha do arco
# (M4C_RETA1/DIAG) não mexe mais na parada.
# Parada = média dos "m4n mede" das 8 corridas de 04/12 depois do ef5d400
# (gangorra boa): x de 8,2 a 11,6, y de -17,4 a -21,8.
M4N_PARA_X = 10.0    # parada ao lado da gangorra, rumo 0, pela ODOMETRIA (y já
M4N_PARA_Y = -19.7   # com M4N_SUL). Longe da gangorra -> Y menor (mais ao sul)
M4N_X = 35.5         # ponto onde começa o empurrão da rampa, pela ODOMETRIA
M4N_Y = -38.0        # (ir_para): no meio da rampa, antes de encostar nela
M4N_EMPURRA = 32     # cm no rumo 0, até o fim do empurrão (x~67,5). 09/12: em
#                      NORMAL (era LENTO, 2,6 s; a equipe liberou só o empurrão,
#                      a diagonal sobre a gangorra segue em LENTO). Joga os
#                      blocos da rampa -> LENTO de volta no andar_no_rumo dele
# 03/12 noite: esta saída passa a largar 3 cm mais ao sul (à direita do robô,
# lado da M1/M3/M2). A ida compensa (reta 3,6 cm menor, diagonal 4,7 maior) e
# o ponto da rampa sobe igual na odometria. M4N_Y e os y dos comentários acima
# continuam na conta da largada antiga; os "m4n ..." do log saem com y + 3.
M4N_SUL = 3.0        # cm da largada ao sul da antiga (0 = largada antiga)
# Volta à base (10/12): o arco gira o rumo que aponta a traseira para a base
# visto de ONDE O EMPURRÃO ACABOU. Ele anda ~10 cm para oeste (dali o rumo
# certo já é ~2,5 graus maior), e o rumo ainda gira uns graus depois do arco,
# já na ré por tempo (2,5 no gêmeo; 4,7 na última curva da M5, log de 08/12):
# as duas coisas se compensam. Chega ao norte da largada -> some 2 ou 3 aos
# graus do arco (no código); ao sul -> tire.
M4N_R_SAI = 25       # cm de raio do arco de ré que sai da rampa (o raio da
#                      última curva da M5, que emenda numa ré por tempo igual)
M4N_FINAL_S = 1.4    # s de ré em MAXIMO até a base. Parou antes da base ->
#                      aumente (0,1 s = 4,5 cm); bate forte no fundo -> diminua
# 09/12: a volta da M8 até a linha do arco virou UM movimento contínuo, que já
# chega alinhado antes dos pés. Do jeito de 07/12 o robô parava no ponto "ida2"
# e girava ali, parado, até 73 graus (log de 08/12 17h10), com a traseira (13
# cm) ao lado do pé esquerdo do arco: a quina traseira esquerda passava a ~12,5
# cm da linha, e na ida, que não bate, ela não passa de ~11. Além disso a ré
# saía com o resto do giro (até 3,6 graus) para corrigir já debaixo do arco.
# Agora, sem parar: ré reta curta (solta os funcionários sem girar encostado
# neles), arco suave que abre o rumo (até M4V_RUMO), reta de ré e arco de raio
# M4V_R que entra na diagonal no rumo -40. A reta do meio é CALCULADA da
# posição medida, para o arco acabar em cima da linha da ida (a M8 varia
# vários cm de lado de uma corrida para outra e isso não muda onde ele entra
# na linha). Daí para a frente é a ida de trás para a frente.
# Se a emenda acabar a mais de 5 graus de -40 (curva que não virou), ele gira
# parado o que falta (virar_para(-40) no log); a mais de 2,5 cm da linha
# (batida), volta ao jeito de 07/12: ré até o "ida2" (ir_para de ré) e giro.
# 09/12 15h48, mesa: a volta entrou certa na linha ("m4 volta" -1,1 cm, rumo
# -40,5), mas com o rumo fixo de 22 ela abriu demais para o norte: saiu do
# tapete e bateu na M9. Nesse dia o robô parou na M8 4 cm mais ao norte que
# nos logs de 08/12, e a quina traseira esquerda foi 18 cm ao norte do "ida2"
# (na ida ela chega a ~10; o giro parado de 08/12 chegava a 13, sem bater).
# Agora a abertura depende de onde ele parou na M8: M4V_ABRE graus com a M8
# na altura (y) do "ida2", mais 2,5 graus por cm que ela ficar ao sul, até
# M4V_RUMO. Menos de 5 graus: nem abre, é ré reta e o arco, a ida de trás
# para a frente. Assim o arco acaba sempre perto do "ida2" (e não 4 a 9 cm
# antes) e a quina não passa de ~13 cm ao norte dele. Tudo em NORMAL e, livre
# do arco, RAPIDO (pedido: mais rápido).
# Ajuste, pela linha "m4 volta" do log (cm à direita de onde devia passar, e
# o rumo, no fim do arco; o normal é até 1 cm e de -39 a -42):
#   bate no pé ESQUERDO do robô na volta -> M4V_LADO maior (volta mais à
#       direita da ida); no DIREITO -> menor;
#   ainda girando quando a traseira chega nos pés -> M4V_ABRE maior (cada
#       2,5 graus alinham 1 cm mais cedo, e a traseira sobe ~0,7 cm ao norte);
#   sai do tapete ou chega perto da M9 -> M4V_ABRE menor (e M4V_RUMO, o teto);
#   arrasta os funcionários ao sair da M8 -> M4V_SOLTA maior;
#   rumo longe de -40 no "m4 volta" -> vel menor nos andar/curva da volta.
M4V_SOLTA = 7        # cm de ré reta na M8, antes de começar a virar
M4V_ABRE = 5.3       # rumo da ré com a M8 na altura do "ida2" (o arco de abrir tem raio 20)
M4V_RUMO = 18        # teto do rumo da ré (M8 4,5 cm ou mais ao sul do "ida2")
M4V_R = 12           # cm de raio do arco que entra na diagonal (o da ida)
M4V_LADO = 1.0       # cm à direita da linha da ida por onde a volta passa (a de 15h48 ficou 1,1 à esquerda do pedido)
# 10/12, mesa: o arco que entra na diagonal, em NORMAL, acabou 7 a 23 graus
# antes do rumo em 4 de 4 corridas ("m4 volta" com rumo -17 a -33; a roda de
# fora pede 490 mm/s), e a reserva era um ir_para de ré até o "ida2", que
# estava a 1 cm: o robô virava de lado (até 95 graus, derrapando ao lado dos
# pés), andava 1 cm e desvirava, ~2 s. Agora o arco vai a M4V_V (a 200 fechou
# em 09/12 15h48 e fecha no gêmeo) e a reserva é só o giro que falta, no
# lugar; o ir_para fica para quando o robô acabou a mais de 2,5 cm da linha.
# "m4 volta" ainda com rumo longe de -40 -> M4V_V menor (150).
M4V_V = 200          # mm/s do arco que entra na diagonal
M4V_ARCO = 35        # cm de ré em NORMAL, da entrada na linha até livrar o arco


def m4_m1_m3():
    xa, ya, _ = _m4_ate_m8(M4N_SUL)
    # Da M8 até passar de ré por baixo do arco, pela linha da ida (rumo -40
    # pelo ponto xa, ya, o "ida2"). Ver os comentários de 09/12 acima.
    h = int(min(M4V_ABRE - 2.5 * (posicao()[1] - ya), M4V_RUMO))
    andar(-M4V_SOLTA, parar=False)
    if h < 5:
        h = 3
    else:
        curva(-20, h - 3, parar=False)
    # Reta até onde o arco de raio M4V_R acaba em cima da linha: o arco anda
    # R.(1 - cos) de lado, e a reta, sen por cm (ângulo = rumo + 40). O rumo
    # da conta é o meio entre o medido e o pedido: no fim do arco o medido
    # ainda vem atrás, e a reta termina de chegar no pedido.
    x, y, r = posicao()
    a = ((r + h) / 2 + 40) * pi / 180
    d = ((x - xa) * 0.643 - (y - ya) * 0.766 - M4V_LADO - M4V_R * (1 - cos(a))) / sin(a)
    andar(-max(d, 2), parar=False)
    curva(-M4V_R, -40 - h, M4V_V, parar=False)
    x, y, r = posicao()
    d = (x - xa) * 0.643 - (y - ya) * 0.766 - M4V_LADO
    # k = quanto o y desce por cm de ré: 0,643 no rumo -40. Emendada, a ré
    # segue no rumo em que o robô chegou (perto de -40), e a conta usa o medido.
    k = 0.643
    if abs(d) > 2.5:
        ir_para(xa, ya, de_re=True)
    elif abs(r + 40) > 5:
        virar_para(-40)
    else:
        andar_no_rumo(-M4V_ARCO, -40, parar=False)
        k = sin(-rumo() * pi / 180)
    # Só depois do comando: parado no print, o robô seguiria girando.
    print("m4 volta", d, r)
    # A curva de ré de 40 graus anda 2R.sen(20) no rumo -20: 0,643R para oeste
    # e 0,234R para o sul. A ré na diagonal termina onde a curva deixa o robô
    # em y = M4N_PARA_Y.
    y_curva = M4N_PARA_Y + M4N_R * 0.234
    andar_no_rumo(-(posicao()[1] - y_curva) / k, -40, RAPIDO)
    _m4_lado("volta", M4N_SUL)
    curva(-M4N_R, 40)
    print("m4n mede", posicao())
    if M4N_MEDE:
        return
    andar_no_rumo(M4N_PARA_X - posicao()[0], 0, LENTO)
    print("m4n parada", posicao())
    ir_para(M4N_X, M4N_Y + M4N_SUL, LENTO)
    print("m4n na rampa", posicao())
    andar_no_rumo(M4N_EMPURRA, 0)
    print("m4n fim", posicao())
    # Volta à base (04/12): giro curto de ~25 graus e ré reta até a largada.
    # A reta passa ~8 cm ao norte de onde o robô parou ao lado da gangorra,
    # longe dela. (De frente o giro seria de ~155 graus; o arco de ré direto,
    # raio ~86, passaria por cima da gangorra.)
    # 09/12: o giro saiu do RELAMPAGO. Nos logs ele levava 0,86 a 1,26 s
    # "oscilando" (e derrapou no piso liso); os giros de 30 graus em PRECISO
    # desta mesma saída levam 0,47 a 0,8 s.
    # 10/12 (sem robô; conferir na mesa): o giro parado (encostado na rampa)
    # virou um arco de ré, que já sai virando para a base, e a ré chega como
    # a da M5: por tempo, em MAXIMO, sem frear (decisão da equipe). ~1,1 s.
    x, y, _ = posicao()
    curva(-M4N_R_SAI, int(atan2(-y, x) * 57.3), parar=False)
    andar(segundos=-M4N_FINAL_S, vel=MAXIMO)


# Corrida de MEDIÇÃO do arco (03/12): o mesmo começo da m4_e_m8, mas para em
# LENTO antes dos pés do arco e fica parada. Meça com a régua a folga do robô
# (o ponto mais largo) até cada pé: desvio = (esquerda - direita) / 2, + = robô
# à direita. Larga no mesmo lugar da saída definitiva (M4N_SUL ao sul). A odometria ("m4 lado") não enxerga o erro da largada; a régua sim.
#   M4M_PARA = 8   para logo antes dos pés (5 largadas, recolocando o robô).
#   M4M_PARA = 27  para onde a m4_e_m8 começa a curva para a M8 (= M4C_ARCO).
M4M_PARA = 8         # cm em LENTO depois da diagonal, até parar


def m4_mede():
    andar_no_rumo(M4C_RETA1 - M4N_SUL * 1.192, 0, parar=False)
    curva(M4C_R1, -40)
    andar_no_rumo(M4C_DIAG + M4N_SUL * 1.556, -40, parar=False)
    _m4_lado("ida", M4N_SUL)
    andar_no_rumo(M4M_PARA, -40, LENTO)
    _m4_lado("mede", M4N_SUL)


# Saída 4: M5 (reta de 102 e giro até travar) e M2 (anexo2 no rumo 70).
# Log 26/11 (versão anterior, no git): 21,3 s. Tirado o virar_para(0) (o
# andar_no_rumo(35, 6) já gira de -50 direto para 6), a reta de 102 em RAPIDO
# e a volta de ré (de frente o giro era de ~119 graus; de ré, ~63), com o
# anexo2 girando parado antes dela. O arco de ré até a base subiria ~R=75 cm
# ao norte: não.
# Mesa, 28/11: 102 -> 99,5 (pedido), depois +1,5 -> 101.
# Alvos (linhas T): batente x~100,8 y~0,4; depois do andar(5), x~131,7
# y~-16,6. Ajuste: x do batente fora -> M5_RETA.
M5_RETA = 99.5       # cm em RAPIDO até a M5 (02/12: 102 -> 101; 07/12: 99,5)
# 09/12: o vai e volta do começo era de 5 cm em NORMAL (1,17 s nos logs). A
# equipe disse que ele serve, mas pode encurtar: 2 cm em RAPIDO.
M5_VAIVEM = 5        # cm para a frente e para trás antes de sair. Não fez o
#                      efeito de antes -> 5
# 07/12 (pedido da mesa): SEM o virar_ate_travar da M5. O robô vira para
# M5_MEIO, anda M5_AVANCO e já dá a ré. Sem aquele giro a ré sai no rumo -28
# (era ~-55), então ela cresce de 8 para 12: termina na MESMA reta de rumo 11
# que levava à M2 (em x~90 y~-0,6 no log), mais ao norte que a ré antiga (longe
# da caixa da M9). A chegada na M2 virou um ponto da odometria: a média das
# duas corridas de 07/12 (x=128,9 y=-8,0 e x=129,2 y=-8,4 no log).
M5_MEIO = -28        # rumo do giro da M5, onde anda M5_AVANCO (02/12)
# 10/12 14h (pedido da mesa): depois do giro que ajeita o bloco, anda 3 cm
# para a frente (era 1) para empurrá-lo para dentro, e a ré cresce igual
# (M5_RE 12 -> 14): o desvio e o resto do percurso partem do ponto de sempre.
M5_AVANCO = 3        # cm para a frente depois do giro da M5
M5_TRAVA_MS = 250    # ms com o rumo parado para o giro da M5 desistir
# 09/12 15h30: o rumo em que esse giro trava MEDE onde o robô está. O normal é
# -24 a -27,6 (18 corridas, 10 completas). Travando em -22 ou antes (6
# corridas, 1 completa) o robô está mais perto da M5, ao NORTE de onde a
# odometria diz: bateu no trilho da M6 em 5 das 6, errou a M7 e pegou na M5 na
# volta. Aí a posição estimada sobe M5_TRAVA_CM por grau travado antes de
# M5_TRAVA_RUMO, e os pontos fixos (M2, pista, gancho, volta) descem junto.
# 0,3 cm/grau: com a entrada em 152,2 (folga ~1,6 cm) quem travou 3,5 graus
# antes passou limpo e quem travou 5 raspou. M5_TRAVA_CM = 0 desliga.
M5_TRAVA_RUMO = -25.5
M5_TRAVA_FAIXA = 2.0  # graus antes de M5_TRAVA_RUMO que ainda são normais
M5_TRAVA_CM = 0.3     # cm ao norte por grau
M5_TRAVA_MAX = 6.0    # graus: acima disso corrige só isto (1,8 cm)
M5_RE = 14           # cm de ré depois da M5, no rumo M5_MEIO
# 07/12 15h49: na reta para a M2 o lado esquerdo bateu no bloco recém-colocado
# (no log o rumo foi de 12,6 para 7,9 e o robô chegou 2,4 cm ao norte). Agora
# ele passa por um ponto de desvio ao sul do bloco e só depois vai à M2: a
# linha do meio do robô passa ~4,5 cm mais ao sul na altura do bloco.
# 07/12 16h: o desvio parava no meio (dois ir_para). Agora é um movimento só:
# um giro para M5_DESVIO_RUMO, M5_DESVIO cm de reta e, sem frear, UM arco até o
# ponto da M2 (ir_para com arco=True, pela odometria; raio ~37 cm). Passa nos
# mesmos lugares do desvio de dois trechos (y~-8,6 no log em x=109) e chega na
# M2 no rumo ~-17.
M5_DESVIO_RUMO = 27  # rumo da reta que sai para o sul do bloco. Ainda raspa
#                      no bloco -> rumo maior (mais ao sul)
M5_DESVIO = 12       # cm dessa reta antes do arco. Maior = arco mais fechado,
#                      mais ao sul na altura do bloco
M5_M2_X = 129.1      # ponto de chegada na M2, pela ODOMETRIA (ir_para); lá ele
M5_M2_Y = -11.2      # vira para ~70 e vai ao ponto M5_M2_FIM
# 10/12: a ré depois da M2 foi a 11,5 e a 8,5 cm na mesa (batia no bloco da
# M5) e voltou aos 13,5 de 08/12 e 09/12 junto com a largada ao soltar: as
# batidas de hoje vieram com o robô largando com o dedo no botão (ver o
# comentário da linha do arco, M4C_RETA1). Ainda bate na M5 com a largada
# antiga -> menor (não menos que ~8: a frente precisa livrar a M2).
# 14h04 (largada ao soltar, ré 13,5): bateu de novo no bloco da M5. Hoje a ré
# bateu com 13,5 (4 corridas) e com 11,5 e não bateu com 8,5 (13h51): não era a
# largada. Fica em 9.
M5_M2_RE = 9         # cm de ré depois da M2 (até 09/12: 13,5)
# 08/12 18h: a chegada NA M2 também é um ponto da odometria (ir_para), e não
# mais "vira para 70 e anda 9". O arco acima acaba em y de -8,1 a -8,9 quando o
# giro do desvio passa ~6 graus e volta (13 corridas, todas as completas) e em
# -9,9 a -10,7 quando ele para 2 a 3 graus depois do alvo (4 corridas, nenhuma
# completa): a M2 ficava 1,5 cm mais funda, a reta até a pista saía empurrada
# (erro +2 a +2,5, 1,45 s em vez de 1,13) e a M6 e a M7 erravam. O ponto é o da
# partida perfeita (16h23: x=132,1 y=-17,2).
M5_M2_FIM_X = 132.1
M5_M2_FIM_Y = -20.2  # + M5_SUL
M5_ANEXO = 160       # graus do anexo2 na M2 (horário); 180 travava em 163
# Laço M6/M7, M6 com folga de -3,5 (empurra 3,5 cm). Alvos (linhas T):
M5_ENTRA_X = 151.4   # (10/12 14h: 152,2 -> 153,7 -> 154,7 -> 154,2; 14h15: 151,4 com Y -11,8, ver M5_ENTRA_MAIS; 09/12 15h: 150,7 -> 152,2, ver abaixo; 07/12: 147 -> 148,5 -> 150 -> 149,2: 0,5 cm mais perto do trilho, pedido; 08/12 18h: 150,7, bateu no trilho com o giro para -40 parando em -41,4) entrada da pista da M6, pela ODOMETRIA (ir_para). Com a
M5_ENTRA_Y = -11.8   # (10/12 14h15: era -9,2; 08/12 18h45: era -8,3, ver abaixo) reta fixa de 16,7 cm, x<=145,6 batia no trilho (3 de 5
#                      corridas; acontece quando o giro da M5 trava no bloco) e
#                      x~146,6 passou limpo em 5 de 5. Ainda bate -> X +0,5.
#                      Critério no log: erro do andar_no_rumo(.., -40) < 2.
# 08/12 18h45: o giro antes da reta até a entrada às vezes para 3 graus fora
# (atrito) e, em 24 cm, a entrada fica até 1,4 cm ao norte. Com X = 150,7 ela
# chegou em y de -3,9 a -6,1 (pedido -5,3): bateu no trilho nas duas vezes com
# y >= -4,5 e passou limpo com y <= -5,2 (4 de 5). A entrada desce 0,9 cm
# (0,7 cm mais longe do trilho); às 18h10 ela entrou em y = -6,0 e empurrou o
# carrinho normalmente. Carrinho escapando do trilho -> voltar para -8,3.
# 09/12 15h: bateu de novo com a entrada no lugar (150,6; -5,3): na 1ª reta da
# pista o rumo foi empurrado 8,7 graus. Pedido da mesa: andar mais antes de
# virar. A entrada vai 1,5 cm adiante e a 1ª reta sai em M5_PISTA_ENTRA_RUMO
# (-43 em vez de -40), para acabar no mesmo ponto de antes (x~164,5 y~5,6):
# a 2ª metade, a volta e a M7 não mudam.
M5_PISTA_ENTRA_RUMO = -43
# 10/12 14h15 (mesa: bate no trilho INDO até a entrada). Com a ré da M2 curta
# (9 cm) a reta até a entrada sai apontando para o norte (rumo -6) e chega com
# a frente esquerda no começo do trilho: em 2 de 3 corridas o rumo foi
# empurrado 4,5 e 4,9 graus nessa reta (13h51 e 14h09). Agora o robô entra na
# MESMA linha da pista 3,8 cm antes (2,8 a oeste e 2,6 ao sul: X 154,2 ->
# 151,4 e Y -9,2 -> -11,8), chegando no rumo ~0, sem apontar para o trilho, e a
# 1ª reta cresce M5_ENTRA_MAIS para acabar no mesmo ponto: a pista, a volta e a
# M7 não mudam. Mexeu na ré da M2 -> nada a acertar aqui (a entrada é um ponto
# fixo). Pista mais longe do trilho -> M5_ENTRA_X maior (0,5 por vez).
M5_ENTRA_MAIS = 3.8
M5_PISTA = 34.0      # cm empurrando o carrinho da M6 (02/12: +9,5; 07/12: 41,5 -> 34,
#                      o carrinho passava da área verde)
M5_PISTA_RUMO = -45  # rumo da 2ª metade: o carrinho saía da área verde pela
#                      direita (02/12). Mais negativo = mais para a esquerda.
# 09/12 17h (pedido da mesa): chegar como chega, mas andar 0,5 cm mais rente
# ao trilho quando já está ao lado dele. A entrada e a 1ª metade não mudam; a
# 2ª metade era um arco só de -43 a -45 (fecha 0,3 cm para o trilho) e agora
# começa com 5 cm até o rumo M5_FECHA_RUMO e depois abre para M5_PISTA_RUMO:
# fecha 0,8 cm (+0,5 no fim da pista, +0,4 já a 11 cm). As rés não mudam: a
# volta passa 0,5 cm mais rente e acaba ~0,4 cm a oeste e ao norte do ponto de
# sempre (x~151,6 y~-7,8 no log), e o arco do gancho chega ~2 graus menos
# virado (a linha da M7 vai ~0,1 cm para longe do braço).
# Raspa no trilho ou o carrinho escapa -> M5_FECHA_RUMO -46 (-0,15 cm); ainda
# longe -> -48 (+0,15 cm). Com -44 a pista passa onde passava antes.
# (Os 5 cm vão direto no código: o programa está no limite de bytes do hub.)
M5_FECHA_RUMO = -47  # rumo no fim dos 5 cm que fecham para o trilho
# 08/12 18h30: com a entrada em 150,7 a ré da pista acabava em x~153,3 (era
# ~151,2) e o arco do gancho, 2 cm mais curto, chegava mais virado (-25 em vez
# de -18): o giro sem ré avançava mais e a linha da M7 saía 1,5 cm fora. A
# última ré volta ao ponto de sempre (x~151,2 y~-8,0): 18,4 cm no rumo -39.
# 18h45: com a entrada 0,9 cm ao sul, a ré tem de acabar no ponto da rodada
# das 18h23 (x=152,0 y=-8,2), que fez a M7: 17,8 cm na direção -41. Emendada,
# essa ré anda uns 4 graus além do rumo pedido (nos logs: pedido -39/-40,
# andou em -43 a -43,6), então o rumo pedido é -37.
# 10/12 14h (13h59, largada ao soltar e constantes de 09/12): ainda bateu no
# trilho, com a entrada no lugar pela odometria (151,6; -6,1). Pedido da mesa:
# andar mais para a frente. Entrada 1,5 cm adiante (M5_ENTRA_X 152,2 -> 153,7)
# no MESMO rumo -43: a pista inteira passa 1,0 cm mais longe do trilho e acaba
# 1,1 cm mais adiante. (Às 13h51 a entrada foi a 153,2 com a reta em -45, que
# cai na mesma linha de antes: não afastava do trilho, e bateu.) A última ré
# volta ao ponto de sempre: 1,1 cm mais longa e 3 graus mais rasa (17,8 ->
# 18,9 e -37 -> -34).
# Ainda bate no trilho -> M5_ENTRA_X +0,5; carrinho escapando ou passando da
# área verde -> M5_ENTRA_X de volta e M5_PISTA menor.
# 14h04 (entrada em 153,7): o giro para -43 passou 3 graus para o lado do
# trilho e a 1ª reta foi empurrada 11 graus (bateu no começo do trilho).
# Pedido da mesa: andar um pouco mais. Entrada mais 1 cm (154,7), e a última
# ré acompanha pela mesma conta (+0,7 cm e 2 graus mais rasa por cm de
# entrada): 18,9 -> 19,6 e -34 -> -32.
# 14h07 (entrada em 154,7): saída inteira, pista limpa no log, mas passou
# demais (mesa). Meio-termo entre a que bateu (153,7) e essa: 154,2, com a
# última ré em 19,2 e -33.
M5_PISTA_VOLTA = 19.2
M5_PISTA_VOLTA_RUMO = -33
# M7 e volta (02/12 19h10). A M7 é uma gangorra: braço diagonal sobre a base
# redonda C, ponta de cima A (nordeste) e ponta de baixo B (sudoeste). A peça
# mole da frente esquerda (9 cm para fora, ~4,5 cm à frente do eixo) tem de
# passar POR CIMA do braço, de A para B. Medição das 18h32 mais a foto: para o
# robô, C~(192; -4,5), A~(196; 0) e B~(188,5; -8,5); o braço aponta no rumo 130.
# 18h53: descendo quase para o sul a 2 cm de B, 1 a 2 cm de variação entre
# corridas bastavam para bater na M7. Agora o robô se ALINHA com o braço (rumo
# 130) e passa só de FRENTE. Foto das 19h12, parado em (177,3; -2,8) no rumo
# 129: o braço fica ~13 cm à esquerda do eixo e a peça mole cai sobre o meio
# dele. Chamando de "linha" a reta de rumo 130 por esse ponto:
#   - ré RETA saindo do carrinho (a ré antiga virava de -44 para -88 e a
#     frente arrastava o carrinho para fora do verde, foto das 19h12);
#   - chegada ao gancho (até 07/12 era um giro único de ~70 graus logo depois
#     da ré de 13 cm; ver M5_R_CHEGA);
#   - arco fechado que termina na linha, 5 cm antes do ponto da foto, com a
#     peça mole logo antes da ponta A;
#   - frente pela linha: a peça mole passa de A a B e o robô SEGUE até a M7
#     ficar fora do alcance dela (a peça mole não pode voltar por cima do
#     braço, 19h24), sem ré;
#   - giro para o rumo 20 lá longe, ré em diagonal subindo até y~-8,5 e
#     corredor de ré no rumo 0 (16h09 e 18h49: livre da M2).
# 07/12: o giro parado depois da ré de 13 cm batia a quina traseira esquerda
# no trilho da M6. Medidas da mesa: eixo -> ponto mais atrás 13 cm, largura 14,
# folga até o trilho 2 a 3 cm. Girando parado a quina abre 7,8 cm para o lado;
# num arco direto até a linha da M7 (que fica a 12,8 cm da pista: raio 6,4)
# ainda abre 5,2. Agora o robô volta de ré pela pista até a ENTRADA, onde não
# há trilho ao lado (na ida ele chega lá no rumo ~5 e gira para -40: o giro
# de volta varre o mesmo espaço), vai em reta até perto do gancho e entra
# nele num arco de raio M5_R_CHEGA, chegando no rumo de sempre (~24). Nesse
# arco o lado esquerdo não passa da linha onde já estava na pista (sobra a
# folga inteira, 2,6 a 3,6 cm pela conta), e o robô não vai além do gancho
# para leste (não chega perto da borda do tapete).
# 07/12 16h: a linha da M7 saiu no rumo ~146 (passou longe da M7). O arco
# fechado terminava com alvo 131 e a reta emendada pedia 130: 1 grau CONTRA o
# giro, e o firmware deixa o rumo passar ~30 graus e voltar. Os graus das duas
# curvas vinham de rumo(), que carrega o erro de assentamento do giro de antes.
# Agora os rumos são absolutos: a chegada é um virar_para sem ré (arco em
# torno da roda direita, raio M5_R_CHEGA, alvo cravado em M5_CHEGA_RUMO), o
# arco fechado gira a diferença FIXA até M5_M7_RUMO e a reta é um andar (segue
# reto, nunca pede giro contra). O "virar um pouco mais" de 07/12 saiu: sem
# ele a linha ficava em ~126; agora fica em 130 de verdade.
M5_R_CHEGA = 7       # cm de raio do arco de chegada ao gancho: o do giro sem
#                      ré (BITOLA/2 + GIRO_SEM_RE_FOLGA_MM); só entra na conta
#                      do ponto onde o arco começa
M5_CHEGA_RUMO = 24   # rumo de chegada no gancho (o de sempre: 21 a 29 nos logs)
M5_GANCHO_X = 182.4  # ponto onde o arco começa, pela ODOMETRIA (ir_para): o fim
M5_GANCHO_Y = 3.8    # da pista varia de x~176,4 a 179,2 e a reta fixa de 19h33
#                      herdou o erro: o arco acabou 1,9 cm longe demais do braço
#                      e a peça mole não alcançou
# 07/12 16h20: a peça mole passava a ~3 cm do braço (medida da mesa). A linha
# foi 3,3 cm para o lado da M7 (gancho de 181,5; 4,7 para 184,0; 2,6: 1 cm de
# lado = +0,77 em X e -0,64 em Y) e agora sai em 130 cravado (era 134 nessa
# corrida, mais ~0,7 cm). 16h30: bateu na M7; 1 cm de volta (183,2; 3,2)
# e depois mais 0,5 (182,8; 3,5).
# 09/12 17h (pedido da mesa): a linha mais 0,5 cm para longe do braço (182,4;
# 3,8). A peça mole alcança o braço 0,5 cm a menos: se não alcançar, metade
# do passo de volta (182,6; 3,65). A volta não muda (ponto fixo M5_VOLTA_X/Y).
M5_R_M7 = 3          # cm de raio do arco que alinha com o braço. Na mesa ele
#                      anda (-0,5; -4,1) cm (19h33); fim em x~181 y~0,6
M5_M7_RUMO = 130     # rumo do braço da M7 (e da linha). Passa longe do braço
#                      -> menor; carroceria no braço -> maior
M5_M7 = 36           # (07/12: 25 -> 30 -> 34 -> 36) cm de frente pela linha: a peça mole passa da ponta B com
#                      ~8 cm; o resto afasta a M7 antes do giro (x~167 y~-16,3)
# 07/12 16h33: a ré na mesma linha LEVANTOU a bandeira de novo (a peça mole
# voltou por cima). Sem ré: no fim da reta ele gira ali mesmo e sai de ré em
# diagonal para o corredor, como em 02/12. Medida da mesa: no fim dos 34 cm a
# peça mole passou 3 a 6 cm do ponto da bandeira e sobram 5 a 10 cm à frente.
M5_M7_VOLTA = 0      # (0 = sem ré; era 9) cm de ré na mesma linha antes do giro (07/12: a reta foi
#                      de 25 para 30 para concluir a M7; a ré devolve o robô ao
#                      ponto do giro de sempre, porque 5 cm adiante a frente
#                      varreria mais perto da mesa da M2. A peça mole segue
#                      ~11 cm além da ponta B: não volta por cima do braço)
# 07/12 16h: a ré em diagonal era rumo 40 e 15,1 cm a partir de onde a linha
# acabasse; com a linha errada o corredor ficou 8 cm ao norte (trilho da M6 e
# bloco da M5). Agora ela vai de ré até um PONTO da odometria, o começo do
# corredor nas corridas boas (x=153,9 y=-6,0 no log).
M5_VOLTA_X = 153.9   # começo do corredor da volta. Toca a M2 logo no
M5_VOLTA_Y = -9.2    # começo -> Y maior
# 09/12 noite: do fim da linha da M7 até o corredor era giro parado de ~57
# graus, ré de 20 cm até o ponto acima e outro giro parado de ~70 para o rumo
# 0: 3,2 a 4,9 s, e os dois giros falharam em 5 das 11 corridas de 09/12
# (travado, derrapou, rumo 25 fora, invertido). Agora é UM arco de ré, que sai
# no rumo da linha (M5_M7_RUMO) e chega no rumo 0 em y = M5_VOLTA_Y: o raio é
# calculado do y medido, (y - M5_VOLTA_Y) / (1 - cos 130) = 0,609 por cm (~11,8
# cm; nunca menos de 8). O x de chegada acompanha onde a linha acabou (~151),
# e a ré seguinte vai até o x de sempre (M5_VOLTA_X - M5_V_RETA ~ 139), onde
# os arcos do desvio começam. No gêmeo: 2,1 s (era 3,1; 4,3 no piso liso).
# Pela conta, a quina traseira esquerda sobe até y~+5 (no giro parado de antes
# ia a +8,6, o lado do trilho), a frente desce menos para o sul e a peça mole
# passa a ~17 cm da ponta B da M7.
# Ajuste, pela linha T da curva(-11.x, -130, 250) (deve acabar em x~151 y~-6
# rumo ~0):
#   toca a M2 ou passa perto dela no fim do arco -> M5_VOLTA_Y maior;
#   traseira no trilho/carrinho -> M5_VOLTA_Y menor (mais ao sul);
#   arco não fecha o rumo (erro > 5 na linha T) -> M5_V_VEL menor (200).
M5_V_VEL = 250       # mm/s no arco de ré (roda de fora ~425; a 300 ela satura)
# 07/12 17h: a volta pelo corredor reto + S batia na M5 de todo jeito (16h17,
# 16h33, 16h48, 16h53): de ré no rumo ~0 a frente esquerda passa rente ao bloco
# e o S joga a traseira para cima dele. Na IDA o desvio passa limpo, então a
# volta agora REFAZ o desvio de ré, nas mesmas poses: reta curta, um arco que
# desce (até x~127 y~-8,3), o arco de volta até o rumo M5_DESVIO_RUMO, a
# reta do desvio de ré até onde a ré da M5 termina e uma curva para o rumo 0.
M5_V_RETA = 15       # cm de ré no rumo 0 antes de descer (x~154 -> 139)
# 16h59: na reta de ré do rumo 27 ele passou 1,5 cm a NORDESTE da linha da ida
# (x=104,9 y=-5,5; a ida passa ali em y~-7) e a frente esquerda pegou na M5: o
# rumo foi empurrado para 44,6. Há espaço de sobra do outro lado (mesa), então
# os arcos descem mais: a reta de ré fica ~4 cm a sudoeste (2,5 além da linha
# da ida), com o fundo em x~114 y~-11,6.
M5_V_R = 25          # cm de raio dos dois arcos do desvio (ida: ~37)
M5_V_DESCE = -32     # rumo no fim do 1º arco (-21 -> -30). Ainda bate na M5
#                      -> -34 (cada 4 graus = ~1,7 cm mais longe); toca algo
#                      ao sul -> -26
#                      09/12 15h10: -32 (no simulador, 2 graus = 1,5 cm
#                      mais longe da M5, e não 0,85). A ré em diagonal foi
#                      empurrada 5,3 graus e a volta começou 1,9 cm a oeste;
#                      a reta do desvio passou em y=-7,8 (x~100) e pegou na
#                      M5. Nas voltas limpas ela passa em y de -8,6 a -12,7.
M5_V_LINHA = 14.9    # cm de ré na reta do desvio (rumo M5_DESVIO_RUMO), de
#                      x~103 y~-9 até x~90 y~-2
M5_V_R2 = 25         # cm de raio da curva que volta ao rumo 0 (fim: x~78 y~0,6)
M5_FINAL_S = 1.65    # s de ré em MAXIMO até a base (~74 cm). Parou antes da
#                      base -> aumente (0,1 s = 4,5 cm)
# 03/12 noite: esta saída passa a largar 3 cm mais ao sul (à direita do robô,
# lado da M1/M3/M2). A reta até a M5 sai no rumo -2 até recuperar os 3 cm
# (86 cm) e termina no rumo 0, no mesmo batente da mesa; os dois pontos do
# ir_para sobem igual na odometria. Os y deste bloco (M5_ENTRA_Y, M5_GANCHO_Y,
# alvos das linhas T) continuam na conta da largada antiga: no log, y + 3.
# A ré final chega à base ~3 cm ao norte do ponto de largada novo.
M5_SUL = 3.0         # cm da largada ao sul da antiga (0 = largada antiga)
# 03/12 noite (pedido da mesa): 3 cm a mais de frente na linha da M7 (M5_M7
# 22 -> 25; fim em x~166,5 y~-19,2). Para a volta passar no mesmo lugar, a ré
# em diagonal sobe o que a reta desceu (11,5 -> 15,1 cm; desde 07/12 é o
# ponto M5_VOLTA_X/Y) e o corredor
# encurta o que as duas andaram para oeste (51,5 -> 46,8).
# Ajuste (olhe a linha T do arco, a curva(3, 106): nos logs de 09/12 ela parava
# em x~182,5 y~2,6 e, com a linha 0,5 cm mais longe, deve parar em x~182,1
# y~2,9):
#   carroceria perto demais do braço  -> M5_GANCHO_X menor (1 cm afasta ~0,8);
#   peça mole só com a ponta no braço -> M5_GANCHO_X maior;
#   peça mole cai já depois da ponta A -> M5_GANCHO_Y maior;


def m5():
    andar(M5_VAIVEM, RAPIDO)
    andar(-M5_VAIVEM, RAPIDO)
    if M5_SUL:
        # Sobe M5_SUL no rumo -2 (1 cm de lado a cada 28,65 cm) e alinha em 0.
        # Os 2 graus entram num arco largo (raio 100, 3,5 cm), já andando:
        # parado, o giro de 2 graus antes da reta às vezes trava no atrito, e
        # aí a reta nem anda (07/12 15h15: fez a M5 inteira em x=15).
        sobe = M5_SUL * 28.65
        sem_cravar()                # o giro da M5 vem logo depois da reta
        curva(100, -2, RAPIDO, parar=False)
        andar_no_rumo(sobe - 3.5, -2, RAPIDO, parar=False)
        andar_no_rumo(M5_RETA - sobe, 0, RAPIDO)
    else:
        andar_no_rumo(M5_RETA, 0, RAPIDO)
    # Até travar (07/12 16h30): o giro para M5_MEIO empurra o bloco e às vezes
    # prendia (até 3 s no teto, e o andar seguinte nem andava). Agora, se o rumo
    # parar por M5_TRAVA_MS, ele segue dali; nunca passa de M5_MEIO.
    virar_ate_travar(M5_MEIO, NORMAL, M5_TRAVA_MS)
    cedo = min(rumo() - M5_TRAVA_RUMO, M5_TRAVA_MAX)
    if M5_TRAVA_CM and cedo > M5_TRAVA_FAIXA:
        x, y, r = posicao()
        definir_posicao(x, y + cedo * M5_TRAVA_CM)
        print("M5: travou %.1f graus antes, y +%.1f cm" % (cedo, cedo * M5_TRAVA_CM))
    andar(M5_AVANCO)
    andar(-M5_RE, vel=MAXIMO)
    # Desvio do bloco num movimento só: reta para sudeste e arco até a M2.
    virar_para(M5_DESVIO_RUMO)
    andar(M5_DESVIO, RAPIDO, parar=False)
    ir_para(M5_M2_X, M5_M2_Y + M5_SUL, RAPIDO, arco=True)
    ir_para(M5_M2_FIM_X, M5_M2_FIM_Y + M5_SUL)
    # O anexo2 gira ali, parado, antes do giro de volta (não pode girar
    # enquanto o robô vira; girar só na ré era tarde demais na mesa, 28/11).
    # Mesa, 28/11: por tempo não bastava (1 s; 1,6 s girou só 41 graus,
    # -1 -> 40, freado pela carga); até travar anti-horário era o lado errado.
    # Agora M5_ANEXO graus no sentido horário, velocidade e força máximas.
    anexo("anexo2", M5_ANEXO, vel=MAXIMO)
    # RELAMPAGO daqui até o fim da linha da M7, como em 08/12 e 09/12. Na
    # noite de 09/12 os dois giros antes da pista foram para o PRECISO (sem
    # robô) e na mesa ficaram piores: 1,45 e 1,53 s derrapando, 3 graus antes
    # do alvo (em RELAMPAGO: 1,0 a 1,2 s, a menos de 1 grau).
    modo_giro(RELAMPAGO)
    andar(-M5_M2_RE)
    ir_para(M5_ENTRA_X, M5_ENTRA_Y + M5_SUL)     # ponto fixo: não herda o erro da M5/M2
    andar_no_rumo(M5_PISTA / 2 + M5_ENTRA_MAIS, M5_PISTA_ENTRA_RUMO, parar=False)
    # 2ª metade, virando andando (sem giro parado): fecha para o trilho e abre
    # de novo para o rumo dele.
    andar_no_rumo(5, M5_FECHA_RUMO, parar=False)
    andar_no_rumo(M5_PISTA / 2 - 5, M5_PISTA_RUMO)
    # Ré pela pista até a entrada (reta: não arrasta o carrinho) e de lá ao
    # gancho, sem girar ao lado do trilho. O ponto antes do gancho é onde o
    # arco de raio M5_R_CHEGA (giro sem ré) termina no gancho.
    andar_no_rumo(-M5_PISTA / 2, M5_PISTA_RUMO, parar=False)
    andar_no_rumo(-M5_PISTA_VOLTA, M5_PISTA_VOLTA_RUMO)
    # Da entrada até perto do gancho num ARCO só (raio ~80 cm, sem giro parado:
    # sai no rumo da pista e chega no rumo ~-18). 0,72 e 0,04: o arco de
    # chegada vem nesse rumo e acaba em 24.
    ir_para(M5_GANCHO_X - 0.72 * M5_R_CHEGA,
            M5_GANCHO_Y + M5_SUL + 0.04 * M5_R_CHEGA, arco=True)
    virar_para(M5_CHEGA_RUMO, sem_re=True)
    # Entra na linha do braço e segue reto: a peça mole passa de A a B. O arco
    # PARA no rumo do braço: emendado, a reta saía no rumo em que o robô
    # estivesse na passagem (127 a 134 nos logs de 07/12).
    curva(M5_R_M7, M5_M7_RUMO - M5_CHEGA_RUMO)
    andar(M5_M7)
    if M5_M7_VOLTA:
        andar(-M5_M7_VOLTA)
    modo_giro()
    # Já longe da M7: um arco de ré só até o corredor, chegando no rumo 0
    # (ver M5_VOLTA_Y), e a ré até onde o desvio começa (ver M5_V_RETA).
    curva(min((posicao()[1] - M5_VOLTA_Y - M5_SUL) * 0.609, -8), -M5_M7_RUMO, M5_V_VEL)
    andar_no_rumo(M5_VOLTA_X - M5_V_RETA - posicao()[0], 0, RAPIDO, parar=False)
    curva(-M5_V_R, M5_V_DESCE, parar=False)
    curva(-M5_V_R, M5_DESVIO_RUMO - M5_V_DESCE, parar=False)
    andar_no_rumo(-M5_V_LINHA, M5_DESVIO_RUMO, parar=False)
    curva(-M5_V_R2, -M5_DESVIO_RUMO, parar=False)
    # Por tempo: a reta por cm terminava com um giro de 1 s para acertar o
    # rumo já dentro da base (a curva chega alguns graus fora).
    andar(segundos=-M5_FINAL_S, vel=MAXIMO)


# M9: 4 s em MAXIMO até o pátio e 0,9 s de ré. 09/12: saiu o esperar(1000) que
# havia entre os dois (a equipe confirmou que a pausa não é necessária; -1 s).
# Não terminou em cima do pátio -> ponha de volta um esperar(300) entre eles.
def m9():
    andar(segundos=4.33, vel=MAXIMO)
    andar(segundos=-0.88, vel=MAXIMO)


def m8_maker():
    """M8 Missão Maker — até 68 pts (DP-Middle p.17-19).

    7 pts por trabalhador TOCANDO a Área Industrial. O Dispositivo Maker
    detecta o trabalhador e libera o Bloco; depois de TOCAR o tapete, o robô
    pode levá-lo: Área Industrial 20 ou Área Escolar 40.
    """
    pass
    avisar_maker()
