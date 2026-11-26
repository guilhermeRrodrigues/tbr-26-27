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


def m4_e_m8():
    andar_no_rumo(37.70, 0, RAPIDO)
    virar_para(-40, LENTO, sem_re=True)
    andar_no_rumo(29, -40, RAPIDO)
    andar_no_rumo(28, -40)
    virar_para(0, sem_re=True)
    # Era andar_ate_travar(38), todo em LENTO (2,9 s; encostou a 37,4 cm).
    # Agora 28 cm em NORMAL emendados nos 10 cm finais em LENTO: a freada de
    # 300 para 150 mm/s gasta ~4 cm, e o encosto continua devagar se acontecer
    # depois dos ~32 cm. Encostou antes disso? Diminua o 28 e aumente o 10
    # (a soma fica 38).
    andar(25.5, parar=False)
    andar_no_rumo(10, 3)
    andar(-30, RAPIDO)
    voltar_base(de_re=True)

    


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

def m213():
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
