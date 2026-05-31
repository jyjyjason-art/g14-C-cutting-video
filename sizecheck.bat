@echo off
setlocal EnableDelayedExpansion
if not exist robodest mkdir robodest
for /d %%D in (C:\*) do (
  for /f \"tokens=2^\" %%S in ('robocopy %%~sD robodest /L /S /BYTES /NJH /NC /NDL /NFL /XJ | findstr ×Ö½Ú:') do (
    set size=%%S
    set size=!size:,=!
    if !size! GTR 1073741824 echo %%~fD|!size!
  )
)
