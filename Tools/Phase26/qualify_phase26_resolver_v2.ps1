[CmdletBinding()]
param(
    [string]$RuntimeSourceRoot = '',
    [string]$ExistingRuntimeSourceCopy = '',
    [string]$RuntimeDotnetPath = '',
    [string]$ExistingBuildRoot = '',
    [string]$QualificationRoot = ''
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

$root = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
if ([string]::IsNullOrWhiteSpace($RuntimeSourceRoot)) { $RuntimeSourceRoot = Join-Path $root 'out\rt' }
if ([string]::IsNullOrWhiteSpace($QualificationRoot)) { $QualificationRoot = Join-Path $root 'out\recovery4r5\qualification' }
$RuntimeSourceRoot = (Resolve-Path -LiteralPath $RuntimeSourceRoot).Path
$QualificationRoot = [IO.Path]::GetFullPath($QualificationRoot)
$defaultQualificationRoot = [IO.Path]::GetFullPath((Join-Path $root 'out\recovery4r5'))
if (-not $QualificationRoot.StartsWith($defaultQualificationRoot + [IO.Path]::DirectorySeparatorChar, [StringComparison]::OrdinalIgnoreCase)) {
    throw "Qualification output must be below $defaultQualificationRoot."
}
if (Test-Path -LiteralPath $QualificationRoot) {
    throw "Refusing to replace an existing qualification output: $QualificationRoot"
}

$runtimeCopy = Join-Path $QualificationRoot 'runtime-source'
if (-not [string]::IsNullOrWhiteSpace($ExistingRuntimeSourceCopy)) {
    $runtimeCopy = (Resolve-Path -LiteralPath $ExistingRuntimeSourceCopy).Path
}
$phase23Pack = Join-Path $root 'out\dotnet\phase23-runtime-pack'
$phase26Pack = Join-Path $QualificationRoot 'phase26-runtime-pack'
$proofOutput = Join-Path $QualificationRoot 'managed-proof'
$replayOutput = Join-Path $root 'out\recovery4r5\replay'
$replayTool = Join-Path $PSScriptRoot 'replay_phase26_resolver_v2.py'
$transformInstructions = Join-Path $PSScriptRoot 'phase26_resolver_v2.transform.json'
$correctedSource = Join-Path $replayOutput 'InteropHelpers.phase26-resolver-v2.cs'
$runtimeCoreLibSource = Join-Path $RuntimeSourceRoot 'src\coreclr\nativeaot\System.Private.CoreLib\src\Internal\Runtime\CompilerHelpers\InteropHelpers.cs'
$isolatedCoreLibSource = Join-Path $runtimeCopy 'src\coreclr\nativeaot\System.Private.CoreLib\src\Internal\Runtime\CompilerHelpers\InteropHelpers.cs'
$phase23Manifest = Join-Path $phase23Pack 'guidexos-runtime-pack.manifest.json'
$buildScript = Join-Path $PSScriptRoot 'build_phase26_managed_proof.ps1'
$buildLog = Join-Path $QualificationRoot 'phase26-build.log'
if (-not [string]::IsNullOrWhiteSpace($ExistingBuildRoot)) {
    $ExistingBuildRoot = (Resolve-Path -LiteralPath $ExistingBuildRoot).Path
    $phase26Pack = Join-Path $ExistingBuildRoot 'phase26-runtime-pack'
    $proofOutput = Join-Path $ExistingBuildRoot 'managed-proof'
    $buildLog = Join-Path $ExistingBuildRoot 'phase26-build.log'
}

foreach ($path in @($runtimeCoreLibSource, $phase23Manifest, $replayTool, $transformInstructions, $buildScript)) {
    if (-not (Test-Path -LiteralPath $path -PathType Leaf)) { throw "Required qualification input is absent: $path" }
}
$sourceHash = (Get-FileHash -LiteralPath $runtimeCoreLibSource -Algorithm SHA256).Hash.ToUpperInvariant()
if ($sourceHash -ne '80FCE44B9B9F31EA8ECE49012A33C9C0988B81795AA0F4E7A2E508D04BD519F1') {
    throw "The existing Phase 26 source cache is not the recorded R4R3 input: $sourceHash"
}
$runtimeHead = (& git -C $RuntimeSourceRoot rev-parse HEAD).Trim()
if ($LASTEXITCODE -ne 0 -or $runtimeHead -ne '9d5a6a9aa463d6d10b0b0ba6d5982cc82f363dc3') {
    throw "The runtime checkout is not the pinned .NET 9 revision: $runtimeHead"
}

$python = Get-Command python -ErrorAction Stop
New-Item -ItemType Directory -Force -Path (Split-Path -Parent $replayOutput) | Out-Null
& $python.Source $replayTool --runtime-source-root $RuntimeSourceRoot --output-dir $replayOutput --instructions $transformInstructions *> (Join-Path $root 'out\recovery4r5\resolver-replay.log')
if ($LASTEXITCODE -ne 0) { throw 'The authenticated Phase 26 resolver replay failed.' }
if (-not (Test-Path -LiteralPath $correctedSource -PathType Leaf)) { throw 'The deterministic corrected CoreLib source was not produced.' }
$correctedHash = (Get-FileHash -LiteralPath $correctedSource -Algorithm SHA256).Hash.ToUpperInvariant()
if ($correctedHash -ne 'C257C30E1D8EF76508F200421F775B9C8C54CCABCD8F8F9CC82542E4D4623D4D') {
    throw "The corrected CoreLib source hash changed: $correctedHash"
}

New-Item -ItemType Directory -Path $QualificationRoot | Out-Null
$isolatedCoreLibSource = Join-Path $runtimeCopy 'src\coreclr\nativeaot\System.Private.CoreLib\src\Internal\Runtime\CompilerHelpers\InteropHelpers.cs'
if (-not [string]::IsNullOrWhiteSpace($ExistingRuntimeSourceCopy)) {
    if (-not (Test-Path -LiteralPath $isolatedCoreLibSource -PathType Leaf)) { throw 'The existing isolated runtime copy is incomplete.' }
} else {
    $robocopy = Join-Path ([Environment]::GetFolderPath('Windows')) 'System32\robocopy.exe'
    & $robocopy $RuntimeSourceRoot $runtimeCopy /E /XJ /COPY:DAT /DCOPY:DAT /R:1 /W:1 /NFL /NDL /NP
    $copyExitCode = $LASTEXITCODE
    if ($copyExitCode -ge 8) { throw "The isolated runtime source copy failed: robocopy $copyExitCode" }
    Copy-Item -LiteralPath $correctedSource -Destination $isolatedCoreLibSource
}
$isolatedSourceHash = (Get-FileHash -LiteralPath $isolatedCoreLibSource -Algorithm SHA256).Hash.ToUpperInvariant()
if ($isolatedSourceHash -ne $correctedHash) { throw 'The isolated source copy does not match the corrected source replay.' }

$sourceBaseline = @{}
Get-ChildItem -LiteralPath (Join-Path $RuntimeSourceRoot 'src') -Recurse -File | ForEach-Object {
    $relative = [IO.Path]::GetRelativePath((Join-Path $RuntimeSourceRoot 'src'), $_.FullName)
    $sourceBaseline[$relative] = (Get-FileHash -LiteralPath $_.FullName -Algorithm SHA256).Hash.ToUpperInvariant()
}

$buildExitCode = 0
if ([string]::IsNullOrWhiteSpace($ExistingBuildRoot)) {
    $windowsPowerShell = Join-Path ([Environment]::GetFolderPath('Windows')) 'System32\WindowsPowerShell\v1.0\powershell.exe'
    $dotnet = $RuntimeDotnetPath
    if ([string]::IsNullOrWhiteSpace($dotnet)) { $dotnet = (Get-Command dotnet -ErrorAction Stop).Source }
    $dotnet = (Resolve-Path -LiteralPath $dotnet).Path
    $buildArgs = @(
        '-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', $buildScript,
        '-Phase23Pack', $phase23Pack,
        '-PackRoot', $phase26Pack,
        '-OutputRoot', $proofOutput,
        '-RuntimeSourceRoot', $runtimeCopy,
        '-RuntimeDotnetPath', $dotnet
    )
    & $windowsPowerShell @buildArgs *> $buildLog
    $buildExitCode = $LASTEXITCODE
} else {
    if (-not (Test-Path -LiteralPath $buildLog -PathType Leaf)) { throw 'The existing qualification build log is absent.' }
}
if ($buildExitCode -ne 0) {
    Get-Content -LiteralPath $buildLog -Tail 100
    throw "The isolated Phase 26 qualification build failed: $buildExitCode"
}

$sourceChanges = [Collections.Generic.List[object]]::new()
$isolatedSourceRoot = Join-Path $runtimeCopy 'src'
Get-ChildItem -LiteralPath $isolatedSourceRoot -Recurse -File | ForEach-Object {
    $relative = [IO.Path]::GetRelativePath($isolatedSourceRoot, $_.FullName)
    $hash = (Get-FileHash -LiteralPath $_.FullName -Algorithm SHA256).Hash.ToUpperInvariant()
    if (-not $sourceBaseline.ContainsKey($relative)) {
        $sourceChanges.Add([ordered]@{ path = $relative; change = 'new'; sha256 = $hash })
    } elseif ($sourceBaseline[$relative] -ne $hash) {
        $sourceChanges.Add([ordered]@{ path = $relative; change = 'modified'; beforeSha256 = $sourceBaseline[$relative]; afterSha256 = $hash })
    }
}
$unexpected = @($sourceChanges | Where-Object { $_.path.Replace('\', '/') -ne 'coreclr/nativeaot/System.Private.CoreLib/src/Internal/Runtime/CompilerHelpers/InteropHelpers.cs' })
if ($unexpected.Count -gt 0) { throw "Unexpected runtime source modifications occurred: $($unexpected.path -join ', ')" }

$manifestHash = (Get-FileHash -LiteralPath $phase23Manifest -Algorithm SHA256).Hash.ToUpperInvariant()
$buildRecordPath = Join-Path $proofOutput 'phase26-managed-proof-build.json'
if (-not (Test-Path -LiteralPath $buildRecordPath -PathType Leaf)) { throw 'The isolated build record is absent.' }
$buildRecord = Get-Content -LiteralPath $buildRecordPath -Raw | ConvertFrom-Json
$recordedCoreLibSource = [IO.Path]::GetFullPath([string]$buildRecord.coreLibAdaptation.source)
$recordedCoreLibAssembly = [IO.Path]::GetFullPath([string]$buildRecord.coreLibAdaptation.assembly)
$recordedProofImage = [IO.Path]::GetFullPath([string]$buildRecord.artifact.path)
if (-not [string]::Equals($recordedCoreLibSource, $isolatedCoreLibSource, [StringComparison]::OrdinalIgnoreCase)) {
    throw 'The build record does not name the isolated corrected CoreLib source.'
}
if (-not (Test-Path -LiteralPath $recordedCoreLibAssembly -PathType Leaf) -or
    (Get-FileHash -LiteralPath $recordedCoreLibAssembly -Algorithm SHA256).Hash.ToUpperInvariant() -ne ([string]$buildRecord.coreLibAdaptation.sha256).ToUpperInvariant()) {
    throw 'The built CoreLib assembly does not match its Phase 26 build record.'
}
if (-not (Test-Path -LiteralPath $recordedProofImage -PathType Leaf) -or
    (Get-FileHash -LiteralPath $recordedProofImage -Algorithm SHA256).Hash.ToUpperInvariant() -ne ([string]$buildRecord.artifact.sha256).ToUpperInvariant()) {
    throw 'The isolated proof image does not match its Phase 26 build record.'
}
$buildRecordHash = (Get-FileHash -LiteralPath $buildRecordPath -Algorithm SHA256).Hash.ToUpperInvariant()
$sourceInventory = @($sourceChanges)
$qualification = [ordered]@{
    schema = 'APP_MODEL_RECOVERY4R5_PHASE26_QUALIFICATION/v1'
    runtimeCommit = $runtimeHead
    runtimeSourceRoot = $runtimeCopy
    phase23PackManifestSha256 = $manifestHash
    phase23PackFiles = (Get-ChildItem -LiteralPath $phase23Pack -Recurse -File | Measure-Object).Count
    phase23PackBytes = (Get-ChildItem -LiteralPath $phase23Pack -Recurse -File | Measure-Object -Property Length -Sum).Sum
    transformInstructionsSha256 = (Get-FileHash -LiteralPath $transformInstructions -Algorithm SHA256).Hash.ToUpperInvariant()
    correctedCoreLibSourceSha256 = $correctedHash
    buildRecordSha256 = $buildRecordHash
    buildRecord = $buildRecordPath
    buildLog = $buildLog
    sourceChanges = $sourceInventory
    managedExecution = $false
    targetBuildExitCode = $buildExitCode
}
$qualification | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath (Join-Path $QualificationRoot 'qualification.json') -Encoding UTF8
$qualification | ConvertTo-Json -Depth 8
