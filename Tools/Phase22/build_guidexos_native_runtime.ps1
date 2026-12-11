[CmdletBinding()]
param(
    [string]$SourceRoot = '',
    [string]$OutputRoot = '',
    [string]$BuildTarget = 'Runtime.WorkstationGC Runtime.VxsortDisabled standalonegc-disabled bootstrapper zlibstatic.lib',
    [switch]$ConfigureOnly
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

$root = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
if ([string]::IsNullOrWhiteSpace($SourceRoot)) { $SourceRoot = Join-Path $root 'out\rt' }
if ([string]::IsNullOrWhiteSpace($OutputRoot)) { $OutputRoot = Join-Path $root 'out\dotnet\phase22-native-runtime' }
$lock = Get-Content -LiteralPath (Join-Path $PSScriptRoot 'runtime-source.lock.json') -Raw | ConvertFrom-Json
$phase20LockPath = Join-Path $root 'Tools\Phase20\runtime-source.lock.json'
$phase20Lock = Get-Content -LiteralPath $phase20LockPath -Raw | ConvertFrom-Json
if ([string]$lock.runtimeCommit -ne [string]$phase20Lock.source.commit) {
    throw "Phase 22 runtime commit $($lock.runtimeCommit) does not match Phase 20 source lock $($phase20Lock.source.commit)."
}
$patchRecordPath = Join-Path $root 'out\dotnet\phase22-source-patch\phase22-source-patch-record.json'
if (-not (Test-Path -LiteralPath $patchRecordPath -PathType Leaf)) { throw "Phase 22 patch record is absent: $patchRecordPath" }
if (-not (Test-Path -LiteralPath (Join-Path $SourceRoot 'src\coreclr\build-runtime.cmd') -PathType Leaf)) { throw "Runtime source is absent: $SourceRoot" }
$actualCommit = (& git -C $SourceRoot rev-parse HEAD).Trim()
if ($actualCommit -ne [string]$lock.runtimeCommit) { throw "Runtime source mismatch. Expected $($lock.runtimeCommit), found $actualCommit." }
$runtimeDotnet = Join-Path $SourceRoot '.dotnet\dotnet.exe'
if (-not (Test-Path -LiteralPath $runtimeDotnet -PathType Leaf)) { throw "The pinned runtime SDK host is absent: $runtimeDotnet" }

$vcvars = 'C:\Program Files\Microsoft Visual Studio\18\Community\VC\Auxiliary\Build\vcvars64.bat'
if (-not (Test-Path -LiteralPath $vcvars -PathType Leaf)) { throw "The required native x64 compiler environment was not found: $vcvars" }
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
$expectedCompilerVersion = [string]$phase20Lock.toolchain.nativeCompilerVersion
if ($actualCompilerVersion -ne $expectedCompilerVersion) {
    throw "MSVC toolchain mismatch. Expected $expectedCompilerVersion, found $actualCompilerVersion."
}
$cmake = 'C:\mingw64\bin\cmake.exe'
if (-not (Test-Path -LiteralPath $cmake -PathType Leaf)) { throw "The required CMake executable was not found: $cmake" }
New-Item -ItemType Directory -Force -Path $OutputRoot | Out-Null
$logPath = Join-Path $OutputRoot 'native-build.log'
$buildDirectory = Join-Path $SourceRoot 'artifacts\obj\coreclr\guidexos.x64.Release'
$configureCommand = 'call "' + $vcvars + '" >nul && set "VisualStudioVersion=17.0" && set "SkipVCEnvInit=1" && set "NumberOfCores=1" && build-runtime.cmd -x64 -Release -component nativeaot -os guidexos -outputrid guidexos-x64 -configureonly'
$buildCommand = $configureCommand
if (-not $ConfigureOnly) {
    if ([string]::IsNullOrWhiteSpace($BuildTarget)) { throw 'BuildTarget cannot be empty unless ConfigureOnly is specified.' }
    $buildCommand += ' && "' + $cmake + '" --build "' + $buildDirectory + '" --target ' + $BuildTarget + ' --config Release --clean-first --'
}

$exitCode = 0
$previousPath = $env:PATH
$env:PATH = (Split-Path -Parent $runtimeDotnet) + ';' + $previousPath
Push-Location (Join-Path $SourceRoot 'src\coreclr')
try {
    $previousErrorActionPreference = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    & cmd.exe /d /s /c $buildCommand *> $logPath
    $exitCode = $LASTEXITCODE
    $ErrorActionPreference = $previousErrorActionPreference
    Get-Content -LiteralPath $logPath
}
finally {
    Pop-Location
    $env:PATH = $previousPath
}

$buildDir = $buildDirectory
$compileCommands = Join-Path $buildDir 'compile_commands.json'
$entries = @()
if (Test-Path -LiteralPath $compileCommands -PathType Leaf) { $entries = @(Get-Content -LiteralPath $compileCommands -Raw | ConvertFrom-Json) }
$record = [ordered]@{
    schema = 1
    generatedBy = 'Tools/Phase22/build_guidexos_native_runtime.ps1'
    generatedAtUtc = [DateTime]::UtcNow.ToString('o')
    target = [string]$lock.target
    targetOs = [string]$lock.targetOsValue
    sourceCommit = $actualCommit
    sourcePatchRecord = (Resolve-Path $patchRecordPath).Path
    host = [ordered]@{ os = 'windows'; compiler = 'MSVC x64'; compilerVersion = $actualCompilerVersion; vcvars = $vcvars }
    command = $buildCommand
    buildTarget = if ($ConfigureOnly) { 'configure-only' } else { $BuildTarget }
    exitCode = $exitCode
    buildDirectory = $buildDir
    compileCommands = $compileCommands
    compileCommandCount = @($entries).Count
    windowsGcCompileEntries = @($entries | Where-Object { [string]$_.file -match '(?i)[\\/]gc[\\/]windows[\\/]gcenv\.windows\.cpp$' }).Count
    guidexosGcCompileEntries = @($entries | Where-Object { [string]$_.file -match '(?i)[\\/]gc[\\/]guidexos[\\/]gcenv\.guidexos\.cpp$' }).Count
    windowsPalCompileEntries = @($entries | Where-Object { [string]$_.file -match '(?i)[\\/]Runtime[\\/]windows[\\/]PalRedhawk' }).Count
    targetWindowsHeaderEntries = @($entries | Where-Object { [string]$_.command -match '(?i)windows\.h' }).Count
    status = if ($exitCode -eq 0) { 'completed' } else { 'failed' }
}

if (-not $ConfigureOnly -and $exitCode -eq 0) {
    $archivePath = Join-Path $buildDir 'nativeaot\Runtime\Full\Runtime.WorkstationGC.lib'
    if (Test-Path -LiteralPath $archivePath -PathType Leaf) {
        $membersPath = Join-Path $OutputRoot 'Runtime.WorkstationGC.members.txt'
        $symbolsPath = Join-Path $OutputRoot 'Runtime.WorkstationGC.symbols.txt'
        $unresolvedPath = Join-Path $OutputRoot 'Runtime.WorkstationGC.unresolved-lines.txt'

        $archiveCommand = 'call "' + $vcvars + '" >nul && lib /LIST "' + $archivePath + '" > "' + $membersPath + '" && dumpbin /symbols "' + $archivePath + '" > "' + $symbolsPath + '"'
        & cmd.exe /d /s /c $archiveCommand
        if ($LASTEXITCODE -ne 0) { throw "Native archive inspection failed for $archivePath" }

        Select-String -LiteralPath $symbolsPath -Pattern '\bUNDEF\b' |
            ForEach-Object Line |
            Set-Content -LiteralPath $unresolvedPath -Encoding UTF8

        $members = @(Get-Content -LiteralPath $membersPath | Where-Object { $_ -match '\.obj$' })
        $record.archive = [ordered]@{
            path = $archivePath
            size = (Get-Item -LiteralPath $archivePath).Length
            sha256 = (Get-FileHash -LiteralPath $archivePath -Algorithm SHA256).Hash.ToUpperInvariant()
            memberCount = $members.Count
            guidexosGcMembers = @($members | Where-Object { $_ -match '(?i)gc[\\/]guidexos[\\/]gcenv\.guidexos\.cpp' }).Count
            windowsGcMembers = @($members | Where-Object { $_ -match '(?i)gc[\\/]windows[\\/]gcenv\.windows\.cpp' }).Count
            windowsPalMembers = @($members | Where-Object { $_ -match '(?i)nativeaot[\\/]Runtime[\\/]windows[\\/]PalRedhawk' }).Count
            membersPath = $membersPath
            unresolvedSymbolsPath = $unresolvedPath
        }
    }
}
$recordPath = Join-Path $OutputRoot 'native-build-record.json'
$record | ConvertTo-Json -Depth 10 | Set-Content -LiteralPath $recordPath -Encoding UTF8
$record | ConvertTo-Json -Depth 6
Write-Output "Wrote $recordPath"
if ($exitCode -ne 0) { exit $exitCode }
