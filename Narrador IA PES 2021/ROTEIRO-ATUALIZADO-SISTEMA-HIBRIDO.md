# Roteiro atualizado — Narrador IA híbrido para PES 2021

Atualizado em 12 de agosto de 2026.

## Fontes do sistema híbrido

1. **Sider:** equipes, placar, período e relógio.
2. **Memória do PES:** futuramente, coordenadas da bola e jogadores, posse e último toque.
3. **Visão computacional:** bola, cursor, trajetória e região do campo.
4. **HUD/OCR:** nome nos cantos, cartão do gol e substituições.

Cada observação recebe uma confiança. Um fato é confirmado quando uma fonte muito confiável o
informa ou quando duas fontes independentes concordam. Em caso de dúvida, o narrador não inventa.

## Situação atual

- **Passos 1, 3, 4 e 5:** concluídos.
- **Passo 2:** voz definitiva pendente; usaremos uma voz provisória primeiro.
- **Passo 6:** em andamento e dividido em 6A até 6E.
- **Passos 7 a 16:** pendentes.

### Passo 6A — Dados básicos pelo Sider — CONCLUÍDO

- IDs das equipes, placar, período e relógio;
- validação em Brasil x França.

### Passo 6B — Nomes e cartões na tela — PROTÓTIPO CONCLUÍDO

- nome do jogador nos cantos;
- cartão após o gol;
- testes com Vinícius Júnior, Danilo e Matheus Cunha;
- assistência de Endrick para Vinícius registrada como caso validado.

### Passo 6C — Bola por visão — PRIMEIRO MODELO CONCLUÍDO

- 108 quadros auditados;
- 81 com bola e 27 sem bola;
- 87 imagens de treino e 21 de validação;
- melhor modelo salvo no ciclo 52;
- precisão: 71,69%;
- cobertura: 76,47%;
- mAP50: 82,61%.

O modelo ainda será validado numa partida inédita.

### Passo 6D — Dados diretamente na memória — PRÓXIMO PASSO

Em uma partida offline, procurar e documentar:

1. coordenadas X, Y e Z da bola;
2. ID e coordenadas do jogador controlado;
3. ID do jogador com a posse;
4. último jogador que tocou na bola;
5. coordenadas dos jogadores;
6. indicadores de replay, pausa e bola fora.

Se os endereços mudarem ao reiniciar o PES, criaremos assinaturas estáveis. A leitura será somente
de consulta: o narrador não escreverá nem alterará a memória do jogo.

### Passo 6E — Fundir memória, visão, HUD e Sider — PENDENTE

- executar as fontes simultaneamente;
- sincronizar os relógios;
- combinar observações pela confiança;
- manter o histórico dos últimos toques;
- comparar memória e visão da bola;
- produzir posse, passe, cruzamento, chute, gol e assistência confirmados.

## Passos 7 a 16

### Passo 7 — Banco de jogadores e pronúncias

Relacionar IDs, nomes narrados, pronúncias, equipes e patch de origem.

### Passo 8 — Detector de eventos

Transformar os fatos confirmados em passe, lançamento, cruzamento, chute, defesa, gol, falta,
cartão e substituição.

### Passo 9 — Filtros contra eventos falsos

Bloquear duplicações, replay, menus, pausa, bola fora e frases atrasadas.

### Passo 10 — Frases locais de baixa latência

Criar frases imediatas, variadas e priorizadas para jogadas rápidas.

### Passo 11 — Contexto da partida e competição

Guardar gols, assistências, cartões, estatísticas, rodada, fase e classificação quando disponíveis.

### Passo 12 — Comentários produzidos por IA

Usar IA para pré-jogo, intervalo, análises e resumo, sempre a partir de fatos estruturados.

### Passo 13 — Voz em tempo real

Integrar uma voz autorizada, streaming, fila curta, cancelamento e prioridades.

### Passo 14 — Emoção e áudio instantâneo

Pré-carregar chamadas importantes, normalizar o volume e controlar o som da torcida.

### Passo 15 — Integração ao Liga Dus Cria

Adicionar ativação, voz, volume, emoção e início/encerramento automáticos para cada patch e save.

### Passo 16 — Testes e instalador

Testar partidas completas, patches, competições, prorrogação, pênaltis, replays, menus e modo sem
internet; depois empacotar e distribuir.

## Onde estamos

Estamos no **Passo 6**, com o **6C concluído**. O próximo é o **6D: descobrir a posição da bola e
os IDs de posse diretamente na memória do PES**. Depois, no 6E, uniremos memória, detector visual,
HUD e Sider.
