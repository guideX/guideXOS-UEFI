[CmdletBinding()]
param(
    [Parameter(Mandatory=$true)][string]$CloneRoot,
    [Parameter(Mandatory=$true)][string]$SourceRoot,
    [Parameter(Mandatory=$true)][string]$OutputRoot,
    [Parameter(Mandatory=$true)][string]$RegistrationOverlay,
    [Parameter(Mandatory=$true)][string]$HostTools
)
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
$clone = (Resolve-Path -LiteralPath $CloneRoot).Path
$out = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($OutputRoot)
if (Test-Path -LiteralPath $out) { throw 'Output already exists' }
# The staging command checks the clean index and exact commit after checkout.
$deadline = [DateTime]::UtcNow.AddMinutes(45)
while (Test-Path -LiteralPath (Join-Path $clone '.git/index.lock')) {
    if ([DateTime]::UtcNow -gt $deadline) { throw 'Checkout did not finish' }
    Start-Sleep -Seconds 5
}
$record = Join-Path (Split-Path -Parent $out) 'clone-record.json'
if (Test-Path -LiteralPath $record) { throw 'Clone record already exists' }
$arguments = @((Join-Path $PSScriptRoot 'stage_runtime_r27.py'), '--source', $SourceRoot,
    '--clone', $clone, '--manifest', (Join-Path $root 'docs/evidence/R26/runtime-overlay-files.json'),
    '--record', $record)
& python @arguments
if ($LASTEXITCODE) { throw 'Clone staging failed' }
& (Join-Path $PSScriptRoot 'build_isolated_r27.ps1') -CloneRoot $clone -CloneRecord $record -RegistrationOverlay $RegistrationOverlay -OutputRoot $out -HostTools $HostTools
