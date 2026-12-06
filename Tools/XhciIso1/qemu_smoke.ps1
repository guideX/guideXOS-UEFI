[CmdletBinding()]
param(
    [string]$IsoPath = (Join-Path $PSScriptRoot '..\..\out\iso1\guideXOS-UEFI-XHCI-Diagnostic-ISO1-v1.1.iso'),
    [string]$QemuPath = 'C:\Program Files\qemu\qemu-system-x86_64.exe',
    [string]$FirmwarePath = 'C:\Program Files\qemu\share\edk2-x86_64-code.fd',
    [string]$VarsTemplatePath = 'C:\Program Files\qemu\share\edk2-i386-vars.fd',
    [string]$OutputDirectory = (Join-Path $PSScriptRoot '..\..\out\iso1\qualification-v1.1-final'),
    [int]$CaptureCount = 12,
    [int]$CaptureIntervalMilliseconds = 1000
)

$ErrorActionPreference = 'Stop'
$IsoPath = [System.IO.Path]::GetFullPath($IsoPath)
$QemuPath = [System.IO.Path]::GetFullPath($QemuPath)
$FirmwarePath = [System.IO.Path]::GetFullPath($FirmwarePath)
$VarsTemplatePath = [System.IO.Path]::GetFullPath($VarsTemplatePath)
$OutputDirectory = [System.IO.Path]::GetFullPath($OutputDirectory)
$PythonPath = (Get-Command python -ErrorAction SilentlyContinue).Source
$PngConverter = Join-Path $PSScriptRoot 'ppm_to_png.py'
if (-not $PythonPath -or -not (Test-Path -LiteralPath $PngConverter -PathType Leaf)) {
    throw 'QEMU screenshot conversion requires Python 3 and Tools/XhciIso1/ppm_to_png.py.'
}

foreach ($path in @($IsoPath, $QemuPath, $FirmwarePath, $VarsTemplatePath)) {
    if (-not (Test-Path -LiteralPath $path -PathType Leaf)) {
        throw "Required QEMU smoke-test input is missing: $path"
    }
}
if (-not (Test-Path -LiteralPath $OutputDirectory)) {
    New-Item -ItemType Directory -Path $OutputDirectory | Out-Null
}
if (Get-ChildItem -LiteralPath $OutputDirectory -Force | Select-Object -First 1) {
    throw "Refusing to overwrite existing qualification files in $OutputDirectory"
}

$isoHash = (Get-FileHash -LiteralPath $IsoPath -Algorithm SHA256).Hash.ToUpperInvariant()
$firmwareHash = (Get-FileHash -LiteralPath $FirmwarePath -Algorithm SHA256).Hash.ToUpperInvariant()
$varsTemplateHash = (Get-FileHash -LiteralPath $VarsTemplatePath -Algorithm SHA256).Hash.ToUpperInvariant()
$qemuHash = (Get-FileHash -LiteralPath $QemuPath -Algorithm SHA256).Hash.ToUpperInvariant()
$QemuLicensePath = Join-Path (Split-Path -Parent $FirmwarePath) 'edk2-licenses.txt'
$QemuLicenseHash = if (Test-Path -LiteralPath $QemuLicensePath -PathType Leaf) {
    (Get-FileHash -LiteralPath $QemuLicensePath -Algorithm SHA256).Hash.ToUpperInvariant()
} else { $null }
$qemuVersion = (& $QemuPath --version 2>&1 | Out-String).Trim()

function Get-FreeTcpPort {
    $listener = [System.Net.Sockets.TcpListener]::new([System.Net.IPAddress]::Loopback, 0)
    $listener.Start()
    try { return $listener.LocalEndpoint.Port }
    finally { $listener.Stop() }
}

function Read-AvailableText([System.IO.Stream]$Stream) {
    $buffer = New-Object byte[] 8192
    $builder = [System.Text.StringBuilder]::new()
    while ($Stream.DataAvailable) {
        $read = $Stream.Read($buffer, 0, $buffer.Length)
        if ($read -le 0) { break }
        [void]$builder.Append([System.Text.Encoding]::ASCII.GetString($buffer, 0, $read))
    }
    return $builder.ToString()
}

$monitorPort = Get-FreeTcpPort
$vncPort = Get-FreeTcpPort
while ($vncPort -lt 5901) { $vncPort = Get-FreeTcpPort }
$vncDisplay = $vncPort - 5900
$monitorAddress = "127.0.0.1:$monitorPort"
$vncAddress = "127.0.0.1:$vncDisplay"
$stdoutLog = Join-Path $OutputDirectory 'qemu.stdout.log'
$stderrLog = Join-Path $OutputDirectory 'qemu.stderr.log'
$varsPath = Join-Path $OutputDirectory 'ovmf-vars-test.fd'
Copy-Item -LiteralPath $VarsTemplatePath -Destination $varsPath
$qemuArgs = @(
    '-machine', 'q35',
    '-m', '512M',
    '-device', 'qemu-xhci',
    '-drive', "if=pflash,format=raw,unit=0,readonly=on,file=$FirmwarePath",
    '-drive', "if=pflash,format=raw,unit=1,file=$varsPath",
    '-drive', "file=$IsoPath,media=cdrom,readonly=on,format=raw",
    '-boot', 'order=d',
    '-snapshot',
    '-display', "vnc=$vncAddress",
    '-monitor', "tcp:$monitorAddress,server,nowait",
    '-no-reboot',
    '-no-shutdown'
)
$escapedArgs = $qemuArgs | ForEach-Object {
    if ($_ -match '[\s"]') { '"' + $_.Replace('"', '\"') + '"' } else { $_ }
}
$process = Start-Process -FilePath $QemuPath -ArgumentList ($escapedArgs -join ' ') `
    -WindowStyle Hidden -PassThru -RedirectStandardOutput $stdoutLog -RedirectStandardError $stderrLog
$client = $null
$stream = $null
$captures = [System.Collections.Generic.List[object]]::new()
$result = 'UNQUALIFIED'
$failure = $null

try {
    $deadline = [DateTime]::UtcNow.AddSeconds(25)
    while ([DateTime]::UtcNow -lt $deadline -and $null -eq $stream) {
        if ($process.HasExited) {
            throw "QEMU exited before opening its monitor (exit $($process.ExitCode))."
        }
        try {
            $client = [System.Net.Sockets.TcpClient]::new()
            $client.Connect([System.Net.IPAddress]::Loopback, $monitorPort)
            $stream = $client.GetStream()
            $stream.ReadTimeout = 1000
        } catch {
            if ($client) { $client.Dispose(); $client = $null }
            Start-Sleep -Milliseconds 200
        }
    }
    if ($null -eq $stream) { throw 'QEMU monitor did not open within 25 seconds.' }

    Start-Sleep -Milliseconds 500
    [void](Read-AvailableText $stream)
    $writer = [System.IO.StreamWriter]::new($stream, [System.Text.Encoding]::ASCII, 1024, $true)
    $writer.NewLine = "`n"
    $writer.AutoFlush = $true

    for ($index = 1; $index -le $CaptureCount; $index++) {
        $capturePath = Join-Path $OutputDirectory ('qemu-screen-{0:D2}.ppm' -f $index)
        $capturePathForQemu = $capturePath.Replace('\', '/')
        $writer.WriteLine("screendump $capturePathForQemu")
        Start-Sleep -Milliseconds $CaptureIntervalMilliseconds
        [void](Read-AvailableText $stream)
        $pngPath = [System.IO.Path]::ChangeExtension($capturePath, '.png')
        & $PythonPath $PngConverter $capturePath $pngPath | Out-Null
        if ($LASTEXITCODE -ne 0) { throw "Failed to convert QEMU screenshot: $capturePath" }
        $capture = [ordered]@{
            file = [System.IO.Path]::GetFileName($capturePath)
            png_file = [System.IO.Path]::GetFileName($pngPath)
            exists = Test-Path -LiteralPath $capturePath -PathType Leaf
            bytes = if (Test-Path -LiteralPath $capturePath -PathType Leaf) {
                (Get-Item -LiteralPath $capturePath).Length
            } else { 0 }
            sha256 = if (Test-Path -LiteralPath $capturePath -PathType Leaf) {
                (Get-FileHash -LiteralPath $capturePath -Algorithm SHA256).Hash.ToUpperInvariant()
            } else { $null }
            png_sha256 = if (Test-Path -LiteralPath $pngPath -PathType Leaf) {
                (Get-FileHash -LiteralPath $pngPath -Algorithm SHA256).Hash.ToUpperInvariant()
            } else { $null }
        }
        $captures.Add($capture)
        if ($process.HasExited) { break }
    }

    if (@($captures | Where-Object { $_.exists -and $_.bytes -gt 1024 }).Count -eq 0) {
        throw 'QEMU produced no readable screen capture.'
    }
    $result = 'PASS_BOOT_AND_SCREEN_CAPTURE'
} catch {
    $failure = $_.Exception.Message
} finally {
    if ($stream) {
        try {
            $writer.WriteLine('quit')
            Start-Sleep -Milliseconds 300
        } catch { }
    }
    if ($client) { $client.Dispose() }
    if ($process -and -not $process.HasExited) {
        Stop-Process -Id $process.Id -Force -ErrorAction SilentlyContinue
        $process.WaitForExit(5000) | Out-Null
    }
}

$report = [ordered]@{
    result = $result
    failure = $failure
    tested_utc = [DateTime]::UtcNow.ToString('o')
    iso_path = $IsoPath
    iso_sha256 = $isoHash
    qemu_executable = $QemuPath
    qemu_version = $qemuVersion
    qemu_executable_sha256 = $qemuHash
    ovmf_code_path = $FirmwarePath
    ovmf_code_sha256 = $firmwareHash
    ovmf_vars_template_path = $VarsTemplatePath
    ovmf_vars_template_sha256 = $varsTemplateHash
    ovmf_license_path = if ($QemuLicenseHash) { $QemuLicensePath } else { $null }
    ovmf_license_sha256 = $QemuLicenseHash
    ovmf_vars_test_copy_sha256_after = if (Test-Path -LiteralPath $varsPath) {
        (Get-FileHash -LiteralPath $varsPath -Algorithm SHA256).Hash.ToUpperInvariant()
    } else { $null }
    firmware_source = 'QEMU package edk2-x86_64-code.fd; see adjacent edk2-licenses.txt'
    machine = 'q35 with QEMU qemu-xhci device; no disk except read-only ISO CD-ROM'
    qemu_options = @('-snapshot', '-no-reboot', '-no-shutdown', 'loopback-only VNC and monitor')
    output = 'FAT EFI image boots the launcher, which starts the embedded probe and waits indefinitely for a key after return'
    screen_captures = $captures
    visual_confirmation = 'Pending manual inspection of captured PPM images'
    limitations = 'QEMU verifies this emulated boot path only; physical qualification remains pending'
}
$reportPath = Join-Path $OutputDirectory 'QEMU-SMOKE-REPORT.json'
$report | ConvertTo-Json -Depth 8 | Set-Content -LiteralPath $reportPath -Encoding UTF8
if ($failure) { throw "QEMU smoke test incomplete: $failure. Report: $reportPath" }
Write-Output (ConvertTo-Json -InputObject $report -Depth 8)
