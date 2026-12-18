[CmdletBinding()]
param(
    [Parameter(Mandatory=$true)][string]$R18Root,
    [Parameter(Mandatory=$true)][string]$Overlay,
    [Parameter(Mandatory=$true)][string]$OutputRoot
)
$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest
$runtime = (Resolve-Path (Join-Path $R18Root 'out/rt')).Path
$source = Join-Path $runtime 'src/coreclr/nativeaot/Runtime'
$build = Join-Path $runtime 'artifacts/obj/coreclr/guidexos.x64.Release'
$out = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($OutputRoot)
if (Test-Path -LiteralPath $out) { throw "Output exists: $out" }
if ((& git -C $runtime rev-parse HEAD).Trim() -ne '9d5a6a9aa463d6d10b0b0ba6d5982cc82f363dc3') { throw 'Runtime commit mismatch' }
$entry = @(Get-Content (Join-Path $build 'compile_commands.json') -Raw | ConvertFrom-Json | Where-Object {
    $_.file -like '*/RuntimeInstance.cpp' -and $_.output -like '*Runtime.WorkstationGC.dir*'
})
if ($entry.Count -ne 1) { throw 'Expected one workstation compile command' }
$overlayPath = (Resolve-Path $Overlay).Path
New-Item -ItemType Directory $out | Out-Null
$command = $entry[0].command
$command = $command.Replace($entry[0].file.Replace('/','\'), (Join-Path $overlayPath 'RuntimeInstance.cpp'))
if ($command -eq $entry[0].command) {
    $command = $command.Replace($entry[0].file, (Join-Path $overlayPath 'RuntimeInstance.cpp'))
}
if ($command -notlike "*$overlayPath*") { throw 'Source substitution failed' }
$command = [regex]::Replace($command, '/Fo\S+', ('/Fo"' + (Join-Path $out 'RuntimeInstance.cpp.obj') + '"'))
$command = [regex]::Replace($command, '/Fd\S+', ('/Fd"' + (Join-Path $out 'RuntimeInstance.pdb') + '"'))
$command += ' /I"' + $source + '" /I"' + $overlayPath + '"'
$vcvars = 'C:\Program Files\Microsoft Visual Studio\18\Community\VC\Auxiliary\Build\vcvars64.bat'
$batch = Join-Path $out 'compile.cmd'
@('@echo off', ('call "' + $vcvars + '" x64 >nul'), 'if errorlevel 1 exit /b %errorlevel%',
  ('cd /d "' + $out + '"'), $command, 'exit /b %errorlevel%') | Set-Content -Encoding ASCII $batch
& cmd.exe /d /s /c ('"' + $batch + '"') 2>&1 | Tee-Object (Join-Path $out 'compile.log')
if ($LASTEXITCODE -ne 0 -or !(Test-Path (Join-Path $out 'RuntimeInstance.cpp.obj'))) { throw 'Runtime compile failed' }
Get-FileHash (Join-Path $out 'RuntimeInstance.cpp.obj') -Algorithm SHA256
