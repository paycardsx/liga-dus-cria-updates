# Narrador IA para PES 2021

Programa auxiliar de narração em tempo real para o PES 2021, planejado para iniciar automaticamente pelo launcher Liga Dus Cria.

## Estado atual

- Passo 1: escopo do primeiro protótipo definido.
- Passo 2: monitor do processo PES 2021 implementado.
- Passo 3: equipes, placar, período e relógio validados em partida real.
- Próximo passo: identificar jogadores, bola e acontecimentos da partida.

Consulte `PASSO-01-ESCOPO.md` para os eventos, limites e critérios de aprovação.

## Executar o monitor

```powershell
dotnet run --project .\src\NarradorIA.Monitor\NarradorIA.Monitor.csproj -- --event-log .\eventos.jsonl
```

O monitor aguarda o `PES2021.exe`, registra `game_opened` quando o jogo abre e `game_closed` quando ele fecha. Use `Ctrl+C` para encerrar o monitor.

## Teste automatizado do Passo 2

```powershell
.\test-step-02.ps1
```

O teste utiliza um processo simulado chamado `PES2021.exe`; ele não abre nem modifica o jogo verdadeiro.
