# Comandos do PES 2021 usados pelo Narrador IA

O catálogo estruturado fica em `config/pes2021-command-catalog.json`.

## Cobertura

- movimento, corrida, troca de cursor e supercancelamento;
- passe rasteiro, enfiada, cobertura, lançamento, cruzamentos e tabelas;
- chute normal, colocado, cobertura, manual, de primeira e cabeceio;
- condução, controle próximo, arrancada e parada rápida;
- fintas de corpo, pedaladas, duplo toque, elástico, roleta, puxada e cortes;
- pressão, desarme em pé, carrinho, contenção e pressão do companheiro;
- controle e saídas do goleiro;
- faltas, escanteios, laterais e pênaltis;
- mentalidade, instruções avançadas, impedimento e substituição rápida.

## Regra de segurança

Um botão informa apenas a intenção. O narrador confirma a ação com a memória da bola, jogador com
posse, trajetória, HUD e placar. Um botão de chute cancelado, por exemplo, não será narrado como
finalização.

## Mapeamento

O catálogo usa o padrão PlayStation Tipo 1 e inclui equivalentes Xbox. A configuração real do
usuário será calibrada automaticamente pelo monitor de controle. Isso é necessário porque o PES
permite configuração regular, alternativa e personalizada.

## Limite dos dribles

A execução exata de algumas fintas depende da direção em que o jogador está olhando, da combinação
entre os dois analógicos e das habilidades daquele jogador. Por isso, o detector registra a sequência
bruta dos analógicos e classifica o drible somente depois de observar a mudança da bola e do corpo.
