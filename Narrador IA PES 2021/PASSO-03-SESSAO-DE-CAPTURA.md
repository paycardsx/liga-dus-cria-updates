# Narrador IA para PES 2021 — Passo 3

## Objetivo

Localizar, em uma partida offline real, os dados que representam:

- tempo da partida;
- período (primeiro tempo, segundo tempo, prorrogação);
- placar da casa e do visitante;
- estado de pausa;
- ID da equipe da casa;
- ID da equipe visitante.

## Estado do ambiente

- Monitor do `PES2021.exe`: pronto e aprovado.
- PES 2021 durante o diagnóstico: fechado.
- Ferramenta de varredura de memória: ainda não instalada.
- Nenhum endereço será inventado ou copiado de outra versão do jogo.

## Preparação da partida

1. Abrir o patch que será usado como referência inicial.
2. Entrar em uma partida amistosa offline.
3. Escolher duas equipes fáceis de identificar.
4. Deixar o placar em zero a zero.
5. Pausar a partida perto dos cinco minutos.
6. Manter o jogo aberto nessa tela.

## Sequência de captura

Serão feitas leituras somente de memória, nesta ordem:

1. Captura A: partida pausada, placar 0 × 0.
2. Captura B: partida rodando com alguns segundos a mais.
3. Captura C: partida novamente pausada.
4. Captura D: placar 1 × 0.
5. Captura E: placar 1 × 1 ou 2 × 0.
6. Captura F: intervalo.

Comparando as capturas, será possível eliminar valores que não acompanham o relógio, a pausa e o placar.

## Regras de segurança

- Trabalhar apenas em partida offline.
- Usar somente leitura de memória.
- Não congelar nem modificar valores.
- Não escrever no processo do PES.
- Fechar a ferramenta antes de jogar online.
- Registrar versão e hash do `PES2021.exe`, pois endereços podem mudar entre executáveis.

## Critério de conclusão

O Passo 3 será aprovado somente quando o programa mostrar, durante uma partida real:

```text
Casa: Brasil
Visitante: Alemanha
Período: primeiro tempo
Tempo: valor coerente com o relógio do jogo
Placar: 0 × 0
Pausa: sim/não
```

Os mesmos campos deverão continuar corretos depois de pausar, marcar um gol e começar o segundo tempo.

## Resultado da validação real

Teste realizado no patch Brasil Clássico, em Brasil contra França:

- Brasil identificado como mandante: ID `45`.
- França identificada como visitante: ID `8`.
- Placar inicial detectado: `0–0`.
- Primeiro tempo detectado: período `1`.
- Relógio inicial conferido no jogo e no módulo: `03:30`.
- Gol do Brasil detectado: transição para `1–0`.
- Segundo tempo detectado: período `2`.
- Relógio acompanhado continuamente de `50:06` até `51:03`.
- Durante a pausa, o relógio permaneceu estável; depois de retomar, voltou a avançar.

Exemplo real registrado pelo Sider:

```json
{"event":"match_snapshot","home_team_id":45,"away_team_id":8,"home_score":1,"away_score":0,"period":2,"clock_minutes":50,"clock_seconds":6,"added_minutes":null}
```

Status do Passo 3: **APROVADO**.

## Implementação escolhida

O projeto utilizará a API `match.stats()` e o contexto de equipes do Sider. A varredura manual da memória foi descartada porque a API existente entregou os dados necessários com precisão e menor risco.
