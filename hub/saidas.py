# Robô TBR 2026 — as saídas da partida
# ====================================
# Uma saída = o robô sai da base, faz o que você programar e (em geral) volta.
# Entre saídas, na base, dá para trocar anexo e reposicionar o robô.
#
# SAIDAS define o menu: o item 1 é o primeiro da lista, e assim por diante.
# Cada entrada é (nome, função) ou (nome, função, direção): a direção é o rumo
# da MESA em que a saída larga (graus, ex.: 90). Sem ela, vale o múltiplo de
# 90 mais perto (config.LARGADA_PASSO). Um 4º item, (nome, função, direção,
# esperado), liga a LARGADA CORRIGIDA nessa saída: é o que o giroscópio costuma
# ler na largada dela (o `tbr analisar` mostra). Solto a mais de
# config.LARGADA_CORRIGE graus disso, o robô gira sozinho até o rumo de costume
# antes de sair. Crie funções que chamem as missões na ordem que quiser, por
# exemplo:
#
#     def saida_norte():
#         m4_epis()
#         m8_maker()
#         voltar_base()
#
# Dentro de uma saída valem só para ela (o menu desfaz no fim):
#     modo_giro(RELAMPAGO)        giros mais rápidos (passa até ~0,5 grau)
#     usar_giroscopio(False)      rumo só pelas rodas
#
# Por enquanto há uma entrada por missão, só para o menu ter o que mostrar.

from tbr import *
from missoes import *


SAIDAS = (
    ("Coleta 1", coleta1),
    ("Coleta 2", coleta2),
    ("M3 M1 rampa", m4_m1_m3, None, 0),
    # Depois da M3 o giroscópio lê uns -4 graus nesta largada (08/12).
    ("M5 e M2", m5, None, -4),
    ("M5", m8_maker),
    ("M9", m9),
    ("M3 mede", m4_mede),
)
