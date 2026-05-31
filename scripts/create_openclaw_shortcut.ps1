$ws = New-Object -ComObject WScript.Shell
$desktop = [Environment]::GetFolderPath('Desktop')
$path = Join-Path $desktop 'OpenClaw.lnk'
$shortcut = $ws.CreateShortcut($path)
$shortcut.TargetPath = 'C:\cutting video\scripts\openclaw-start.cmd'
$shortcut.WorkingDirectory = 'C:\cutting video'
$shortcut.IconLocation = 'C:\Windows\System32\SHELL32.dll,220'
$shortcut.Description = 'Start OpenClaw with the repaired WSL foreground workflow'
$shortcut.Save()
Get-Item $path | Select-Object FullName, Length, LastWriteTime | Format-List
