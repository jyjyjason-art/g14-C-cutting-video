Invoke-WebRequest -Uri 'https://telegram.org/dl/desktop/win64' -OutFile 'C:\Users\Junzhang\Downloads\TelegramDesktopSetup.exe'
Get-Item 'C:\Users\Junzhang\Downloads\TelegramDesktopSetup.exe' | Select-Object FullName, Length, LastWriteTime | Format-List
