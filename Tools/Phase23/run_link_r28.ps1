[CmdletBinding()]
param(
    [Parameter(Mandatory=$true)][string]$RuntimeRoot,
    [Parameter(Mandatory=$true)][string]$Baseline,
    [Parameter(Mandatory=$true)][string]$Ilc,
    [Parameter(Mandatory=$true)][string]$Linker,
    [Parameter(Mandatory=$true)][string]$OutputRoot,
    [string]$PackRoot = '',
    [string]$PackManifestName = 'pack-r28.json',
    [string]$CoffProbe = ''
)
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
$runtime = (Resolve-Path -LiteralPath $RuntimeRoot).Path
$obj = Join-Path $runtime 'artifacts/obj/coreclr/guidexos.x64.Release'
$reference = Get-Content -Raw (Join-Path $root 'docs/evidence/R27/isolated-pack-link-final__link-results.json') | ConvertFrom-Json
$pack = $null
if ($PackRoot) {
    $PackRoot = (Resolve-Path -LiteralPath $PackRoot).Path
    if ([IO.Path]::GetFileName($PackManifestName) -ne $PackManifestName) { throw 'Expected manifest basename' }
    $pack = Get-Content -Raw (Join-Path $PackRoot $PackManifestName) | ConvertFrom-Json
    if ($pack.sourceCommit -ne '9d5a6a9aa463d6d10b0b0ba6d5982cc82f363dc3' -or
        (Get-FileHash -LiteralPath $pack.archive -Algorithm SHA256).Hash -ne $pack.archiveSha256) {
        throw 'Runtime pack identity mismatch'
    }
    foreach ($asset in $pack.nativeAssets.PSObject.Properties) {
        if ((Get-FileHash -LiteralPath (Join-Path $PackRoot "sdk/$($asset.Name)") -Algorithm SHA256).Hash -ne $asset.Value) {
            throw "Runtime pack asset mismatch: $($asset.Name)"
        }
    }
}
$library = if ($pack) { Join-Path $PackRoot 'sdk/Runtime.WorkstationGC.lib' } else {
    Join-Path $obj 'nativeaot/Runtime/Full/Runtime.WorkstationGC.lib'
}
$arguments = @('--baseline', $Baseline, '--ilc', $Ilc, '--linker', $Linker,
    '--runtime-library', $library,
    '--output', $OutputRoot)
foreach ($asset in $reference.assets.PSObject.Properties) {
    $replacement = switch ($asset.Name) {
        'bootstrapper.obj' { Join-Path $obj 'nativeaot/Bootstrap/base/CMakeFiles/bootstrapper.dir/__/main.cpp.obj' }
        'Runtime.VxsortDisabled.lib' { Join-Path $obj 'nativeaot/Runtime/Full/Runtime.VxsortDisabled.lib' }
        'standalonegc-disabled.lib' { Join-Path $obj 'nativeaot/Runtime/Full/standalonegc-disabled.lib' }
        'zlibstatic.lib' { Join-Path $obj '_deps/fetchzlibng-build/zlibstatic.lib' }
        default { $asset.Value.path }
    }
    if ($pack) { $replacement = Join-Path $PackRoot "sdk/$($asset.Name)" }
    if (!$pack -and $asset.Name -in @('guidexos_nativeaot_pal_contract.obj','guidexos_link_shim.obj') -and
        (Get-FileHash -LiteralPath $replacement -Algorithm SHA256).Hash -ne $asset.Value.sha256) {
        throw "Retained asset mismatch: $($asset.Name)"
    }
    $arguments += @('--asset', "$($asset.Name)=$replacement")
}
if ($CoffProbe) { $arguments += @('--coff-probe', $CoffProbe) }
& python (Join-Path $PSScriptRoot 'trace_isolated_link_r27.py') @arguments
if ($LASTEXITCODE) { throw 'Link trace failed' }
Get-Content (Join-Path $OutputRoot 'link-results.json')
