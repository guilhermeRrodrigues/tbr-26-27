# Linguagem de missões do robô TBR 2026 (Middle 2)

Tudo vem de `from tbr import *` (arquivo `hub/tbr.py`). Unidades: **cm**, **graus**, **ms**.

## Referencial

- **Origem:** centro do eixo das rodas na posição de partida da saída. O menu zera a posição ao iniciar cada saída. O rumo também é zerado, mas com `LARGADA_COMPENSADA` ele começa no quanto o robô foi solto torto, e o 1º movimento corrige (ver *Largada* e `docs/giroscopio.md`).
- **Rumo 0:** para onde o robô apontava ao sair, ou seja, leste, saindo da base. **Positivo = horário (direita)**: 90 = sul, -90 = norte, 180 = oeste.
- **x:** cresce para a frente (leste); **y** cresce para a esquerda (norte).
- **O rumo é absoluto.** `girar(90); girar(90)` deixa o robô exatamente em 180, porque o erro de um giro não passa para o próximo.

## Retorno

Os movimentos devolvem `True` (terminou) ou `False` (travou ou estourou o tempo). Nas retas e curvas, "travou" também é **andar sem sair do lugar**: menos de `PROGRESSO_MIN_MM` (1 cm) em `STALL_ABORTA_MS` (0,7 s), como quando o robô empurra algo encostado que cede um pouco e as rodas não chegam a parar. Ninguém é obrigado a olhar o retorno, mas dá para reagir:

```python
if not andar(40):
    voltar_base()
    return
```

O **botão central durante uma saída** aborta tudo e volta ao menu. A saída larga no instante em que o central é **apertado** (sem esperar soltar e sem bipe): o toque que largou não aborta, só um novo toque depois de o botão ser solto.

## Movimento

| Comando | O que faz |
|---|---|
| `andar(cm, vel=NORMAL, parar=True)` | Reta no rumo **desejado** (o do último giro), pelo giroscópio. Com `ANDAR_NO_RUMO` é um `andar_no_rumo(cm, rumo desejado)`. Valor negativo anda de ré. `parar=False` emenda no próximo movimento sem frear: a reta termina ao passar da distância, mesmo com o rumo ainda corrigindo (o `done()` do firmware esperaria o rumo a 1° e o robô seguiria sem frear). |
| `andar(segundos=s, vel=NORMAL, parar=True)` | Anda por **tempo**, sem distância: gira as rodas `s` segundos na velocidade `vel`, no rumo desejado (`segundos` negativo = de ré). Não aborta se encostar, então serve para alinhar na parede (`andar(segundos=-1, vel=LENTO)`). Use `cm` ou `segundos`, nunca os dois. Telemetria `@R` com tipo `tempo`. |
| `vel=MAXIMO` | Velocidade e força máximas. Em `andar`/`andar_no_rumo` é a `VEL_FORCA` do `config.py`. Num anexo, `anexo(qual, graus, MAXIMO)` (e `anexo_ir_para`, `anexo_cm`) vai na velocidade máxima do motor com 100% de torque; `anexo(qual, segundos=s, vel=MAXIMO)` liga o motor a 100% de potência pelo tempo pedido. |
| `andar_no_rumo(cm, rumo, vel=NORMAL, parar=True)` | Reta no rumo **absoluto** `rumo`, corrigindo a direção o tempo todo: se sair do rumo no caminho, guina de volta andando. Se começar mais de 8° torto (`RUMO_VIRAR_ANTES`), vira no lugar antes. Negativo anda de ré, com a frente no `rumo`. |
| `girar(graus, vel=NORMAL)` | Giro no lugar, relativo ao rumo desejado. |
| `virar_para(rumo, vel=NORMAL)` | Gira até o rumo absoluto pelo caminho mais curto. Num giro de exatamente 180° o sentido depende do ruído: se importar, peça 179 ou -179. |
| `virar_para(rumo, vel=NORMAL, centro=True)` | Gira em torno do **centro do robô**, e não do meio do eixo das rodas. O robô anda `GIRO_CENTRO_CM` (no `config.py`, + = centro à frente do eixo), gira no lugar e volta o mesmo tanto no rumo novo, e o centro termina onde estava. A frente avança antes de girar: veja se cabe. Custa as duas retinhas (~0,5 s cada). Telemetria `@R` com tipo `centro`. Um número no lugar de `True` escolhe outro ponto em cm (`centro=8`, `centro=-3`). Com `GIRO_CENTRO_CM = 0` (não medido), gira no eixo e avisa. Se a ida encostar (parar a mais de `GIRO_CENTRO_TOL` do ponto) ou o giro falhar, para ali e devolve `False`. |
| `andar_ate_travar(max_cm, vel=LENTO, ms=250)` | Anda no rumo atual até encostar em algo (as rodas não avançam 3 mm em `ms` ms), no máximo `max_cm` (negativo = de ré). Corrige a direção andando. Devolve `True` se travou, `False` se chegou ao limite sem encostar; o log mostra `encostou em X cm` ou `AVISO: ... chegou a X cm sem encostar`. Roda que patina conta como avanço: encoste devagar. |
| `andar_com_forca(cm, rumo=None, forca=100, ms=1500)` | Reta com **toda a força dos dois motores**: `forca`% da tensão da bateria direto nas rodas (`dc`), sem rampa na saída e sem alvo de velocidade. Sem `rumo`, segue o rumo desejado. Corrige a direção tirando força só da roda de dentro. O fim é o de sempre, com rampa e parada no rumo. Negativo anda de ré. Se não andar 1 cm em `ms` ms, desiste, avisa e devolve `False`. Roda que patina conta como distância: depois dele, realinhe antes de confiar na posição. Se patinar na saída, baixe a `forca`. |
| `andar_com_forca(segundos=s, rumo=None, forca=100)` | Empurra por **tempo**: `s` segundos em `VEL_FORCA`/`ACEL_FORCA` com `forca`% do torque (`segundos` negativo = de ré). Não desiste se travar, empurra até o tempo acabar. Use `cm` ou `segundos`, nunca os dois. |
| `virar_para(rumo, vel=NORMAL, sem_re=True)` | Gira **sem nenhuma roda andar para trás**. No giro no lugar a roda de dentro recua (meia bitola por radiano: ~4,5 cm em 40°), o que solta um anexo ou uma peça que o robô só empurra. Com `sem_re=True` o giro vira um arco para a frente em torno da roda de dentro (raio = `BITOLA_MM`/2 + `GIRO_SEM_RE_FOLGA_MM`): a de dentro avança só a folga e a de fora faz o giro. O robô **avança**: para cair no mesmo caminho do giro no lugar, tire raio × tan(giro/2) da reta de antes e da de depois (2,5 cm de cada em 40°, 7 cm em 90°). Veja se a frente cabe. Telemetria `@G`, como um giro. Não combina com `centro=` (que volta de ré): dá erro. |
| `virar_ate_travar(rumo, vel=LENTO, ms=250)` | Como `virar_para`, mas para se o giro travar (o rumo não muda 1° em `ms` ms). O rumo onde parou vira o rumo desejado. Devolve `True` se travou. Aceita `centro=True` como o `virar_para`: anda `GIRO_CENTRO_CM`, gira até travar e volta o mesmo tanto no rumo onde parou. |
| `sacudir(ms, cm=1, graus=6)` | Sacode por `ms` milissegundos: vai e volta `cm` para a frente e para trás e vira `graus` para cada lado, em torno do ponto e do rumo onde começou, e no fim volta para eles. Para assentar uma peça, soltar um anexo enroscado ou encaixar algo. `cm=0` só vira; `graus=0` só vai e volta. |
| `curva(raio_cm, graus, vel=NORMAL, parar=True)` | Arco; o rumo muda `graus` (+ = direita). `parar=False` emenda no próximo movimento sem frear: `andar`/`curva`/`andar` com `parar=False` viram um caminho contínuo. Parada, alinha o rumo antes de sair; emendada (o robô ainda andando), não: entra na curva na hora, e o erro que sobrar a reta seguinte corrige andando. Uma curva emendada acaba quando o **rumo** chega (ou a distância, o que vier antes); a curva seguinte gira o que falta até o rumo final medido, e o último movimento da emenda (`parar=True`) termina com um giro curto que crava o rumo. |
| `ir_para(x, y, vel=NORMAL, de_re=False, arco=False)` | Vira e anda até o ponto, usando a posição estimada. Com `arco=True` vai num **arco só**, sem girar parado: o arco sai no rumo em que o robô está e passa pelo ponto (de ré com `de_re=True`). Chega no ponto, mas no rumo que o arco der. |
| `voltar_base(vel=RAPIDO, de_re=False, arco=False)` | `ir_para(0, 0)`. |
| `parar_tudo(segurar_anexos=False)` | Para a tração e os anexos (rodas soltas). Com `segurar_anexos=True`, os anexos seguram onde estão: é o que o menu faz no fim de cada saída. |
| `modo_giro(perfil=PRECISO)` | Perfil dos giros daqui em diante: `PRECISO` (padrão) ou `RELAMPAGO` (mais rápido, aceita um pouco mais de erro). Vale até o fim da saída: o menu volta ao `PRECISO`. Um giro só também escolhe o perfil: `virar_para(90, RELAMPAGO)`. |
| `usar_giroscopio(ligado=True)` | `usar_giroscopio(False)` tira o giroscópio do rumo daqui em diante: retas, giros e posição passam a vir só das rodas. Vale até o fim da saída (o menu religa sozinho) ou até `usar_giroscopio(True)`; ao religar, o rumo volta a ser o do giroscópio e a referência da mesa continua valendo. |

Velocidades (ajustáveis no `config.py`):

| | reta (mm/s) | giro (graus/s) |
|---|---|---|
| `LENTO` | 150 | 90 |
| `NORMAL` | 300 | 180 |
| `RAPIDO` | 450 | 300 |

No giro, também vale um número em graus/s: `virar_para(-180, 60)`. Giro mais lento é mais preciso, principalmente carregando objetos.

Quando um giro termina (`POUSO_*` no `config.py`):

- **Assentou:** a até 1° do alvo (`POUSO_TOL`), parado. O robô continua segurando o rumo, e a reta seguinte corrige o resto andando.
- **Giro curto:** até 3° (`GIRO_SEM_ESPERA`), por exemplo o rumo que sobra no fim de uma curva. O firmware recebe o alvo e segura, e o comando segue assim que a trajetória chega lá (~0,1 s), sem esperar o robô assentar: parado, o HOLD não vence esse atrito, e a reta seguinte corrige andando. O giro que **crava** o rumo no fim de uma emenda que passou por curva usa esse caminho com resíduo de até 12°: encostado numa missão o robô não gira, e esperar ali dava "travado" (M3 na M8, 09/12).
- **Parou perto sem assentar:** a até 4° (`POUSO_PERTO`), por atrito. O giro segue depois de 0,15 s, com um aviso `@W` do resíduo.
- **Caçando perto do alvo:** se ainda oscila a até 4° depois do tempo teórico + 0,8 s, o giro segue segurando o rumo, com o aviso `giro oscilando a X grau do alvo`. Antes, ele ia até o teto, que leva 3 s ou mais.
- **Passou do alvo e parou:** além de 4° **depois** do alvo (até `POUSO_PASSOU_MAX`, 6°), sem andar 0,2° em 0,8 s. Não é encosto, porque o caminho de volta é o que ele acabou de girar: é o HOLD que não vence o atrito. O giro segue **segurando** o rumo, avisa `giro passou X grau do alvo e parou (atrito)` e devolve `True`, e a reta seguinte corrige andando.
- **Preso:** além de 4° **antes** do alvo, sem andar 0,2° em 0,8 s (`POUSO_LONGE_*`), ou seja, encostado em algo. O giro desiste, solta as rodas, avisa `giro para X: travado` e devolve `False`. Antes ele esperava o teto inteiro, 3 s ou mais.
- **Movimento depois de um giro que falhou:** `andar`, `andar_ate_travar`, `curva` e os outros primeiro voltam ao rumo desejado. Se esse giro também falha, o movimento **não anda**, avisa `andar NAO andou: o giro antes dele falhou` e devolve `False`.

## Desvio de rota

O retorno diz se um passo **falhou**. A vigia de desvio pega também o passo que terminou "ok" mas fora da rota, que é como uma batida costuma aparecer. Ela confere cada movimento **uma vez, no fim**, e conta um sinal quando:

| Sinal | Limiar (`config.py`) |
|---|---|
| O movimento travou, bateu, estourou o tempo ou girou ao contrário (menos `andar_ate_travar` e `virar_ate_travar`, em que encostar é o esperado, e `andar(segundos=)`) | nenhum |
| Uma reta com `parar=False`, no mesmo rumo, terminou com o rumo empurrado | `DESVIO_RUMO` (10°) |
| Uma reta que para terminou "ok" antes do fim (encostou devagar) | o maior entre `DESVIO_CM` (1,5 cm) e `DESVIO_PCT` (5%) do pedido |

Cada sinal sai no log como `@W,desvio ...`, e o `@S,fim` da saída traz o total. **Sozinha, a vigia não muda nenhum movimento.** A saída decide o que fazer:

| Função | O que faz |
|---|---|
| `desvios()` | Quantos sinais desde a largada. Uma batida pode dar mais de um, então compare antes e depois de um trecho. |
| `exigir_rota(ligado=True)` | Ligado, o próximo sinal **para o robô** e levanta `Desvio`. Vale até o fim da saída. |

```python
n = desvios()
andar_no_rumo(27, -40, LENTO, parar=False)
if desvios() != n:          # bateu no caminho: não segue para a próxima missão
    ...
```

```python
exigir_rota()
try:
    ...                     # o trecho que não pode seguir torto
except Desvio:
    exigir_rota(False)
    virar_para(...)         # a volta que você escolher
```

- **Sem `try`**, um `Desvio` acaba a saída ali: o robô para, os anexos seguram, a luz fica vermelha e o menu **não avança** (aparece `DESVIO na saida N` no console).
- **Depois de capturar**, comece por um movimento de rumo absoluto (`virar_para`, `andar_no_rumo`): as rodas estão soltas, e a posição da odometria vale só até a batida.
- **O simulador não testa esse ramo.** No `tbr simular` o robô nunca desvia (`desvios()` é sempre 0), então o que você escrever para o desvio só roda na mesa. Confira com cuidado.
- **Curvas com `parar=False` e retas logo depois delas** não entram na conta do rumo: o rumo de chegada varia até uns 19° numa rodada boa.
- `DESVIO_VIGIA = False` desliga tudo.

## Derrapagem

Nos giros parados comuns, a linguagem compara a cada 150 ms quanto as **rodas** viraram o rumo (encoders) com quanto o **robô** virou (giroscópio). Rodas virando e o robô menos de 40% disso, ainda a mais de 15 graus do rumo final, é derrapagem. Aí ela:

1. solta as rodas até pararem de patinar (no máximo 0,25 s);
2. reemite só o que falta do giro, com a velocidade a 70% e a aceleração do giro a 49%, e com os ganhos do PRECISO;
3. se derrapar de novo, reduz mais uma vez (49% e 24%). A tentativa seguinte vai até o fim sem vigia, como era antes.

No log sai `@W,derrapou a <graus que faltam> do rumo: segue a <%>`, e o `tbr analisar` conta na tabela de avisos. O `@G` ou `@R` do comando continua uma linha só, com o tempo somado.

- **Sem derrapagem, nenhum movimento muda.** Os números ficam em `config.DERRAPA`; o primeiro em 0 desliga a vigia.
- **O que ela não vê:** as duas rodas patinando igual numa reta (o rumo não muda), o robô travado com as rodas paradas (continua "travado" ou "encostou"), o `virar_ate_travar`, o giro `sem_re=True`, a mudança de rumo de uma reta emendada e o `curva`. No `curva` ela existiu por um dia (09/12) e saiu: soltar as rodas com o robô andando o faz seguir reto, e o arco acabava mais longe e mais torto. Arco que derrapa se resolve na saída, com `vel` menor ou raio maior.
- **A posição estimada piora numa derrapagem:** a roda que patina conta distância que o robô não andou. Depois de um `@W,derrapou`, confie no rumo e desconfie do x, y.
- É um remendo. Derrapagem se resolve no robô: pneu limpo, peso nas rodas, apoio que não arrasta.

## Sem sensor de cor

O sensor de cor saiu da linguagem para liberar espaço no hub (28/11): não há `ate_linha`, `seguir_linha`, `reflexao`, `cor` nem a rotina C. O código antigo está no git, antes do commit que o removeu. Para corrigir o rumo, use o gabarito na largada ou um `andar_ate_travar` numa parede.

## Posição

| Comando | O que faz |
|---|---|
| `posicao()` | `(x, y, rumo)` estimados. |
| `rumo()` | Rumo medido pelo giroscópio. |
| `odometro()` | Centímetros que as rodas já andaram (ré desconta). A diferença entre duas leituras diz quanto um movimento andou. |
| `definir_posicao(x, y)` | Corrige a estimativa (ex.: depois de alinhar numa linha de posição conhecida). |
| `zerar_posicao()` / `zerar_rumo()` | Volta a posição para (0, 0) / zera o rumo e a posição (o rumo da mesa continua valendo). |

A posição é odometria (encoders + giroscópio): o erro cresce com a distância. Corrija a posição com `definir_posicao` sempre que o robô estiver num ponto conhecido.

### Largada e rumo da mesa

O giroscópio lembra para onde o robô aponta **na mesa** entre uma saída e outra. A 1ª largada da partida (ou a rotina Z do menu) fixa essa referência, de preferência com o gabarito.

| Comando | O que faz |
|---|---|
| `largar(nominal=None, esperado=None)` | O menu chama ao apertar: zera a posição e o rumo começa em 0 na direção `nominal` da saída (padrão: o múltiplo de 90° mais perto). No gabarito (o padrão), a largada confia na colocação e renova a referência. Com `esperado`, corrige a largada torta (abaixo). Devolve `True` se renovou a referência. |
| `rumo_mesa()` | Rumo na mesa (0 = direção da referência), ou `None` sem referência. |
| `desvio_largada(nominal=None)` | `(desvio, nominal)` que o `largar()` usaria agora, ou `None`. É o que a luz de mira mostra. |
| `definir_mesa(nominal=0)` | O robô, parado, aponta exatamente para `nominal` na mesa: vira a referência. |

No menu, numa saída, a luz é a **mira**: no gabarito, verde = o giroscópio vê o robô a até 2° (`LARGADA_MIRA_PERTO`) da direção da saída e parado; amarela = até 8° (`LARGADA_MAX_DESVIO`); vermelha = mais. Uma saída em diagonal declara a direção com um 3º item: `("M9", m9_patio, 45)`.

### Largada corrigida

O giroscópio sabe, antes de o robô sair, se ele foi solto torto. Uma saída liga a correção com um **4º item** em `saidas.SAIDAS`, a leitura que o giroscópio costuma dar na largada dela:

```python
("M3 M1 rampa", m4_m1_m3, None, 0),
("M5 e M2", m5, None, -4),      # depois da M3 a leitura de costume é -4
```

| Leitura na largada | O que o robô faz | Luz antes de apertar |
|---|---|---|
| A até `LARGADA_CORRIGE` (2°) do esperado | Larga como sempre: nada muda | verde |
| Mais longe, até `LARGADA_MAX_DESVIO` (8°) | **Gira no lugar** até o rumo de costume e só então começa a saída. No log: `... CORRIGE +6` e um passo `virar_para(0)` | amarela |
| Mais longe ainda | Não corrige e avisa (`AVISO: largada ... sem compensar`) | vermelha: reassente o robô |

- **Corrige o rumo, não a posição.** O robô gira em torno do eixo das rodas: se ele foi solto torto e também deslocado, sobra o deslocamento (1 a 2 cm numa largada 6° torta).
- **O esperado é uma medida, não um chute.** A seção "Largada × resultado" do `tbr analisar` mostra a leitura de costume de cada saída e a faixa em que ela completou. O −4 da M5 vem das partidas de 08/12, em que ela largou depois da M3.
- **Relargar a mesma saída** (largou, abortou, largou de novo): a conta passa a ser contra a própria colocação anterior, com esperado 0.
- **A leitura inclui a deriva do giroscópio** no manuseio. Por isso só as saídas em que largar fora da faixa já é falha (M3 e M5) têm o 4º item, e dentro da faixa a largada não muda.
- `LARGADA_CORRIGE = 0` no `config.py` desliga a correção em todas as saídas.

## Anexos (pelo nome: `anexo1` = porta C, `anexo2` = porta D, `anexo3` = porta A)

Os anexos são declarados em `ANEXOS` no `config.py` e chamados **pelo nome**: `anexo("anexo1", 90)`. O nome errado (ou porta vazia) dá erro claro. O menu zera os anexos no início de cada saída e, no fim, os deixa **segurando** onde estão (um braço erguido não cai). Depois de um erro, ficam soltos.

| Comando | O que faz |
|---|---|
| `anexo(qual, graus, vel=VEL_ANEXO, esperar=True, forca=100)` | Gira `graus` relativos ao ângulo **medido agora** (negativo = ao contrário). `esperar=False` devolve na hora, e o anexo se mexe enquanto o robô anda. Parado antes do alvo por 0,25 s (`ANEXO_PRESO_MS`), o movimento acaba: a até 5 graus do alvo (`ANEXO_PERTO`) conta como chegou, e mais longe devolve `False`, com o aviso `anexo X travado em N graus`. |
| `anexo(qual, segundos=s, vel=VEL_ANEXO, esperar=True, forca=100, ate_travar=False)` | Gira por **tempo**: `vel` graus/s durante `s` segundos (`segundos` negativo = ao contrário) e no fim segura. Não para se travar, então serve para apertar contra o batente. `forca` = % do torque. Use `graus` ou `segundos`, nunca os dois. Com `ate_travar=True` o tempo vira **teto**: se o anexo bater no fim de curso antes, o movimento acaba ali e segura (o `@A` do log mostra quanto levou). |
| `anexo_ir_para(qual, angulo, vel=VEL_ANEXO, esperar=True)` | Vai ao ângulo absoluto (0 = onde foi zerado, no início da saída). |
| `anexo_cm(qual, cm, vel=VEL_ANEXO, forca=100, esperar=True)` | Só para anexo **linear** (tipo `"linear"` em `ANEXOS`, com `graus_por_cm` e `curso_cm`): vai à posição absoluta `cm`. `forca` é o % do torque, que vale também para segurar depois. |
| `anexo_ate_travar(qual, sentido=HORARIO, forca=50, teto_ms=ANEXO_TETO_MS, esperar=True)` | Empurra com `forca`% até travar (garra fechando, fim de curso) e segura. |
| `anexo_recolher(qual, sentido=HORARIO, forca=30, teto_ms=ANEXO_RECOLHER_TETO_MS, esperar=True)` | Leva o anexo até o batente (`sentido` = lado do batente) e faz dali o ângulo 0. Use depois de forçar o braço: engrenagem que pula dente faz o motor girar sem o braço, e o 0 antigo fica errado. Se o batente aparecer a mais de `ANEXO_RECOLHER_AVISO` (30°) do 0, o log avisa. |
| `angulo_anexo(qual)` | Ângulo atual (graus de motor, 0 = onde foi zerado). |
| `esperar_anexos(teto_ms=5000)` | Espera os anexos lançados com `esperar=False`. Devolve `False` se algum travou ou estourou o tempo. |
| `soltar_anexo(qual)` | Solta o anexo na hora e o deixa solto depois da saída (o menu não o segura), para a equipe ajeitá-lo à mão. A próxima saída o segura onde ele estiver. Troca o `parar_tudo()` + `esperar(2500)` no fim de uma saída. |
| `zerar_anexos()` | A posição atual de todos vira o 0 (o menu chama no início de cada saída). |

- `sentido` é `HORARIO` ou `ANTI_HORARIO`.
- "Travou" é a velocidade abaixo de `ANEXO_PARADO_VEL` por `ANEXO_PARADO_MS`, depois dos primeiros `ANEXO_ARRANQUE_MS` (todos no `config.py`).

### Anexo enquanto o robô se mexe

Todo comando de anexo aceita `esperar=False`: devolve na hora e o anexo se mexe **junto** com o próximo comando (andar, girar, curva, sacudir, esperar...). Ele continua vigiado: se travar ou estourar o tempo, para e segura sozinho, sem parar o robô.

```python
anexo("anexo1", -90, esperar=False)   # baixa o braço...
andar(30)                             # ...enquanto anda
anexo_ate_travar("anexo2", HORARIO, esperar=False)
sacudir(1500)                         # fecha a garra sacudindo
esperar_anexos()                      # garante que os dois terminaram
```

Vários anexos podem estar em movimento ao mesmo tempo. Um novo comando no mesmo anexo substitui o anterior.

## Hub

| Comando | O que faz |
|---|---|
| `esperar(ms)` | Pausa que continua respondendo ao abortar. |
| `esperar()` | Gatilho: segura a saída até um novo toque no central, que aqui continua em vez de abortar (quem encerra é o botão Bluetooth). |
| `esperar_botao()` | Espera ◀ ou ▶ (o central aborta). |
| `bipe(freq=600, ms=100)` · `mostrar(valor)` · `luz(Color.GREEN)` | Som, matriz e luz. |
| `tempo_partida()` · `tempo_restante()` | Cronômetro de 120 s, que começa na 1ª saída. |
| `iniciar_partida()` · `zerar_partida()` | O menu chama: o 1º na 1ª saída, o 2º no item **N** (nova partida). |
| `avisar_maker()` | Avisa o 2º hub (Dispositivo Maker) por broadcast BLE, no canal `MAKER_CANAL`, para soltar o Bloco. Segue na hora; o rádio continua anunciando até o programa acabar. |
| `hub`, `db` | Objetos do Pybricks (`PrimeHub`, `DriveBase`), para casos avançados. |

### Onde vai o tempo de uma saída

Com `CRONOMETRO = True` no `config.py`, cada comando imprime no terminal do `tbr rodar` quanto levou **no robô de verdade**:

```
T    812 ms  andar(77, 450)
T    164 ms  anexo_ir_para('anexo1', 0)
T   1640 ms  andar(24, 150)
```

Só o comando de fora aparece: um `ir_para()` vira uma linha só, mesmo chamando `virar_para()` e `andar()` por dentro. Os números são o que conta para otimizar, porque o `tbr simular` não sabe quanto tempo o robô passa corrigindo o rumo nem quanto um anexo demora para travar.

## Exemplo de saída

```python
# hub/saidas.py
def saida_exemplo():
    andar(30)
    virar_para(90)
    anexo("anexo1", -90)
    voltar_base()

SAIDAS = (
    ("Exemplo", saida_exemplo),
)
```
