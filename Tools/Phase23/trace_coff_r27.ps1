[CmdletBinding()]
param(
    [Parameter(Mandatory=$true)][string]$Baseline,
    [Parameter(Mandatory=$true)][string[]]$Objects,
    [Parameter(Mandatory=$true)][string]$OutputRoot,
    [string]$Linker = 'C:\Program Files\Microsoft Visual Studio\18\Community\VC\Tools\MSVC\14.52.37025\bin\Hostx64\x64\link.exe'
)
$ErrorActionPreference = 'Stop'
$out = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($OutputRoot)
if (Test-Path -LiteralPath $out) { throw "Output exists: $out" }
$resolved = @($Objects | ForEach-Object { (Resolve-Path -LiteralPath $_).Path })
New-Item -ItemType Directory -Path $out | Out-Null
$results = @()
foreach ($variant in @('fixed','relocatable')) {
    $name = if ($variant -eq 'fixed') { 'target-fixed' } else { 'target-probe' }
    $lines = @(Get-Content -LiteralPath (Join-Path $Baseline "$name.rsp"))
    if ($lines -match '(?i)/force|/alternatename|/defaultlib') { throw 'Forbidden link option' }
    $exe = Join-Path $out "$variant.exe"
    $map = Join-Path $out "$variant.map"
    $lines = @(foreach ($line in $lines) {
        if ($line -match '^/OUT:') { '/OUT:"' + $exe + '"' }
        elseif ($line -match '^/MAP:') { '/MAP:"' + $map + '"' }
        else { $line }
    })
    foreach ($object in $resolved) { $lines += '"' + $object + '"' }
    $rsp = Join-Path $out "$variant.rsp"
    [IO.File]::WriteAllLines($rsp, [string[]]$lines, [Text.Encoding]::ASCII)
    $log = Join-Path $out "$variant.log"
    & $Linker "@$rsp" 2>&1 | Tee-Object $log
    $exit = $LASTEXITCODE
    $symbols = @([regex]::Matches((Get-Content -LiteralPath $log -Raw),
        'LNK2019: unresolved external symbol (\S+)') | ForEach-Object { $_.Groups[1].Value } | Sort-Object -Unique)
    $results += [ordered]@{ variant = $variant; exit = $exit; unresolved = $symbols
        imageProduced = (Test-Path -LiteralPath $exe)
        imageSha256 = if (Test-Path -LiteralPath $exe) { (Get-FileHash $exe -Algorithm SHA256).Hash } else { $null } }
}
$results | ConvertTo-Json -Depth 5 | Set-Content -Encoding utf8 (Join-Path $out 'link-results.json')
