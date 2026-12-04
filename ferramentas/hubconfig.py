"""Lê as constantes de hub/config.py SEM importá-lo.

O config.py é MicroPython (importa pybricks.parameters). Aqui ele é lido com
`ast`: só as atribuições de valor literal (números, strings, tuplas) viram
constantes. Nomes do Pybricks (Port.A, Direction.CLOCKWISE) viram o texto
deles, também dentro de tuplas: ("dir", Port.A) vira ("dir", "Port.A").
Assim o simulador e os testes usam exatamente os números que vão para o hub.
"""

import ast

from ferramentas import HUB


def _valor(no):
    try:
        return ast.literal_eval(no)
    except ValueError:
        pass
    if isinstance(no, (ast.Tuple, ast.List)):
        itens = tuple(_valor(e) for e in no.elts)
        return itens if isinstance(no, ast.Tuple) else list(itens)
    # Valor não literal (ex.: Port.D). Guarda a expressão como texto.
    return ast.unparse(no)


def constantes(caminho=HUB / "config.py"):
    """{NOME: valor} das atribuições literais de config.py (inclui `A, B = 1, 2`)."""
    arvore = ast.parse(caminho.read_text(encoding="utf-8"))
    saida = {}
    for no in arvore.body:
        if not isinstance(no, ast.Assign):
            continue
        valor = _valor(no.value)
        for alvo in no.targets:
            if isinstance(alvo, ast.Name):
                saida[alvo.id] = valor
            elif isinstance(alvo, ast.Tuple) and isinstance(valor, tuple):
                for nome, v in zip(alvo.elts, valor):
                    saida[nome.id] = v
    return saida
