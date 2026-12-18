[CmdletBinding()]
param(
    [Parameter(Mandatory=$true)][string]$RuntimeCompileCommand,
    [Parameter(Mandatory=$true)][string]$Overlay,
    [Parameter(Mandatory=$true)][string]$OutputRoot
)
$ErrorActionPreference='Stop'
$out=$ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($OutputRoot)
if(Test-Path -LiteralPath $out) { throw "Output exists: $out" }
$root=(Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
$overlayPath=(Resolve-Path -LiteralPath $Overlay).Path
$patch=Get-Content (Join-Path $root 'Tools/Phase23/runtime-overlay/p23r7_runtime.patch')
$start=[Array]::IndexOf($patch,'+++ b/src/coreclr/nativeaot/Runtime/guidexos/PalRedhawkStackBounds.cpp')
if($start -lt 0) { throw 'Missing source in patch' }
$lines=@()
for($i=$start+2;$i -lt $patch.Length -and $patch[$i] -notmatch '^--- ';$i++) {
    if($patch[$i].StartsWith('+')) { $lines+= $patch[$i].Substring(1) }
}
New-Item -ItemType Directory $out | Out-Null
$source=Join-Path $out 'PalRedhawkStackBounds.cpp'
[IO.File]::WriteAllLines($source,[string[]]$lines,[Text.UTF8Encoding]::new($false))
$object=Join-Path $out 'artifacts/obj/coreclr/guidexos.x64.Release/nativeaot/Runtime/Full/CMakeFiles/Runtime.WorkstationGC.dir/__/guidexos/PalRedhawkStackBounds.cpp.obj'
New-Item -ItemType Directory -Force (Split-Path $object) | Out-Null
$batch=Get-Content -LiteralPath $RuntimeCompileCommand -Raw
$oldSource=Join-Path $overlayPath 'RuntimeInstance.cpp'
if(!$batch.Contains($oldSource)) { throw 'Source substitution failed' }
$batch=$batch.Replace($oldSource,$source)
$batch=[regex]::Replace($batch,'/Fo"[^"]+"',('/Fo"'+$object+'"'))
$batch=[regex]::Replace($batch,'/Fd"[^"]+"',('/Fd"'+(Join-Path $out 'stack.pdb')+'"'))
$oldOut=Split-Path (Resolve-Path -LiteralPath $RuntimeCompileCommand).Path
$batch=$batch.Replace($oldOut,$out)
$cmd=Join-Path $out 'compile.cmd'
[IO.File]::WriteAllText($cmd,$batch,[Text.Encoding]::ASCII)
& cmd.exe /d /s /c ('"'+$cmd+'"') *> (Join-Path $out 'compile.log')
if($LASTEXITCODE -or !(Test-Path -LiteralPath $object)) { throw 'Target stack object compile failed' }
$testOut=Join-Path $out 'hosted'
& "$PSHOME/pwsh.exe" -NoProfile -File (Join-Path $root 'Tools/Phase23/run_stack_bounds_unsupported_tests.ps1') -SourceRoot $out -OutputRoot $testOut *> (Join-Path $out 'test.log')
if($LASTEXITCODE) { throw 'Stack bounds test failed' }
