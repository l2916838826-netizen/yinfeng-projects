param([Parameter(Mandatory=$true)][string]$ArchiveDirectory)
# Install only checked local ZIPs in this user's directory. No services or PATH changes.
$ErrorActionPreference = 'Stop'
$base = if ($env:QH_MQ_HOME) { $env:QH_MQ_HOME } else { Join-Path $env:LOCALAPPDATA 'QingheMall' }
if ($base -notmatch '^[a-zA-Z]:\\[a-zA-Z0-9_\\.-]+$' -or $base.Length -gt 68) {
    throw 'Set QH_MQ_HOME to a short, absolute, user-owned path without spaces or non-ASCII characters.'
}
$tools = Join-Path $base 'tools-1.1.0'
$ready = Join-Path $tools 'ready'
if (Test-Path -LiteralPath $ready) { Write-Host "Already prepared: $tools"; exit 0 }
$archives = @(
    @('mysql-8.4.8-winx64.zip', 'mysql.zip', 'mysql', '53685bb61a1efc5ecc1b35c1b6bd0d30ba799f4943a1ef2c34df464f5a774c7f'),
    @('otp_win64_28.5.0.11.zip', 'otp-gh.zip', 'otp', 'ec976eb29b8a711d3a385cafd1f210a4678bb81beaba656e8e6b5ec3ae33e91c'),
    @('rabbitmq-server-windows-4.4.2.zip', 'rabbit-gh.zip', 'rabbit', 'dee31c532f3a8cc83aff202d2c07f0d0c076ea4122d3164bbc2be17cff5f331f'),
    @('Redis-8.12.2-Windows-x64-msys2.zip', 'redis-gh.zip', 'redis', '885bbe7c561448d65b7330a74b173a215a9003ef6299eaf765d6e0f9f775c16a')
)
Add-Type -AssemblyName System.IO.Compression.FileSystem
foreach ($item in $archives) {
    $file = Join-Path $ArchiveDirectory $item[0]
    if (!(Test-Path -LiteralPath $file)) { $file = Join-Path $ArchiveDirectory $item[1] }
    if (!(Test-Path -LiteralPath $file)) { throw "Missing $($item[0]). See the Windows section in the MQ guide." }
    $destination = Join-Path $tools $item[2]
    $inputStream = [IO.File]::Open($file,'Open','Read','Read')
    try {
        if ((Get-FileHash -InputStream $inputStream -Algorithm SHA256).Hash -ne $item[3]) {
            throw "Wrong SHA-256 for $($item[0])."
        }
        Write-Host "Verified $($item[0]). Extracting runtime..."
        $archive = [IO.Compression.ZipFile]::OpenRead($file)
        try {
            foreach ($entry in $archive.Entries) {
                $name = $entry.FullName
                if (!$entry.Name) { continue }
                if ($item[2] -eq 'mysql' -and $name -notmatch '^mysql-8\.4\.8-winx64/(bin/([^/]+\.dll|mysql(d|admin)?\.exe)|lib/(plugin/[^/]+\.dll|private/.*)|share/((english|charsets)/.*|[^/]+)|(LICENSE|README).*)$') { continue }
                $path = [IO.Path]::GetFullPath((Join-Path $destination $name))
                if (!$path.StartsWith(($destination+'\'),[StringComparison]::OrdinalIgnoreCase)) { throw 'Invalid ZIP path.' }
                $null = [IO.Directory]::CreateDirectory([IO.Path]::GetDirectoryName($path))
                [IO.Compression.ZipFileExtensions]::ExtractToFile($entry,$path,$true)
            }
        } finally { $archive.Dispose() }
    } finally { $inputStream.Dispose() }
}
foreach ($file in @('mysql\mysql-8.4.8-winx64\bin\mysqld.exe','mysql\mysql-8.4.8-winx64\bin\mysqladmin.exe',
    'redis\Redis-8.12.2-Windows-x64-msys2\redis-server.exe','otp\bin\erl.exe','rabbit\rabbitmq_server-4.4.2\sbin\rabbitmq-server.bat')) {
    if (!(Test-Path -LiteralPath (Join-Path $tools $file))) { throw "Missing runtime file: $file" }
}
'1.1.0' | Set-Content -LiteralPath $ready -Encoding ascii
Write-Host "Ready: $tools. Run start-mq-windows.cmd."
