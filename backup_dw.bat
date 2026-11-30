@echo off
set PGPASSWORD=admin
if not exist "backups" mkdir backups

:: Obtener fecha y hora limpia para el nombre del archivo
for /f "tokens=2 delims==" %%I in ('wmic os get localdatetime /value') do set datetime=%%I
set FECHA=%datetime:~0,8%_%datetime:~8,6%

:: Ejecutar pg_dump de PostgreSQL 19 en formato personalizado comprimido
"C:\Program Files\PostgreSQL\19\bin\pg_dump.exe" -U postgres -h localhost -p 5432 -F c -b -v -f "backups\dw_bdv_tdc_%FECHA%.backup" dw_bdv_tdc

echo Respaldo completado: backups\dw_bdv_tdc_%FECHA%.backup
pause