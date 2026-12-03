param(
    [string]$Db = 'C:\EncyKlopedia_Registry_V9_NATIVE\mesh.sqlite',
    [string]$HumanSource = 'C:\EncyKlopedia_Registry\encyk_v32.sqlite',
    [string]$Qids = '',
    [string]$Config = ''
)
$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
$cli = Join-Path $root 'ENCYK_V9.py'
if (Test-Path -LiteralPath $Db) { throw 'Le registre V9 existe deja. Aucun ecrasement.' }
if ($Qids) {
    if (!(Test-Path -LiteralPath $Qids -PathType Leaf)) { throw 'Liste QID absente.' }
    $seed = @('--qids', $Qids)
} else {
    if (!(Test-Path -LiteralPath $HumanSource -PathType Leaf)) { throw 'Source humaine absente. Indiquer le registre archive ou une liste de QID.' }
    $seed = @('--human-source-db', $HumanSource)
}
$common = @('--db',$Db)
if ($Config) { $common += @('--config',$Config) }
function Run-V9 {
    & py -3 -u $cli @common @args
    if ($LASTEXITCODE -ne 0) { throw "V9 : commande interrompue. Registre existant conserve." }
}
& py -3 -u (Join-Path $root 'VERIFIER_LIVRAISON.py')
if ($LASTEXITCODE -ne 0) { throw 'Livraison invalide.' }
Write-Host '=== PREVOL DES REFERENTIELS ===' -ForegroundColor Cyan
Run-V9 preflight
Write-Host '=== REGISTRE NATIF NEUF ===' -ForegroundColor Cyan
Run-V9 init
Write-Host '=== FONDATION HUMAINE ===' -ForegroundColor Cyan
Run-V9 seed-humans @seed
Write-Host '=== BIBLIOTHEQUE V9 ===' -ForegroundColor Cyan
Run-V9 compile-library
Write-Host '=== ETAT V9 ===' -ForegroundColor Cyan
Run-V9 status
Write-Host '=== V9 INITIALISEE - PRODUCTION EN PAUSE ===' -ForegroundColor Green
Write-Host "Registre : $Db"
Write-Host 'V8 : aucune mutation.'
