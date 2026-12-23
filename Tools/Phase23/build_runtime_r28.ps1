[CmdletBinding()]
param(
    [Parameter(Mandatory=$true)][string]$RuntimeRoot,
    [Parameter(Mandatory=$true)][string]$OwnedRecord,
    [Parameter(Mandatory=$true)][string]$HostTools,
    [Parameter(Mandatory=$true)][string]$OutputRoot
)
$ErrorActionPreference = 'Stop'
$runtime = (Resolve-Path -LiteralPath $RuntimeRoot).Path
$hostPath = (Resolve-Path -LiteralPath $HostTools).Path
if (!(Test-Path -LiteralPath (Join-Path $hostPath 'jitinterface_x64.dll') -PathType Leaf)) {
    throw 'Host tools must contain jitinterface_x64.dll'
}
$out = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($OutputRoot)
if (Test-Path -LiteralPath $out) { throw 'Output already exists' }
if ((& git -C $runtime rev-parse HEAD).Trim() -ne '9d5a6a9aa463d6d10b0b0ba6d5982cc82f363dc3') {
    throw 'Unexpected runtime commit'
}
$owned = Get-Content -Raw -LiteralPath $OwnedRecord | ConvertFrom-Json -AsHashtable
foreach ($entry in $owned.GetEnumerator()) {
    if ((Get-FileHash -LiteralPath (Join-Path $runtime $entry.Key) -Algorithm SHA256).Hash -ne $entry.Value) {
        throw "Staged source mismatch: $($entry.Key)"
    }
}
New-Item -ItemType Directory -Path $out | Out-Null
$vcvars = 'C:\Program Files\Microsoft Visual Studio\18\Community\VC\Auxiliary\Build\vcvars64.bat'
$native = Join-Path $out 'native-build.cmd'
@('@echo off', ('call "' + $vcvars + '" >nul'), 'if errorlevel 1 exit /b %errorlevel%',
  'set VisualStudioVersion=17.0', 'set SkipVCEnvInit=1', 'set NumberOfCores=1',
  ('cd /d "' + (Join-Path $runtime 'src/coreclr') + '"'),
  'call build-runtime.cmd -x64 -Release -component nativeaot -os guidexos -outputrid guidexos-x64',
  'exit /b %errorlevel%') | Set-Content -Encoding ASCII $native
$ErrorActionPreference = 'Continue'
& cmd.exe /d /s /c ('"' + $native + '"') *> (Join-Path $out 'native-build.log')
$nativeExit = $LASTEXITCODE
$pack = Join-Path $out 'pack-build.cmd'
@('@echo off', ('call "' + $vcvars + '" >nul'), 'if errorlevel 1 exit /b %errorlevel%',
  ('"C:\mingw64\bin\cmake.exe" --build "' + (Join-Path $runtime 'artifacts/obj/coreclr/guidexos.x64.Release') +
    '" --target Runtime.WorkstationGC bootstrapper Runtime.VxsortDisabled standalonegc-disabled zlibstatic.lib -j 2'),
  'exit /b %errorlevel%') | Set-Content -Encoding ASCII $pack
& cmd.exe /d /s /c ('"' + $pack + '"') *> (Join-Path $out 'pack-build.log')
$packExit = $LASTEXITCODE
$project = Join-Path $runtime 'src/coreclr/tools/aot/ILCompiler/ILCompiler.csproj'
$ilcOut = Join-Path $out 'ilc'
$arguments = @('build', $project, '-c','Release','-v:minimal',
    '/p:DotNetBuildSourceOnly=true','/p:TargetArchitecture=x64','/p:BuildArchitecture=x64',
    '/p:HostOS=windows','/p:TargetOS=windows','/p:PackageRID=win-x64',
    '/p:RuntimeIdentifier=win-x64','/p:PublishAot=false','/p:PublishReadyToRun=false',
    '/p:PublishSingleFile=false','/p:SelfContained=true','/p:UseAppHost=true',
    '/p:NativeAotSupported=true','/p:NETCoreAppToolCurrent=net9.0',
    "/p:RuntimeBinDir=$ilcOut\", "/p:CoreCLRArtifactsPath=$hostPath\")
Push-Location $runtime
try {
    & dotnet @arguments *> (Join-Path $out 'ilc-build.log')
    $ilcExit = $LASTEXITCODE
} finally { Pop-Location; $ErrorActionPreference = 'Stop' }
$library = Join-Path $runtime 'artifacts/obj/coreclr/guidexos.x64.Release/nativeaot/Runtime/Full/Runtime.WorkstationGC.lib'
$ilc = Join-Path $ilcOut 'ilc-published/ilc.exe'
[ordered]@{ runtimeCommit = '9d5a6a9aa463d6d10b0b0ba6d5982cc82f363dc3'
    runtime = $runtime; hostTools = $hostPath; nativeExit = $nativeExit; packExit = $packExit; ilcExit = $ilcExit
    runtimeLibrary = $library; runtimeSha256 = $(if (Test-Path $library) { (Get-FileHash $library -Algorithm SHA256).Hash })
    ilc = $ilc; ilcSha256 = $(if (Test-Path $ilc) { (Get-FileHash $ilc -Algorithm SHA256).Hash })
    note = 'Focused native pack targets; managed framework inputs are not rebuilt by this script.' } |
    ConvertTo-Json | Set-Content -Encoding utf8 (Join-Path $out 'build-results.json')
if ($packExit -or $ilcExit) { throw 'Focused pack or ILC build failed' }
