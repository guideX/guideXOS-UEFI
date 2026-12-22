[CmdletBinding()]
param(
    [Parameter(Mandatory=$true)][string]$CloneRoot,
    [Parameter(Mandatory=$true)][string]$CloneRecord,
    [Parameter(Mandatory=$true)][string]$RegistrationOverlay,
    [Parameter(Mandatory=$true)][string]$OutputRoot,
    [Parameter(Mandatory=$true)][string]$HostTools
)
$ErrorActionPreference = 'Stop'
$clone = (Resolve-Path -LiteralPath $CloneRoot).Path
$record = Get-Content -Raw -LiteralPath $CloneRecord | ConvertFrom-Json
if ($clone -ne $record.clone -or $clone -eq $record.source -or
    !(Test-Path -LiteralPath (Join-Path $clone '.git') -PathType Container)) { throw 'Independent clone required' }
if ((& git -C $clone rev-parse HEAD).Trim() -ne $record.commit) { throw 'Commit mismatch' }
$out = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($OutputRoot)
if (Test-Path -LiteralPath $out) { throw 'Output already exists' }
$overlay = (Resolve-Path -LiteralPath $RegistrationOverlay).Path
$runtime = Join-Path $clone 'src/coreclr/nativeaot/Runtime'
foreach ($name in @('RuntimeInstance.cpp','RuntimeInstance.h')) {
    Copy-Item -LiteralPath (Join-Path $overlay $name) -Destination (Join-Path $runtime $name)
}
$headers = Join-Path $runtime 'guidexos'
New-Item -ItemType Directory -Force -Path $headers | Out-Null
foreach ($name in @('code_registration_r25.h','bounded_eh_r25.h','gc_metadata_r27.h','bounded_gc_bits_r27.h')) {
    Copy-Item -LiteralPath (Join-Path $overlay "guidexos/$name") -Destination (Join-Path $headers $name)
}
New-Item -ItemType Directory -Path $out | Out-Null
$vcvars = 'C:\Program Files\Microsoft Visual Studio\18\Community\VC\Auxiliary\Build\vcvars64.bat'
$batch = Join-Path $out 'native-build.cmd'
@('@echo off', ('call "' + $vcvars + '" >nul'), 'if errorlevel 1 exit /b %errorlevel%',
  'set VisualStudioVersion=17.0', 'set SkipVCEnvInit=1', 'set NumberOfCores=1',
  ('cd /d "' + (Join-Path $clone 'src/coreclr') + '"'),
  'call build-runtime.cmd -x64 -Release -component nativeaot -os guidexos -outputrid guidexos-x64',
  'exit /b %errorlevel%') | Set-Content -Encoding ASCII $batch
$ErrorActionPreference = 'Continue'
& cmd.exe /d /s /c ('"' + $batch + '"') *> (Join-Path $out 'native-build.log')
$nativeExit = $LASTEXITCODE
$packBatch = Join-Path $out 'pack-build.cmd'
@('@echo off', ('call "' + $vcvars + '" >nul'), 'if errorlevel 1 exit /b %errorlevel%',
  ('"C:\mingw64\bin\cmake.exe" --build "' +
    (Join-Path $clone 'artifacts/obj/coreclr/guidexos.x64.Release') +
    '" --target Runtime.WorkstationGC bootstrapper Runtime.VxsortDisabled standalonegc-disabled zlibstatic.lib -j 2'),
  'exit /b %errorlevel%') | Set-Content -Encoding ASCII $packBatch
& cmd.exe /d /s /c ('"' + $packBatch + '"') *> (Join-Path $out 'pack-build.log')
$packExit = $LASTEXITCODE
$ErrorActionPreference = 'Stop'
$project = Join-Path $clone 'src/coreclr/tools/aot/ILCompiler/ILCompiler.csproj'
$ilcExit = $null
if (Test-Path -LiteralPath $project) {
    $ilcOut = Join-Path $out 'ilc'
    $argsList = @('build', $project, '-c','Release','-v:minimal',
      '/p:DotNetBuildSourceOnly=true','/p:TargetArchitecture=x64','/p:BuildArchitecture=x64',
      '/p:HostOS=windows','/p:TargetOS=windows','/p:PackageRID=win-x64',
      '/p:RuntimeIdentifier=win-x64','/p:PublishAot=false','/p:PublishReadyToRun=false',
      '/p:PublishSingleFile=false','/p:SelfContained=true','/p:UseAppHost=true',
      '/p:NativeAotSupported=true','/p:NETCoreAppToolCurrent=net9.0',
      "/p:RuntimeBinDir=$ilcOut\", "/p:CoreCLRArtifactsPath=$HostTools\")
    Push-Location $clone
    try {
        $ErrorActionPreference = 'Continue'
        & dotnet @argsList *> (Join-Path $out 'ilc-build.log')
        $ilcExit = $LASTEXITCODE
    } finally { $ErrorActionPreference = 'Stop'; Pop-Location }
}
[ordered]@{ runtimeCommit = $record.commit; clone = $clone; nativeExit = $nativeExit; packExit = $packExit
    ilcExit = $ilcExit; registrationOverlay = $overlay
    note = 'Native build includes staged descriptor checks. COFF integration is not enabled.' } |
    ConvertTo-Json | Set-Content -Encoding utf8 (Join-Path $out 'build-results.json')
