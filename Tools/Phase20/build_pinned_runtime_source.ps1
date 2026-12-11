[CmdletBinding()]
param(
    [string]$SourceRoot = '',
    [string]$OutputRoot = ''
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

$root = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
if ([string]::IsNullOrWhiteSpace($SourceRoot)) {
    $SourceRoot = Join-Path $root 'out\rt'
}
if ([string]::IsNullOrWhiteSpace($OutputRoot)) {
    $OutputRoot = Join-Path $root 'out\dotnet\phase20-source-build'
}

$lock = Get-Content (Join-Path $PSScriptRoot 'runtime-source.lock.json') -Raw | ConvertFrom-Json
if (-not (Test-Path -LiteralPath (Join-Path $SourceRoot 'build.cmd') -PathType Leaf)) {
    throw "Pinned runtime source is absent: $SourceRoot. No installed SDK or win-x64 runtime may substitute for it."
}

$actualCommit = (& git -C $SourceRoot rev-parse HEAD).Trim()
if ($actualCommit -ne [string]$lock.source.commit) {
    throw "Pinned runtime source mismatch. Expected $($lock.source.commit) but found $actualCommit."
}

$vcvars = 'C:\Program Files\Microsoft Visual Studio\18\Community\VC\Auxiliary\Build\vcvars64.bat'
if (-not (Test-Path -LiteralPath $vcvars -PathType Leaf)) {
    throw "The required native x64 compiler environment was not found: $vcvars"
}

$compilerProbe = 'call "' + $vcvars + '" >nul && cl /Bv'
$previousErrorActionPreference = $ErrorActionPreference
$ErrorActionPreference = 'Continue'
try {
    $compilerOutput = @(& cmd.exe /d /s /c $compilerProbe 2>&1)
    $compilerProbeExitCode = $LASTEXITCODE
} finally { $ErrorActionPreference = $previousErrorActionPreference }
$compilerVersionLine = @($compilerOutput | Where-Object { $_ -match 'Optimizing Compiler Version' } | Select-Object -First 1)
if ($compilerVersionLine.Count -eq 0) { throw "MSVC cl /Bv did not report its compiler version (exit $compilerProbeExitCode): $compilerOutput" }
$compilerVersionMatch = [regex]::Match([string]$compilerVersionLine[0], 'Optimizing Compiler Version\s+([0-9]+\.[0-9]+\.[0-9]+)')
if (-not $compilerVersionMatch.Success) { throw "Unable to parse the MSVC version: $($compilerVersionLine[0])" }
$actualCompilerVersion = $compilerVersionMatch.Groups[1].Value
$expectedCompilerVersion = [string]$lock.toolchain.nativeCompilerVersion
if ($actualCompilerVersion -ne $expectedCompilerVersion) {
    throw "MSVC toolchain mismatch. Expected $expectedCompilerVersion, found $actualCompilerVersion."
}

$compatibilityPatch = Join-Path $PSScriptRoot 'apply_native_compiler_compatibility_patch.ps1'
if (-not (Test-Path -LiteralPath $compatibilityPatch -PathType Leaf)) {
    throw "The reviewed MSVC compatibility patch script is missing: $compatibilityPatch"
}
& $compatibilityPatch -SourceRoot $SourceRoot -OutputRoot $OutputRoot
$compatibilityRecordPath = Join-Path $OutputRoot 'native-compiler-compatibility-record.json'
if (-not (Test-Path -LiteralPath $compatibilityRecordPath -PathType Leaf)) {
    throw "The MSVC compatibility patch did not produce its evidence record: $compatibilityRecordPath"
}
$compatibilityRecord = Get-Content -LiteralPath $compatibilityRecordPath -Raw | ConvertFrom-Json
if ($compatibilityRecord.status -ne 'verified' -or
    $compatibilityRecord.patchIdentity -ne [string]$lock.hostCompilerCompatibilityPatch.identity -or
    $compatibilityRecord.sourceCommit -ne $actualCommit) {
    throw 'The MSVC compatibility patch evidence does not match the pinned runtime source and patch identity.'
}

$buildCommand = 'call "C:\Program Files\Microsoft Visual Studio\18\Community\VC\Auxiliary\Build\vcvars64.bat" >nul && set "VisualStudioVersion=17.0" && set "SkipVCEnvInit=1" && build.cmd -subset Clr.NativeAOTRuntime -arch x64 -c Release -rc Release -lc Release -os windows -ninja /p:IlcUseEnvironmentalTools=true'
Push-Location $SourceRoot
try {
    & cmd.exe /d /s /c $buildCommand
    if ($LASTEXITCODE -ne 0) {
        throw "Pinned NativeAOT source build failed with exit code $LASTEXITCODE."
    }
}
finally {
    Pop-Location
}

$runtimeDotnet = Join-Path $SourceRoot '.dotnet\dotnet.exe'
Push-Location $SourceRoot
try {
    $runtimeSdkVersionOutput = @(& $runtimeDotnet --version)
    $runtimeSdkVersionExitCode = $LASTEXITCODE
}
finally {
    Pop-Location
}
if ($runtimeSdkVersionExitCode -ne 0 -or $runtimeSdkVersionOutput.Count -eq 0) {
    throw "Unable to verify the upstream-pinned runtime SDK from $SourceRoot. Exit code: $runtimeSdkVersionExitCode"
}
$runtimeSdkVersion = ([string]$runtimeSdkVersionOutput[0]).Trim()

New-Item -ItemType Directory -Force -Path $OutputRoot | Out-Null
$record = [ordered]@{
    schema = 1
    generatedBy = 'Tools/Phase20/build_pinned_runtime_source.ps1'
    generatedAtUtc = [DateTime]::UtcNow.ToString('o')
    target = $lock.target
    source = [ordered]@{
        checkout = (Resolve-Path $SourceRoot).Path
        commit = $actualCommit
        canonicalRepository = $lock.source.repository
    }
    toolchain = [ordered]@{
        nativeCompiler = [string]$lock.toolchain.nativeCompiler
        nativeCompilerVersion = $actualCompilerVersion
        runtimeSdkVersion = $runtimeSdkVersion
        runtimeSdkPolicy = 'Pinned by the upstream runtime commit global.json; separate from the product SDK pin 10.0.401.'
    }
    nativeCompatibilityPatch = [ordered]@{
        identity = [string]$compatibilityRecord.patchIdentity
        sourceFile = [string]$compatibilityRecord.source.path
        sourceSha256 = [string]$compatibilityRecord.source.sha256After
        record = (Resolve-Path $compatibilityRecordPath).Path
    }
    command = $buildCommand
    subset = $lock.toolchain.runtimeBuildSubset
    configuration = $lock.toolchain.runtimeBuildConfiguration
    architecture = $lock.toolchain.runtimeBuildArchitecture
    os = $lock.toolchain.runtimeBuildOS
    output = Join-Path $SourceRoot 'artifacts\bin\coreclr\windows.x64.Release\aotsdk'
    customTarget = $false
    customRuntimePack = $false
    note = 'This is the pinned stock Windows NativeAOT source baseline. It is not a guidexos-x64 runtime pack and must not be consumed as one.'
}
$recordPath = Join-Path $OutputRoot 'source-build-record.json'
$record | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath $recordPath -Encoding UTF8
Write-Output ($record | ConvertTo-Json -Depth 5)
Write-Output "Wrote $recordPath"
