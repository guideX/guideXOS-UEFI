[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)][string]$NuGetFeed,
    [Parameter(Mandatory = $true)][string]$RuntimeSourceRoot,
    [string]$OutputRoot = '',
    [string]$DotNetExecutable = ''
)

$ErrorActionPreference = 'Stop'
Set-StrictMode -Version Latest

$root = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$runtimeRoot = [IO.Path]::GetFullPath($RuntimeSourceRoot)
$feed = (Resolve-Path -LiteralPath $NuGetFeed).Path
if ([string]::IsNullOrWhiteSpace($OutputRoot)) {
    $OutputRoot = Join-Path $root 'out\dotnet\phase23-hosted-gc-eh-fixture'
}
$OutputRoot = [IO.Path]::GetFullPath($OutputRoot)
if (Test-Path -LiteralPath $OutputRoot) {
    throw "Refusing to overwrite hosted GC/EH fixture evidence: $OutputRoot"
}
if (-not (Test-Path -LiteralPath $runtimeRoot -PathType Container)) {
    throw "Pinned runtime source checkout is absent: $runtimeRoot"
}
$runtimeCommitBefore = (& git -C $runtimeRoot rev-parse HEAD).Trim()
if ($LASTEXITCODE -ne 0 -or $runtimeCommitBefore -ne '9d5a6a9aa463d6d10b0b0ba6d5982cc82f363dc3') {
    throw "Unexpected pinned runtime source identity: $runtimeRoot ($runtimeCommitBefore)"
}
$runtimeStatusBefore = @(& git -C $runtimeRoot status --porcelain)
if ($LASTEXITCODE -ne 0) { throw "Unable to read pinned runtime status: $runtimeRoot" }
$runtimeStatusTextBefore = [string]::Join("`n", $runtimeStatusBefore)

$project = Join-Path $root 'Tests\NativeAotUnwind\GcEhFixture\guideXOS.NativeAotGcEhFixture.csproj'
$program = Join-Path (Split-Path -Parent $project) 'Program.cs'
$runtimePackage = Join-Path $feed 'runtime.win-x64.microsoft.dotnet.ilcompiler.9.0.0.nupkg'
$compilerPackage = Join-Path $feed 'microsoft.dotnet.ilcompiler.9.0.0.nupkg'
foreach ($path in @($project, $program, $runtimePackage, $compilerPackage)) {
    if (-not (Test-Path -LiteralPath $path -PathType Leaf)) {
        throw "Required hosted NativeAOT fixture input is absent: $path"
    }
}

if ([string]::IsNullOrWhiteSpace($DotNetExecutable)) {
    $dotnetCommand = Get-Command dotnet.exe -ErrorAction Stop
    $DotNetExecutable = $dotnetCommand.Source
}
$DotNetExecutable = (Resolve-Path -LiteralPath $DotNetExecutable).Path
$sdkVersion = (& $DotNetExecutable --version).Trim()
if ($LASTEXITCODE -ne 0) { throw "Unable to query selected .NET SDK: $DotNetExecutable" }
$dotnetRoot = Split-Path -Parent $DotNetExecutable
$runtimeGraph = Join-Path $dotnetRoot "sdk\$sdkVersion\RuntimeIdentifierGraph.json"
if (-not (Test-Path -LiteralPath $runtimeGraph -PathType Leaf)) {
    throw "The selected SDK runtime graph is absent: $runtimeGraph"
}

$vsRoot = 'C:\Program Files\Microsoft Visual Studio\18\Community\VC\Tools\MSVC'
$linker = Get-ChildItem -LiteralPath $vsRoot -Filter link.exe -File -Recurse |
    Where-Object { $_.FullName -match '\\Hostx64\\x64\\link\.exe$' } |
    Sort-Object FullName -Descending | Select-Object -First 1
$libCreator = Get-ChildItem -LiteralPath $vsRoot -Filter lib.exe -File -Recurse |
    Where-Object { $_.FullName -match '\\Hostx64\\x64\\lib\.exe$' } |
    Sort-Object FullName -Descending | Select-Object -First 1
if ($null -eq $linker -or $null -eq $libCreator) {
    throw 'The hosted fixture requires the Visual Studio x64 link tools.'
}
$vcvars = 'C:\Program Files\Microsoft Visual Studio\18\Community\VC\Auxiliary\Build\vcvars64.bat'
if (-not (Test-Path -LiteralPath $vcvars -PathType Leaf)) {
    throw "The Visual Studio x64 environment script is absent: $vcvars"
}

$publishDirectory = Join-Path $OutputRoot 'publish'
$baseIntermediate = Join-Path $OutputRoot 'obj'
$outputPath = Join-Path $OutputRoot 'bin'
$mapPath = Join-Path $OutputRoot 'gc-eh-fixture.map'
$packagesPath = Join-Path $OutputRoot 'nuget-cache'
$nugetConfig = Join-Path $OutputRoot 'NuGet.Config'
$recordPath = Join-Path $OutputRoot 'gc-eh-fixture-build.json'
New-Item -ItemType Directory -Force -Path $OutputRoot, $publishDirectory | Out-Null

$escapedFeed = [System.Security.SecurityElement]::Escape($feed)
$globalNuGetCache = Join-Path $env:USERPROFILE '.nuget\packages'
if (-not (Test-Path -LiteralPath $globalNuGetCache -PathType Container)) {
    throw "Global package cache is absent: $globalNuGetCache"
}
$escapedGlobalCache = [System.Security.SecurityElement]::Escape((Resolve-Path $globalNuGetCache).Path)
$config = "<?xml version=`"1.0`" encoding=`"utf-8`"?><configuration><packageSources><clear/><add key=`"fixture-cache`" value=`"$escapedFeed`"/><add key=`"nuget.org`" value=`"https://api.nuget.org/v3/index.json`" protocolVersion=`"3`"/><add key=`"global-cache`" value=`"$escapedGlobalCache`"/></packageSources><packageSourceMapping><packageSource key=`"fixture-cache`"><package pattern=`"Microsoft.DotNet.ILCompiler`"/><package pattern=`"runtime.win-x64.Microsoft.DotNet.ILCompiler`"/></packageSource><packageSource key=`"nuget.org`"><package pattern=`"Microsoft.NETCore.App.Runtime.*`"/><package pattern=`"Microsoft.AspNetCore.App.Runtime.*`"/><package pattern=`"Microsoft.WindowsDesktop.App.Runtime.*`"/><package pattern=`"Microsoft.NETCore.App.Ref`"/><package pattern=`"Microsoft.AspNetCore.App.Ref`"/><package pattern=`"Microsoft.WindowsDesktop.App.Ref`"/><package pattern=`"Microsoft.NET.ILLink.Tasks`"/><package pattern=`"Microsoft.NETCore.App.Host.*`"/></packageSource><packageSource key=`"global-cache`"><package pattern=`"*`"/></packageSource></packageSourceMapping></configuration>"
[IO.File]::WriteAllText($nugetConfig, $config, [Text.UTF8Encoding]::new($false))

$common = @(
    '-p:Phase23Guidexos=false',
    '-p:RuntimeIdentifier=win-x64',
    '-p:RuntimeFrameworkVersion=9.0.0',
    '-p:TargetLatestRuntimePatch=false',
    '-p:UseAppHost=false',
    '-p:PublishAot=true',
    '-p:SelfContained=true',
    '-p:IlcUseEnvironmentalTools=true',
    '-p:UseSharedCompilation=false',
    "-p:Phase23LinkMap=$mapPath",
    "-p:CppLinker=$($linker.FullName)",
    "-p:CppLibCreator=$($libCreator.FullName)",
    "-p:BaseIntermediateOutputPath=$baseIntermediate/",
    "-p:OutputPath=$outputPath/",
    "-p:PublishDir=$publishDirectory/",
    "-p:RestorePackagesPath=$packagesPath",
    "-p:RuntimeIdentifierGraphPath=$runtimeGraph",
    '-v:minimal'
)

$restoreLog = Join-Path $OutputRoot 'restore.log'
$restoreArgs = @('restore', $project, '--configfile', $nugetConfig, '--force-evaluate', '--no-cache') + $common
$restoreCommand = Join-Path $OutputRoot 'restore.cmd'
$restoreCommandLine = (@($DotNetExecutable) + $restoreArgs | ForEach-Object { '"' + ([string]$_).Replace('"', '""') + '"' }) -join ' '
$restoreBatch = @('@echo off', ('call "{0}" x64 >nul' -f $vcvars), 'if errorlevel 1 exit /b %errorlevel%', $restoreCommandLine, 'exit /b %errorlevel%')
[IO.File]::WriteAllLines($restoreCommand, $restoreBatch, [Text.Encoding]::ASCII)
$restoreOutput = & cmd.exe /d /s /c ('"{0}"' -f $restoreCommand) 2>&1
$restoreExitCode = $LASTEXITCODE
$restoreOutput | Tee-Object -FilePath $restoreLog
if ($restoreExitCode -ne 0) { throw "Hosted NativeAOT fixture restore failed with exit code $restoreExitCode." }

$publishLog = Join-Path $OutputRoot 'publish.log'
$publishArgs = @('publish', $project, '--no-restore') + $common
$publishCommand = Join-Path $OutputRoot 'publish.cmd'
$publishCommandLine = (@($DotNetExecutable) + $publishArgs | ForEach-Object { '"' + ([string]$_).Replace('"', '""') + '"' }) -join ' '
$publishBatch = @('@echo off', ('call "{0}" x64 >nul' -f $vcvars), 'if errorlevel 1 exit /b %errorlevel%', $publishCommandLine, 'exit /b %errorlevel%')
[IO.File]::WriteAllLines($publishCommand, $publishBatch, [Text.Encoding]::ASCII)
$publishOutput = & cmd.exe /d /s /c ('"{0}"' -f $publishCommand) 2>&1
$publishExitCode = $LASTEXITCODE
$publishOutput | Tee-Object -FilePath $publishLog
if ($publishExitCode -ne 0) { throw "Hosted NativeAOT fixture publish failed with exit code $publishExitCode." }

$artifact = Get-ChildItem -LiteralPath $publishDirectory -Filter '*.exe' -File | Select-Object -First 1
$nativeObject = Join-Path $baseIntermediate 'x64\Release\net9.0\win-x64\native\guideXOS.NativeAotGcEhFixture.obj'
$ilcMap = Join-Path $baseIntermediate 'x64\Release\net9.0\win-x64\native\guideXOS.NativeAotGcEhFixture.map.xml'
foreach ($path in @($artifact.FullName, $nativeObject, $ilcMap, $mapPath)) {
    if (-not (Test-Path -LiteralPath $path -PathType Leaf)) {
        throw "Expected hosted NativeAOT fixture evidence is absent: $path"
    }
}

$runtimeStatusAfter = @(& git -C $runtimeRoot status --porcelain)
if ($LASTEXITCODE -ne 0) { throw "Unable to recheck pinned runtime status: $runtimeRoot" }
if ([string]::Join("`n", $runtimeStatusAfter) -cne $runtimeStatusTextBefore) {
    throw 'Pinned runtime checkout status changed during fixture generation; evidence is retained for inspection.'
}
$record = [ordered]@{
    schema = 1
    fixture = 'guideXOS.NativeAotGcEhFixture'
    generatedBy = 'Tools/Phase23/build_hosted_gc_eh_fixture.ps1'
    buildInfraSourceCommit = (& git -C $root rev-parse HEAD).Trim()
    managedSources = [ordered]@{
        projectSha256 = (Get-FileHash -LiteralPath $project -Algorithm SHA256).Hash
        programSha256 = (Get-FileHash -LiteralPath $program -Algorithm SHA256).Hash
    }
    toolchain = [ordered]@{
        dotnetVersion = $sdkVersion
        linker = $linker.FullName
        libraryCreator = $libCreator.FullName
    }
    runtimeSource = [ordered]@{
        path = $runtimeRoot
        commit = $runtimeCommitBefore
        preexistingStatusEntries = $runtimeStatusBefore.Count
        unchangedDuringBuild = $true
    }
    target = 'win-x64'
    targetOs = 'windows'
    packageFeed = $feed
    packageHashes = [ordered]@{
        ilCompiler = (Get-FileHash -LiteralPath $compilerPackage -Algorithm SHA256).Hash
        windowsRuntimePack = (Get-FileHash -LiteralPath $runtimePackage -Algorithm SHA256).Hash
    }
    nativeObject = [ordered]@{
        path = $nativeObject
        length = (Get-Item -LiteralPath $nativeObject).Length
        sha256 = (Get-FileHash -LiteralPath $nativeObject -Algorithm SHA256).Hash
    }
    ilcMapXml = [ordered]@{
        path = $ilcMap
        length = (Get-Item -LiteralPath $ilcMap).Length
        sha256 = (Get-FileHash -LiteralPath $ilcMap -Algorithm SHA256).Hash
    }
    artifact = [ordered]@{
        path = $artifact.FullName
        length = $artifact.Length
        sha256 = (Get-FileHash -LiteralPath $artifact.FullName -Algorithm SHA256).Hash
    }
    linkerMap = [ordered]@{
        path = $mapPath
        length = (Get-Item -LiteralPath $mapPath).Length
        sha256 = (Get-FileHash -LiteralPath $mapPath -Algorithm SHA256).Hash
    }
    managedExecution = $false
    scope = 'Hosted Windows COFF code-manager consumer fixture only; not GUIDEXOS target or kernel evidence.'
}
$record | ConvertTo-Json -Depth 10 | Set-Content -LiteralPath $recordPath -Encoding UTF8
Write-Output (Get-Content -LiteralPath $recordPath -Raw)
