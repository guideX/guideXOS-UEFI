[CmdletBinding()]
param(
    [Parameter(Mandatory=$true)][string]$OutputRoot,
    [ValidateSet('bits','transaction','pe')][string]$Suite = 'bits'
)
$ErrorActionPreference = 'Stop'
$out = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($OutputRoot)
if (Test-Path -LiteralPath $out) { throw "Output exists: $out" }
New-Item -ItemType Directory -Path $out | Out-Null
$root = (Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
$name = switch ($Suite) {
    'bits' { 'bounded_gc_bits_r27_tests.cpp' }
    'transaction' { 'registration_transaction_r27_tests.cpp' }
    'pe' { 'pe_registration_r27_tests.cpp' }
}
$source = Join-Path $root "Tests/NativeAotUnwind/$name"
$vcvars = 'C:\Program Files\Microsoft Visual Studio\18\Community\VC\Auxiliary\Build\vcvars64.bat'
foreach ($config in @('Debug','Release')) {
    $flags = if ($config -eq 'Debug') { '/Od /Zi /MDd' } else { '/O2 /DNDEBUG /MD' }
    $exe = Join-Path $out "gc-bits-$config.exe"
    $batch = Join-Path $out "run-$config.cmd"
    @('@echo off', ('call "' + $vcvars + '" x64 >nul'), 'if errorlevel 1 exit /b %errorlevel%',
      ('cd /d "' + $out + '"'), ('cl /nologo /std:c++17 /W4 /WX /EHsc ' + $flags + ' /Fe:"' + $exe + '" "' + $source + '"'),
      'if errorlevel 1 exit /b %errorlevel%', ('"' + $exe + '"'), 'exit /b %errorlevel%') |
        Set-Content -LiteralPath $batch -Encoding ASCII
    & cmd.exe /d /s /c ('"' + $batch + '"') 2>&1 | Tee-Object (Join-Path $out "tests-$config.log")
    if ($LASTEXITCODE) { throw "GC bit reader tests failed: $config" }
}
