# Copy a whole SD card into an image file, and check the copy. Raspberry Pi
# Imager writes the image back ("Use custom").
#
#   powershell -ExecutionPolicy Bypass -File pc\backup-card.ps1 -Disk 1 -Out D:\x\card.img
#
# Run it elevated: Windows only lets administrators read a raw disk. It only
# reads the card. -Disk is the number Get-Disk shows; the script refuses the
# system disk, an existing -Out, and (with -ExpectSize) a disk of another size.
#
# The card's SHA-256 is taken as it is read, the file's is taken by reading it
# back, and the two must match. Progress and the result go to <Out>.log; the
# hash goes to <Out>.sha256, in sha256sum's format.
#
# SPDX-License-Identifier: MIT

param(
    [Parameter(Mandatory)][int]$Disk,
    [Parameter(Mandatory)][string]$Out,
    [long]$ExpectSize = 0
)
$ErrorActionPreference = 'Stop'
$log = "$Out.log"
function Log($m) { $l = "$(Get-Date -Format HH:mm:ss) $m"; Write-Host $l; Add-Content -LiteralPath $log $l }

Add-Type -Namespace Win32 -Name Disk -MemberDefinition @'
[DllImport("kernel32.dll", SetLastError = true, CharSet = CharSet.Unicode)]
public static extern Microsoft.Win32.SafeHandles.SafeFileHandle CreateFile(string name,
    uint access, uint share, IntPtr security, uint disposition, uint flags, IntPtr template);
'@

# Read STREAM to the end (or LENGTH bytes), feeding SHA (and SINK, if given).
function Copy-Hashed($stream, [long]$length, $sink, [string]$what) {
    $sha = [Security.Cryptography.SHA256]::Create()
    $buf = New-Object byte[] (4MB)
    [long]$done = 0; [long]$next = 1GB; $t0 = Get-Date
    while ($done -lt $length) {
        $want = [int][Math]::Min([long]$buf.Length, $length - $done)
        $n = $stream.Read($buf, 0, $want)
        if ($n -le 0) { throw "$what ended at byte $done of $length" }
        [void]$sha.TransformBlock($buf, 0, $n, $null, 0)
        if ($sink) { $sink.Write($buf, 0, $n) }
        $done += $n
        if ($done -ge $next -or $done -eq $length) {
            $s = ((Get-Date) - $t0).TotalSeconds
            Log ("{0}: {1:N1} / {2:N1} GB, {3:N0} MB/s" -f $what, ($done / 1GB), ($length / 1GB), ($done / 1MB / [Math]::Max($s, 0.001)))
            $next += 1GB
        }
    }
    [void]$sha.TransformFinalBlock($buf, 0, 0)
    -join ($sha.Hash | ForEach-Object { $_.ToString('x2') })
}

try {
    $d = Get-Disk -Number $Disk
    if ($d.IsBoot -or $d.IsSystem) { throw "disk $Disk is a system disk" }
    if ($ExpectSize -and $d.Size -ne $ExpectSize) { throw "disk $Disk is $($d.Size) bytes, expected $ExpectSize" }
    if (Test-Path -LiteralPath $Out) { throw "$Out already exists" }
    Log "disk ${Disk}: $($d.FriendlyName), $($d.Size) bytes -> $Out"

    # GENERIC_READ, FILE_SHARE_READ|WRITE (Windows has its partitions mounted), OPEN_EXISTING
    $h = [Win32.Disk]::CreateFile("\\.\PhysicalDrive$Disk", [uint32]2147483648, 3, [IntPtr]::Zero, 3, 0, [IntPtr]::Zero)
    if ($h.IsInvalid) { throw "cannot open disk ${Disk}: error $([Runtime.InteropServices.Marshal]::GetLastWin32Error()) (run elevated)" }
    $src = New-Object IO.FileStream($h, [IO.FileAccess]::Read, 1)
    $dst = New-Object IO.FileStream($Out, [IO.FileMode]::CreateNew, [IO.FileAccess]::Write, [IO.FileShare]::None, 1MB)
    try { $cardHash = Copy-Hashed $src $d.Size $dst 'card' }
    finally { $dst.Dispose(); $src.Dispose() }

    $f = [IO.File]::OpenRead($Out)
    try { $fileHash = Copy-Hashed $f $f.Length $null 'check' }
    finally { $f.Dispose() }
    if ($fileHash -ne $cardHash) { throw "the file's hash ($fileHash) differs from the card's ($cardHash)" }
    "$cardHash *$(Split-Path -Leaf $Out)" | Set-Content -Encoding ascii "$Out.sha256"
    Log "DONE: verified, sha256 $cardHash"
}
catch {
    Log "FAILED: $($_.Exception.Message)"
    exit 1
}
