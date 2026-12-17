param([Parameter(Mandatory=$true)][string]$OutputRoot)
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
$out = [IO.Path]::GetFullPath($OutputRoot)
if (Test-Path -LiteralPath $out) { throw "Output already exists: $out" }
New-Item -ItemType Directory -Path $out | Out-Null
$compiler = (Get-Command g++.exe -ErrorAction Stop).Source
foreach ($name in @('loader_image_contract_tests', 'r21_stack_contract_tests')) {
    foreach ($configuration in @('debug', 'release')) {
        $flags = if ($configuration -eq 'debug') { @('-O0','-g') } else { @('-O2','-DNDEBUG') }
        $source = Join-Path $PSScriptRoot ($name + '.cpp')
        $exe = Join-Path $out ($name + '-' + $configuration + '.exe')
        & $compiler -std=c++17 -Wall -Wextra -Werror @flags $source -o $exe
        if ($LASTEXITCODE -ne 0) { throw "Compile failed: $name $configuration" }
        & $exe
        if ($LASTEXITCODE -ne 0) { throw "Test failed: $name $configuration" }
    }
}
