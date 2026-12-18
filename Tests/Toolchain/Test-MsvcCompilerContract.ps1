[CmdletBinding()]
param([string]$RuntimeSource = (Join-Path (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path 'out\rt'))

$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$sourceLock = Join-Path $root 'Tools\Phase20\runtime-source.lock.json'
$sourceBuilder = Join-Path $root 'Tools\Phase20\build_pinned_runtime_source.ps1'
$lock = Get-Content -LiteralPath $sourceLock -Raw | ConvertFrom-Json
$expected = [string]$lock.toolchain.nativeCompilerVersion
$tempParent = [IO.Path]::GetTempPath()
$tempRoot = Join-Path $tempParent ('guidexos-msvc-test-' + [Guid]::NewGuid().ToString('N'))
$testPhase = Join-Path $tempRoot 'Tools\Phase20'
New-Item -ItemType Directory -Path $testPhase | Out-Null
try {
    Copy-Item -LiteralPath $sourceBuilder -Destination $testPhase
    foreach ($version in @($expected, '19.52.37029', '19.51.36263')) {
        $lock.toolchain.nativeCompilerVersion = $version
        $lock | ConvertTo-Json -Depth 20 | Set-Content -LiteralPath (Join-Path $testPhase 'runtime-source.lock.json') -Encoding utf8
        $message = $null
        try {
            & (Join-Path $testPhase 'build_pinned_runtime_source.ps1') -SourceRoot $RuntimeSource -OutputRoot (Join-Path $tempRoot 'output')
        } catch { $message = $_.Exception.Message }
        if ($version -eq $expected) {
            if ($message -notlike 'The reviewed MSVC compatibility patch script is missing:*') {
                throw "Expected the compiler gate to pass. Observed: $message"
            }
        } else {
            if ($message -ne "MSVC toolchain mismatch. Expected $version, found $expected.") {
                throw "Expected exact-version rejection. Observed: $message"
            }
        }
        Write-Output "PASS: compiler gate contract $version"
    }
} finally {
    $resolved = (Resolve-Path -LiteralPath $tempRoot).Path
    if ($resolved -eq $tempRoot -and (Split-Path -Parent $resolved) -eq $tempParent.TrimEnd('\') -and (Split-Path -Leaf $resolved) -match '^guidexos-msvc-test-[0-9a-f]{32}$') {
        Remove-Item -LiteralPath $resolved -Recurse -Force
    }
}