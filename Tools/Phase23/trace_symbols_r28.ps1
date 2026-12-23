[CmdletBinding()]
param(
    [Parameter(Mandatory=$true)][string]$CoffObject,
    [Parameter(Mandatory=$true)][string]$BootstrapObject,
    [Parameter(Mandatory=$true)][string]$OutputRoot
)
$ErrorActionPreference = 'Stop'
$out = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($OutputRoot)
if (Test-Path -LiteralPath $out) { throw 'Output already exists' }
New-Item -ItemType Directory -Path $out | Out-Null
$vcvars = 'C:\Program Files\Microsoft Visual Studio\18\Community\VC\Auxiliary\Build\vcvars64.bat'
$batch = Join-Path $out 'symbols.cmd'
@('@echo off', ('call "' + $vcvars + '" x64 >nul'), 'if errorlevel 1 exit /b %errorlevel%',
  ('dumpbin /nologo /symbols "' + $CoffObject + '" > "' + (Join-Path $out 'coff-symbols.txt') + '"'),
  'if errorlevel 1 exit /b %errorlevel%',
  ('dumpbin /nologo /symbols "' + $BootstrapObject + '" > "' + (Join-Path $out 'bootstrap-symbols.txt') + '"'),
  'exit /b %errorlevel%') | Set-Content -Encoding ASCII $batch
& cmd.exe /d /s /c ('"' + $batch + '"')
if ($LASTEXITCODE) { throw 'Symbol inspection failed' }
@('COFF object', (Select-String -Path (Join-Path $out 'coff-symbols.txt') -Pattern 'RtlVirtualUnwind|ProbePrepareCoff|ProbeBoundedDisplay|ProbePublishCoff' | ForEach-Object Line),
  'Bootstrap object', (Select-String -Path (Join-Path $out 'bootstrap-symbols.txt') -Pattern 'RhRegisterOSModule' | ForEach-Object Line)) |
    Set-Content -Encoding utf8 (Join-Path $out 'symbol-provenance.log')
