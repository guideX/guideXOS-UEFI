[CmdletBinding()]
param(
    [Parameter(Mandatory=$true)][string]$Fixture,
    [Parameter(Mandatory=$true)][string]$Map,
    [Parameter(Mandatory=$true)][string]$OutputRoot
)
$ErrorActionPreference = 'Stop'
$fixturePath = (Resolve-Path -LiteralPath $Fixture).Path
$out = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($OutputRoot)
if (Test-Path -LiteralPath $out) { throw 'Output already exists' }
New-Item -ItemType Directory -Path $out | Out-Null
$mapPath = (Resolve-Path -LiteralPath $Map).Path
$auditText = & python (Join-Path $PSScriptRoot 'audit_unwind_r28.py') $fixturePath --map $mapPath
if ($LASTEXITCODE) { throw 'Fixture audit failed' }
$audit = $auditText | ConvertFrom-Json
$managed = $audit.ranges.__managedcode
$unbox = $audit.ranges.__unbox
$rangeArgs = @($managed[0], ($managed[1]-$managed[0]), $unbox[0], ($unbox[1]-$unbox[0]))
$source = (Resolve-Path (Join-Path $PSScriptRoot '../../Tests/NativeAotUnwind/authentic_unwind_r28.cpp')).Path
$vcvars = 'C:\Program Files\Microsoft Visual Studio\18\Community\VC\Auxiliary\Build\vcvars64.bat'
foreach ($config in @('Debug','Release')) {
    $flags = if ($config -eq 'Debug') { '/Od /Zi /MDd' } else { '/O2 /DNDEBUG /MD' }
    $exe = Join-Path $out "unwind-$config.exe"
    $batch = Join-Path $out "build-$config.cmd"
    @('@echo off', ('call "' + $vcvars + '" x64 >nul'), 'if errorlevel 1 exit /b %errorlevel%',
      ('cd /d "' + $out + '"'),
      ('cl /nologo /std:c++17 /EHsc /W4 ' + $flags + ' /Fe:"' + $exe + '" "' + $source + '" ntdll.lib'),
      'exit /b %errorlevel%') | Set-Content -Encoding ASCII -LiteralPath $batch
    $ErrorActionPreference = 'Continue'
    & cmd.exe /d /s /c ('"' + $batch + '"') *> (Join-Path $out "build-$config.log")
    $buildExit = $LASTEXITCODE
    $ErrorActionPreference = 'Stop'
    if ($buildExit) { throw "Compile failed $config ($buildExit)" }
    & $exe $fixturePath @rangeArgs | Tee-Object -FilePath (Join-Path $out "run-$config.log")
    if ($LASTEXITCODE) { throw "Comparison failed $config ($LASTEXITCODE)" }
}
$auditText | Set-Content -Encoding UTF8 (Join-Path $out 'fixture-audit.json')
