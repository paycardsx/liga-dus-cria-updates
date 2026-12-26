# Liga Dus Cria Launcher 7.3.19

Launcher local para organizar instalações autorizadas de jogos no Windows.

## Recursos desta versão

- biblioteca responsiva com pesquisa, filtro de instalados e paginação;
- catálogo visual com exatamente 100 jogos e uma única capa por jogo;
- detecção automática do PES 2021, Naruto Storm 4, Mortal Kombat 1,
  Spider-Man: Miles Morales e DRAGON BALL: Sparking! ZERO;
- abertura direta do Sparking Zero com o bootstrapper do Reloaded-II e os
  pacotes de voz já instalados;
- ocultação segura da janela de diagnóstico do Reloaded-II no console clássico
  e no Windows Terminal;
- preparação de até quatro controles em vagas XInput independentes;
- cores dos controles PlayStation por jogador: azul, vermelho, amarelo e verde;
- tela cheia sem bordas do PES 2021 reafirmada durante a inicialização;
- abertura estável do PES 2021 sem injeção automática de módulos incompatíveis
  do Sider;
- três cartões independentes para o PES 2021: patch 2026, Brasil Clássico e
  Lendas;
- seleção segura do Brasil Clássico com o Sider e o Memory Card exclusivos,
  preservando os seis times de 1970, 1994, 2002, 2006, 2010 e 2014;
- rostos efetivos do Lendas aplicados aos 132 jogadores pelo `PlayerX.bin`;
- escolha entre usar um save existente ou criar outro depois de selecionar
  qualquer patch, com uma pasta independente para cada save de cada patch;
- quarto patch independente Lendas + Seleções 2026, com as 110 seleções e
  2.486 jogadores atuais sobre a base completa do Lendas;
- uniformes dos seis Brasis remapeados para os novos IDs no save e no
  `UniColor.bin`;
- contagem dos controles físicos separada das saídas Xbox virtuais;
- atualização em segundo plano com manifesto HTTPS e validação SHA-256;
- configurações gravadas de forma atômica em `%LOCALAPPDATA%\Liga Dus Cria`.

O launcher não distribui os arquivos dos jogos. Cada jogo precisa estar
instalado legalmente no computador ou ser localizado manualmente.

## Catálogo e capas

As 100 capas ficam organizadas em `assets/covers`, sempre no formato PNG e no
tamanho 190 × 251. Os 95 jogos ainda não integrados ficam em
`library_catalog.json` com `locked: true`; eles aparecem como “Em breve” e não
contêm executável, instalador ou arquivo do jogo.

Para conferir novamente as capas oficiais cadastradas na Steam:

```powershell
python Launcher\tools\sync_library_covers.py --prune
```

A capa original do DRAGON BALL: Sparking! ZERO é preservada localmente pelo
sincronizador e nunca é substituída por esse comando.

## Desenvolvimento

Execute os testes a partir da raiz do projeto:

```powershell
python -m unittest discover -s Launcher\tests -v
python -m py_compile Launcher\launcher.py Launcher\launcher_core.py
```

O executável é gerado com PyInstaller usando `Liga Dus Cria.spec`. O instalador
é compilado com Inno Setup usando `installer.iss`. As pastas temporárias de
compilação devem ficar fora do projeto.

## Atualizações

O manifesto precisa conter `version`, `url`, `sha256`, `notes` e, opcionalmente,
`mandatory` e `minimum_version`. A indicação `mandatory` deve ser usada apenas
quando versões antigas realmente não puderem continuar funcionando.
