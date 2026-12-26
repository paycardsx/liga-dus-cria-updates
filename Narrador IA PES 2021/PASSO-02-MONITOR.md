# Narrador IA para PES 2021 — Passo 2

## Implementação concluída

Foi criado um monitor independente para Windows que:

- aguarda o processo `PES2021.exe`;
- detecta quando o jogo abre;
- registra o identificador e o caminho do executável quando disponível;
- detecta quando o jogo fecha;
- grava eventos JSON por linha para os próximos componentes;
- encerra de forma segura por `Ctrl+C` ou automaticamente após o jogo fechar.

O monitor é somente leitura e não altera a memória nem os arquivos do PES 2021.

## Eventos produzidos

- `monitor_started`
- `game_opened`
- `game_closed`
- `monitor_stopped`

## Teste realizado

O teste automatizado compilou o projeto sem avisos ou erros e iniciou um executável simulado chamado `PES2021.exe`.

Resultado observado:

```text
monitor_started — Aguardando PES2021.exe
game_opened     — PES 2021 detectado
game_closed     — PES 2021 encerrado
```

Status: **APROVADO**.

## Próxima etapa

O Passo 3 será localizar e ler, inicialmente em uma partida offline real:

- tempo da partida;
- placar;
- período;
- estado de pausa;
- IDs das duas equipes.

