# Narrador IA para PES 2021 — Passo 1

## Objetivo da primeira versão

Criar um protótipo que acompanhe uma partida offline do PES 2021, reconheça os acontecimentos essenciais e produza eventos estruturados para uma futura narração em português brasileiro.

Nesta primeira fase, o foco é a precisão da leitura da partida. A voz definitiva e os comentários elaborados por IA serão adicionados somente depois que os eventos estiverem confiáveis.

## Eventos obrigatórios do protótipo

1. PES 2021 aberto e fechado.
2. Partida iniciada, pausada, retomada e encerrada.
3. Identificação das duas equipes.
4. Tempo e período da partida.
5. Placar atualizado.
6. Jogador com a bola.
7. Passe e recebedor do passe.
8. Chute.
9. Defesa do goleiro.
10. Bola na trave.
11. Gol e autor do gol.
12. Falta.
13. Cartão amarelo ou vermelho.
14. Substituição.
15. Intervalo e fim da partida.

## Saída padronizada

Cada acontecimento será registrado neste formato:

```json
{
  "event": "goal",
  "match_time": "34:12",
  "team_id": 0,
  "team_name": "Brasil",
  "player_id": 0,
  "player_name": "Ronaldo",
  "score_home": 1,
  "score_away": 0,
  "importance": "critical"
}
```

Os valores ainda desconhecidos deverão ser representados por `null`, nunca inventados.

## Prioridade dos eventos

1. Gol e pênalti.
2. Chute, defesa e bola na trave.
3. Cartão e substituição.
4. Falta.
5. Passe e posse.
6. Comentários estatísticos.

Eventos mais importantes poderão interromper ou descartar falas menos importantes.

## O que não entra na primeira versão

- Clonagem da voz definitiva.
- Imitação de narradores conhecidos.
- Comentários históricos extensos.
- Reconhecimento somente pela imagem da tela.
- Narração de partidas online.
- Tradução para outros idiomas.
- Alteração da memória ou dos resultados do jogo.

## Compatibilidade planejada

- Patch 2026.
- Patch Lendas.
- Brasil Clássico.
- Lendas + Seleções 2026.

O detector trabalhará com IDs. Uma camada separada converterá os IDs em nomes conforme o patch escolhido no launcher.

## Metas de qualidade

- Nenhum gol duplicado.
- Nenhum evento novo durante replays.
- Placar e tempo sempre coerentes com o jogo.
- Reação inicial a chute ou gol em menos de um segundo.
- Nenhuma fala acumulada depois que a jogada perder relevância.
- Funcionamento durante uma partida completa sem travamento.

## Critério para concluir o Passo 1

O escopo estará aprovado quando esta lista de eventos for considerada suficiente para o primeiro protótipo. A próxima etapa será preparar o ambiente e criar o programa que detectará automaticamente a abertura e o fechamento do `PES2021.exe`.

