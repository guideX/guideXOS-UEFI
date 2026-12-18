[CmdletBinding()]
param([Parameter(Mandatory=$true)][string]$OutputRoot)
$ErrorActionPreference = 'Stop'
$out = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($OutputRoot)
if (Test-Path -LiteralPath $out) { throw "Output exists: $out" }
New-Item -ItemType Directory -Path $out | Out-Null
$root = (Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
$source = Join-Path $root 'Tests/NativeAotUnwind/code_registration_r25_tests.cpp'
$vcvars = 'C:\Program Files\Microsoft Visual Studio\18\Community\VC\Auxiliary\Build\vcvars64.bat'
foreach ($config in @('Debug','Release')) {
    $flags = if ($config -eq 'Debug') { '/Od /Zi /MDd' } else { '/O2 /DNDEBUG /MD' }
    $exe = Join-Path $out "registration-$config.exe"
    $batch = Join-Path $out "run-$config.cmd"
    @('@echo off', ('call "' + $vcvars + '" x64 >nul'), 'if errorlevel 1 exit /b %errorlevel%',
      ('cd /d "' + $out + '"'),
      ('cl /nologo /std:c++17 /W4 /WX /EHsc ' + $flags + ' /Fe:"' + $exe + '" "' + $source + '"'),
      'if errorlevel 1 exit /b %errorlevel%', ('"' + $exe + '"'), 'exit /b %errorlevel%') |
        Set-Content -LiteralPath $batch -Encoding ASCII
    & cmd.exe /d /s /c ('"' + $batch + '"') 2>&1 | Tee-Object (Join-Path $out "tests-$config.log")
    if ($LASTEXITCODE) { throw "Provider tests failed: $config" }
}
