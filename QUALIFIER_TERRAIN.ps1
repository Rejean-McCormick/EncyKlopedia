param(
    [string]$Config = '',
    [string]$OutputDir = "$env:USERPROFILE\Downloads",
    [string]$ScratchParent = "$env:LOCALAPPDATA\EncyKlopediaV9\qualification",
    [switch]$Clipboard,
    [switch]$Browser,
    [switch]$Load
)
$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
& py -3 -u (Join-Path $root 'VERIFIER_LIVRAISON.py')
if ($LASTEXITCODE -ne 0) { throw 'Livraison non conforme.' }
$stamp = Get-Date -Format 'yyyyMMdd_HHmmss_fff'
$scratch = Join-Path $ScratchParent "V9_DEV7_$stamp"
$out = Join-Path $OutputDir "ENCYK_V9_TERRAIN_$stamp.zip"
$arguments = @('--scratch', $scratch, '--out', $out)
if ($Config) { $arguments += @('--config', $Config) }
if ($Clipboard) { $arguments += '--clipboard' }
if ($Browser) { $arguments += '--browser' }
if ($Load) { $arguments += '--load' }
& py -3 -u (Join-Path $root 'tools\qualify_environment.py') @arguments
if ($LASTEXITCODE -ne 0) { throw 'Qualification interrompue. Le patrimoine actif est intact.' }
Get-Item -LiteralPath $out | Select-Object FullName, Length
Write-Host 'Rapport produit. Lire les statuts individuels; un ZIP ne signifie pas que tous les controles sont OK.'
