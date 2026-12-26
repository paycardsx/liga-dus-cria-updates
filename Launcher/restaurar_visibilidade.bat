@echo off
title Restaurar visibilidade dos arquivos
echo Restaurando a visibilidade das pastas dos jogos...
attrib -h -s "%USERPROFILE%\Documents\Jogos\eFootball PES 2021"
attrib -h -s "%USERPROFILE%\Documents\Jogos\FIFA 23"
attrib -h -s "%USERPROFILE%\Documents\Jogos\NARUTO SHIPPUDEN Ultimate Ninja Storm 4"
attrib -h -s "%~dp0..\Data"
attrib -h -s "%~dp0..\download"
attrib -h -s "%~dp0..\Uninstall"
attrib -h -s "%~dp0..\vcredist"
attrib -h -s "%~dp0..\*.dll"
attrib -h -s "%~dp0..\*.exe"
attrib -h -s "%~dp0..\*.ini"
attrib -h -s "%~dp0..\*.bin"
attrib -h -s "%~dp0..\*.vdf"
echo Concluido. Nenhum arquivo foi apagado ou movido.
pause
