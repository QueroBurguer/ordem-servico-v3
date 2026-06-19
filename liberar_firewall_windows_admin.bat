@echo off
echo Este arquivo precisa ser executado como ADMINISTRADOR.
echo Ele libera entrada TCP na porta 5000 para o sistema Virtual Service OS.
echo.
netsh advfirewall firewall add rule name="Virtual Service OS - Porta 5000" dir=in action=allow protocol=TCP localport=5000
pause
