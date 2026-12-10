# Robô TBR 2026 Middle 2 — Final Nacional (11/12)

Robô SPIKE Prime com Pybricks 4.1.3, **novo, montado do zero** para a Final. Ele não é o modelo do Studio (`modelos3d/robo2/`, que fica fora do git). O CoopBot do regional está só na branch `coopbot`.

Linguagem v3: o giro e o rumo das retas são o controle **nativo** do DriveBase (com giroscópio, segurando a pose em HOLD), afinado por dois perfis, PRECISO e RELAMPAGO. Os rumos que vão ao firmware são graus inteiros. O plano está em `~/.claude/plans/estamos-na-etapa-nacional-abstract-fiddle.md`.

## Regras

1. **As missões são do usuário.** Não escreva resoluções das missões da mesa (passos, coordenadas, estratégia) em `hub/missoes.py` ou `hub/saidas.py`. O trabalho aqui é a linguagem, o menu, a calibração e as ferramentas.
2. **`hub/` roda no SPIKE e nunca é importado no PC.** O pacote `pybricks` está na `.venv`, então importar um arquivo de hub *executa* o programa. Não há `__init__.py` ali, e o PC lê `config.py` com `ast` (`ferramentas/hubconfig.py`). A única exceção é o gêmeo digital `ferramentas/simgiro/`, que *executa* `config.py`, `calibracao.py` e `tbr.py` com um Pybricks falso em `sys.modules` e restaura tudo no fim.
3. **Dialeto do hub:**
   - formatação com `%`, sem f-strings e sem anotações de tipo;
   - `ustruct`/`umath` em vez de `struct`/`math`.
   - O `tbr verificar` checa isso, porque o mpy-cross aceita f-string.
4. **Mudou a API de `hub/tbr.py`? Atualize `ferramentas/tbr_falso.py`**, com os mesmos nomes e parâmetros. O `testes/teste_api.py` falha se divergirem.
5. **Use `db.reset(distance=, angle=)`, nunca `hub.imu.reset_heading()`.** Com `use_gyro`, este levanta `OSError` desde o Pybricks 3.6.
6. Portas, sentidos, geometria, velocidades e tetos vivem só em `hub/config.py`. Os anexos são declarados lá (`ANEXOS`) e chamados pelo nome.
7. **O firmware trunca para inteiro** os argumentos de `turn`, `straight`, `curve`, `reset`, `settings`, `pid` e das tolerâncias. A linguagem arredonda antes. O gêmeo (`pybricks_falso.py`) trunca igual ao firmware.
8. Testes são `teste_*.py`, rodados com `.venv/bin/pytest`.
9. **Commits constantes.** Commite cada mudança coesa assim que ela passar nos testes (uma feature, um ajuste de saída, uma rodada de calibração), sem acumular dias de trabalho num commit só. Commite também antes de começar uma otimização ou refatoração grande, para poder voltar. Mensagens curtas em português, com o `Co-Authored-By` exigido.

## Mapa

| Caminho | Papel |
|---|---|
| `hub/tbr.py` | A linguagem v3 (movimento nativo, `andar(segundos=)` por tempo, perfis, posição, anexos por nome, telemetria `@`, vigia de desvio: `desvios()` e `exigir_rota()`, vigia de derrapagem, só nos giros parados: `config.DERRAPA`) |
| `hub/main.py` | Menu robusto: saídas (um toque: larga ao apertar, sem bipe) + N (nova partida) + rotinas P G R B A D T Z K S (segurar o central `MENU_SEGURAR_MS`); um erro numa saída, inclusive na largada, volta ao menu; anexos seguram (hold) entre saídas; largada corrigida nas saídas com leitura esperada (4º item de `SAIDAS`, `LARGADA_CORRIGE`) |
| `hub/rotinas_cal.py` / `hub/calibracao.py` | Calibração e storage v3 (MAGIC 0xCB, blocos com crc8: geom, cor reservado, preciso, relampago). A v3 invalida a calibração do CoopBot: no robô novo, refaça P, G, R, B e K |
| `hub/missoes.py` / `hub/saidas.py` | Código do usuário (hoje, esqueleto vazio) |
| `hub/maker.py` | Programa do 2º hub (Dispositivo Maker): espera `avisar_maker()` por BLE e solta o Bloco (motor da trava na porta B). `tbr rodar --maker` (os dois hubs) ou `--so-maker` |
| `ferramentas/cli.py` | `tbr verificar / gravar / rodar / simular / analisar`; `rodar` grava o console em `logs/` |
| `ferramentas/envio.py` | Envio BLE no próprio processo (uma varredura, sem recompilar, ⏱ por etapa) e build `--competicao` (troca `rotinas_cal` por um stub sem rotinas). Sem `--nome`, com mais de um hub à vista, `cli._varrer` pergunta qual é o robô |
| `ferramentas/analisar.py` | Tabelas dos logs (`@G @R @A @S @K @T @W`, o rastro `@C` da rotina T e o formato antigo), o orçamento da partida (robô e base contra os 120 s) e a largada contra o resultado de cada saída |
| `ferramentas/tbr_falso.py` / `simular.py` | Dublê e simulador |
| `ferramentas/simgiro/` | Gêmeo digital: `tbr.py` real + física + Monte Carlo (`python -m ferramentas.simgiro`) |
| `docs/giroscopio.md` | Giro fino, largada, chaves de volta e protocolo de mesa |
| `modelos3d/gabarito/` | Gabarito de largada em L |

## Hardware

O robô novo está em montagem, e o `hub/config.py` já descreve ele:

- 2 motores grandes, rodas de 60 mm e bitola estimada de ~112 mm;
- rodas em B (direita) e F (esquerda, invertida);
- sem sensor de cor (removido da linguagem em 28/11 para liberar espaço; C e D livres);
- anexos `anexo1` em A e `anexo2` em E.

Trocou o hardware? Mude só o `config.py` e rode as rotinas P, G, R, B (e K).

- O `heading_correction` persiste no hub via `imu.settings` e não fica no storage.
- A calibração 3D do IMU (`import _imu_calibrate`) é feita uma vez por hub e por firmware.
