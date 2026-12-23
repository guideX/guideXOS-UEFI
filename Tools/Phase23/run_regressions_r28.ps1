[CmdletBinding()]
param(
    [Parameter(Mandatory=$true)][string]$FixtureRoot,
    [Parameter(Mandatory=$true)][string]$OutputRoot,
    [ValidateSet('all','pe')][string]$Focus = 'all'
)
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
$out = $ExecutionContext.SessionState.Path.GetUnresolvedProviderPathFromPSPath($OutputRoot)
if (Test-Path -LiteralPath $out) { throw 'Output already exists' }
New-Item -ItemType Directory -Path $out | Out-Null
$fixture = Join-Path $FixtureRoot 'publish/guideXOS.NativeAotGcEhFixture.exe'
$saved = @{}
foreach ($key in @('PE_CONTRACT_DLL','PE_CONTRACT_FIXTURE','PE_CONTRACT_HOSTED','PYTHONDONTWRITEBYTECODE')) {
    $saved[$key] = [Environment]::GetEnvironmentVariable($key,'Process')
}
$results = [ordered]@{}
try {
    $env:PYTHONDONTWRITEBYTECODE = '1'
    $cl = 'C:\Program Files\Microsoft Visual Studio\18\Community\VC\Tools\MSVC\14.52.37025\bin\Hostx64\x64\cl.exe'
    $link = Join-Path (Split-Path $cl) 'link.exe'
    $obj = Join-Path $out 'native-fixture.obj'
    $native = Join-Path $out 'native-relocation-fixture.exe'
    & $cl /nologo /c /Od /GS- /Zl "/Fo$obj" (Join-Path $root 'Tests/PeContract/native_relocation_fixture.c')
    if ($LASTEXITCODE) { throw 'Native fixture compilation failed' }
    & $link /nologo /nodefaultlib /entry:FixtureEntry /subsystem:native /machine:x64 /fixed:no /dynamicbase /nxcompat /base:0x0000000180000000 /incremental:no /Brepro "/out:$native" $obj
    if ($LASTEXITCODE) { throw 'Native fixture link failed' }
    $env:PE_CONTRACT_FIXTURE = $native
    $env:PE_CONTRACT_HOSTED = $fixture
    foreach ($config in @('debug','release')) {
        $flags = if ($config -eq 'debug') { @('-O0','-g') } else { @('-O2','-DNDEBUG') }
        $dll = Join-Path $out "pe-$config.dll"
        & g++.exe -std=c++17 -Wall -Wextra -Werror @flags -shared -static-libgcc -static-libstdc++ (Join-Path $root 'Tools/PeContract/pe_contract_bridge.cpp') -o $dll *> (Join-Path $out "r23-build-$config.log")
        $results["r23-build-$config"] = $LASTEXITCODE
        if (!$LASTEXITCODE) {
            $env:PE_CONTRACT_DLL = $dll
            & python (Join-Path $root 'Tests/PeContract/test_pe_contract.py') *> (Join-Path $out "r23-$config.log")
            $results["r23-$config"] = $LASTEXITCODE
        }
    }
    $jobs = @(
        @{ Name='r24'; Script='run_registration_r24_tests.ps1'; Options=@{ Fixture=$native } },
        @{ Name='r25'; Script='run_registration_r25_tests.ps1'; Options=@{} },
        @{ Name='eh25'; Script='run_bounded_eh_r25_tests.ps1'; Options=@{ FixtureRoot=$FixtureRoot } },
        @{ Name='r26'; Script='run_r26_gc_envelope_gap.ps1'; Options=@{} },
        @{ Name='bits27'; Script='run_bounded_gc_r27_tests.ps1'; Options=@{ Suite='bits' } },
        @{ Name='transaction27'; Script='run_bounded_gc_r27_tests.ps1'; Options=@{ Suite='transaction' } },
        @{ Name='pe27'; Script='run_bounded_gc_r27_tests.ps1'; Options=@{ Suite='pe' } },
        @{ Name='consumer27'; Script='run_gc_eh_consumer_tests.ps1'; Options=@{ FixtureRoot=$FixtureRoot } }
    )
    foreach ($job in $jobs) {
        if ($Focus -eq 'pe' -and $job.Name -ne 'r24') { continue }
        try {
            $options = $job.Options
            & (Join-Path $PSScriptRoot $job.Script) @options -OutputRoot (Join-Path $out $job.Name) *> (Join-Path $out ($job.Name + '.log'))
            $results[$job.Name] = 0
        } catch {
            $results[$job.Name] = 1
            $_ | Out-File -Append (Join-Path $out ($job.Name + '.log'))
        }
    }
    foreach ($suite in $(if ($Focus -eq 'all') { @('ManagedArtifacts','Phase19BuildPrerequisites','Phase22BuildPrerequisites') })) {
        & python -m unittest discover -s (Join-Path $root "Tests/$suite") *> (Join-Path $out "$suite.log")
        $results[$suite] = $LASTEXITCODE
    }
} finally {
    foreach ($key in $saved.Keys) { [Environment]::SetEnvironmentVariable($key,$saved[$key],'Process') }
    $results | ConvertTo-Json | Set-Content -Encoding utf8 (Join-Path $out 'results.json')
}
if (@($results.Values | Where-Object { $_ -ne 0 }).Count) { throw 'Some regressions failed; see results.json' }
