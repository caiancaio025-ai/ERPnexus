$ErrorActionPreference = 'Stop'
$dir = Join-Path $env:LOCALAPPDATA 'ERPnexus\Scanner'
$folder = Join-Path ([Environment]::GetFolderPath('MyPictures')) 'ERPnexus-Scanner'
New-Item -ItemType Directory -Path $dir,$folder -Force | Out-Null
$script = Join-Path $dir 'Scanner.ps1'
Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'Scanner.ps1') -Destination $script -Force
$key = 'HKCU:\Software\Classes\erpnexus-scan'
New-Item -Path "$key\shell\open\command" -Force | Out-Null
Set-Item -LiteralPath $key -Value 'URL:ERPnexus Scanner'
New-ItemProperty -LiteralPath $key -Name 'URL Protocol' -Value '' -PropertyType String -Force | Out-Null
$exe = Join-Path $env:SystemRoot 'System32\WindowsPowerShell\v1.0\powershell.exe'
Set-Item -LiteralPath "$key\shell\open\command" -Value ('"{0}" -NoProfile -STA -WindowStyle Hidden -ExecutionPolicy Bypass -File "{1}" "%1"' -f $exe,$script)
Write-Host "Scanner configurado para este usuario. Pasta: $folder"
