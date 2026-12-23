param(
    [Parameter(Mandatory=$true)][string]$EvidenceDirectory,
    [Parameter(Mandatory=$true)][ValidateSet('installer','installed','restored')][string]$Boot
)
$ErrorActionPreference='Stop'
$root=(Resolve-Path -LiteralPath $EvidenceDirectory).Path
if ($root -ne 'D:\dev\UEFI_INSTALLER2_ARTIFACTS\guest') {
    throw 'Use the designated disposable qualification directory.'
}
$qac='D:\dev\QAC_RECOVERY1_CLI\GuideXOS.QAC.Cli.exe'
$qemu='C:\Program Files\qemu\qemu-system-x86_64.exe'
$media=Join-Path $root 'installer-media.img'
$target=Join-Path $root 'install-target.img'
foreach ($file in @($target)) {
    if (!(Test-Path -LiteralPath $file -PathType Leaf)) { throw "Missing $file" }
}
if ($Boot -eq 'installer' -and !(Test-Path -LiteralPath $media -PathType Leaf)) {
    throw 'Installer media missing.'
}
$vars=Join-Path $root "ovmf-$Boot-vars.fd"
if (Test-Path -LiteralPath $vars) { throw 'Refusing to reuse a variable store.' }
Copy-Item -LiteralPath 'C:\Program Files\qemu\share\edk2-i386-vars.fd' -Destination $vars
$listener=[Net.Sockets.TcpListener]::new([Net.IPAddress]::Loopback,0)
$listener.Start()
$port=$listener.LocalEndpoint.Port
$listener.Stop()
[IO.File]::WriteAllText((Join-Path $root "$Boot-qmp-port.txt"),$port.ToString())
$p=$root.Replace('\','/')
$arguments=@('run','--project','UEFI_INSTALLER2','--mode','acceptance','--',$qemu,
    '-machine','pc-q35-8.2',
    '-drive','if=pflash,format=raw,readonly=on,file=C:/Program Files/qemu/share/edk2-x86_64-code.fd',
    '-drive',"if=pflash,format=raw,file=$p/ovmf-$Boot-vars.fd")
if ($Boot -eq 'installer') {
    $arguments+=@('-drive',"if=none,id=media,format=raw,file=$p/installer-media.img",
        '-device','ide-hd,drive=media,bus=ide.0,serial=GXINSTALLMEDIA')
}
$bus=if ($Boot -eq 'installer') { 'ide.1' } else { 'ide.0' }
$arguments+=@('-drive',"if=none,id=target,format=raw,file=$p/install-target.img",
    '-device',"ide-hd,drive=target,bus=$bus,serial=GXIN2DISPOSABLE",
    '-m','1280M','-display','none','-serial',"file:$p/$Boot-serial.log",
    '-qmp',"tcp:127.0.0.1:$port,server=on,wait=off",
    '-boot','order=c,menu=off','-no-reboot','-name',"UEFI_INSTALLER2_$Boot")
& $qac @arguments 2>&1 | Tee-Object -FilePath (Join-Path $root "$Boot-qac.log")
exit $LASTEXITCODE
