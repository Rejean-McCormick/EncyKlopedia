#requires -Version 7.0
param([Parameter(Mandatory)][string]$Collection,[string]$Config,[int]$Port=8765,[string]$Python='python')
$ErrorActionPreference = 'Stop'
if ($Port -lt 1024 -or $Port -gt 65535) { throw 'Port local invalide.' }
$entry = Join-Path $PSScriptRoot 'ENCYK_V10.py'
if (!(Test-Path -LiteralPath $entry -PathType Leaf)) { throw 'Lancer depuis le dépôt EncyKlopedia.' }
$argsV10 = @($entry,'--collection',[IO.Path]::GetFullPath($Collection),'station','--port',"$Port")
if ($Config) { $argsV10 += @('--config',(Resolve-Path -LiteralPath $Config).Path) }
Write-Host "Station privée : http://127.0.0.1:$Port/ (ouvrir après démarrage). Ctrl+C pour fermer."
& $Python @argsV10
if ($LASTEXITCODE -ne 0) { throw "Station arrêtée avec code $LASTEXITCODE" }
