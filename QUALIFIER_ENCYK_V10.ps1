#requires -Version 7.0
param(
    [Parameter(Mandatory)][string]$Collection,
    [Parameter(Mandatory)][string]$Config,
    [string]$Python = 'python'
)
$ErrorActionPreference = 'Stop'
$PSNativeCommandUseErrorActionPreference = $false
$collectionPath = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($Collection)
$configPath = (Resolve-Path -LiteralPath $Config).Path
$entry = Join-Path $PSScriptRoot 'ENCYK_V10.py'
if (!(Test-Path -LiteralPath $entry -PathType Leaf)) { throw 'Dépôt EncyKlopedia V10 absent.' }
$report = Join-Path ([IO.Path]::GetTempPath()) ('EncyK_V10_qualification_' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $report | Out-Null
Write-Host "Rapports de qualification : $report"
$map = @{
    SKOPE_TEST_REPO='skope'; KRISTALIZER_TEST_REPO='kristalizer'; ARKETYPE_TEST_REPO='arketype';
    KIT_TEST_REPO='kit'; FRAMEWORK_TEST_REPO='framework'
}
$envNames = @($map.Keys) + @('PYTHONUTF8','PYTHONDONTWRITEBYTECODE')
$previous = @{}
foreach ($name in $envNames) { $previous[$name] = [Environment]::GetEnvironmentVariable($name, 'Process') }
Push-Location -LiteralPath $PSScriptRoot
try {
    $env:PYTHONUTF8 = '1'
    $env:PYTHONDONTWRITEBYTECODE = '1'
    & $Python -B $entry --collection $collectionPath terrain-check --config $configPath --output (Join-Path $report 'preflight.json') 2>&1 | Tee-Object -FilePath (Join-Path $report 'preflight.log')
    if ($LASTEXITCODE -ne 0) { throw 'Précontrôle bloqué : consulter preflight.json et preflight.log. Aucun test de production lancé.' }
    $c = Get-Content -LiteralPath $configPath -Raw | ConvertFrom-Json -AsHashtable
    foreach ($name in $map.Keys) {
        $path = (Resolve-Path -LiteralPath $c[$map[$name]]).Path
        if (!(Test-Path -LiteralPath $path -PathType Container)) { throw "Dépôt partenaire absent : $name" }
        [Environment]::SetEnvironmentVariable($name, $path, 'Process')
    }
    & $Python -B -m unittest discover -s tests -p 'test_v10*.py' -v 2>&1 | Tee-Object -FilePath (Join-Path $report 'tests.log')
    if ($LASTEXITCODE -ne 0) { throw 'Tests en échec : consulter tests.log.' }
    if (!(Select-String -LiteralPath (Join-Path $report 'tests.log') -Pattern '^test_all_phases_and_enr .*\.\.\. ok$' -Quiet)) {
        throw 'Le test partenaire n''a pas de réussite explicite dans tests.log ; qualification non établie.'
    }
    Write-Host 'Précontrôle et suite synthétique avec partenaires réussis.' -ForegroundColor Green
    Write-Host 'La qualification sur les vrais dumps et la consolidation native restent distinctes.'
} finally {
    foreach ($name in $envNames) { [Environment]::SetEnvironmentVariable($name, $previous[$name], 'Process') }
    Pop-Location
    Write-Host "Rapports conservés dans : $report"
}
