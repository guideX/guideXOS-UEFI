param([Parameter(Mandatory=$true)][string]$OutputRoot)
$ErrorActionPreference = 'Stop'
$out = [IO.Path]::GetFullPath($OutputRoot)
if (Test-Path -LiteralPath $out) { throw "Output already exists: $out" }
New-Item -ItemType Directory -Path $out | Out-Null
$compiler = (Get-Command g++.exe -ErrorAction Stop).Source
foreach ($configuration in @('debug', 'release')) {
    $flags = if ($configuration -eq 'debug') { @('-O0','-g') } else { @('-O2','-DNDEBUG') }
    $exe = Join-Path $out ("elf-allocation-$configuration.exe")
    & $compiler -std=c++17 -Wall -Wextra -Werror @flags (Join-Path $PSScriptRoot 'elf_allocation_capture_tests.cpp') -o $exe
    if ($LASTEXITCODE -ne 0) { throw "Compilation failed: $configuration" }
    & $exe
    if ($LASTEXITCODE -ne 0) { throw "Test failed: $configuration" }
}
