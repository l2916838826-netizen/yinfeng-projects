param(
    [ValidateSet('start','stop','status')][string]$Action = 'start',
    [switch]$NoBrowser
)
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$root = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $root
$run = Join-Path $root '.run'
$statePath = Join-Path $run 'server.json'
$port = if ($env:MALL_PORT) { [int]$env:MALL_PORT } else { 8090 }
if ($port -lt 1 -or $port -gt 65535) { throw 'MALL_PORT must be between 1 and 65535.' }
$state = $null
if (Test-Path -LiteralPath $statePath) { $state = Get-Content -LiteralPath $statePath -Raw | ConvertFrom-Json }
function Get-MallProcess {
    if ($null -eq $state) { return $null }
    $p = Get-Process -Id ([int]$state.id) -ErrorAction SilentlyContinue
    if ($p -and $p.ProcessName -in @('java','javaw') -and $p.StartTime.ToUniversalTime().Ticks.ToString() -eq $state.started) {
        return $p
    }
    return $null
}
function Test-MallReady([string]$url) {
    try {
        $info = Invoke-RestMethod -UseBasicParsing -Uri ($url + 'api/public/catalog') -TimeoutSec 3
        return ($null -ne $info.categories -and $null -ne $info.products -and $null -ne $info.open)
    } catch { return $false }
}
function Show-Mall([string]$url) {
    Write-Host ("Store:    " + $url)
    Write-Host ("Merchant: " + $url + "#/admin")
    if (!$NoBrowser) { Start-Process -FilePath $url }
}
$running = Get-MallProcess
if ($Action -eq 'stop') {
    if (!$running) { Write-Host 'This copy of Qinghe Mall is not running.'; exit 0 }
    if ($state.token -notmatch '^[a-f0-9]{32}$') { throw 'Invalid local instance.' }
    $signal = Join-Path $run ($state.token + '.stop')
    [System.IO.File]::WriteAllText($signal,'stop')
    if (!$running.WaitForExit(40000)) { throw 'The server is still draining requests. Check .run/server.log.' }
    Remove-Item -LiteralPath $signal -ErrorAction SilentlyContinue
    Remove-Item -LiteralPath $statePath -ErrorAction SilentlyContinue
    Write-Host 'Qinghe Mall stopped. Data was kept.'
    exit 0
}
if ($running) { $port = [int]$state.port }
$url = "http://127.0.0.1:$port/"
if ($Action -eq 'status') {
    if ($running) {
        if (Test-MallReady $url) { Write-Host "Running: $url" }
        else { Write-Host 'Process is running. Waiting for the server.' }
        exit 0
    }
    Write-Host 'Stopped.'
    exit 1
}
if (!$running) {
    if (!(Test-Path -LiteralPath (Join-Path $root 'target/qinghe-mall.jar'))) {
        throw 'Cannot find target/qinghe-mall.jar. Build the project first or extract the complete release.'
    }
    $java = $null
    if ($env:JAVA_HOME -and (Test-Path -LiteralPath (Join-Path $env:JAVA_HOME 'bin/java.exe'))) {
        $java = Join-Path $env:JAVA_HOME 'bin/java.exe'
    } else {
        $java = (Get-Command java.exe -ErrorAction SilentlyContinue).Source
    }
    if (!$java) { throw 'Java 17 or later is required. Set JAVA_HOME before starting.' }
    $tcp = New-Object System.Net.Sockets.TcpClient
    try {
        $connect = $tcp.BeginConnect('127.0.0.1',$port,$null,$null)
        if ($connect.AsyncWaitHandle.WaitOne(900) -and $tcp.Connected) {
            throw "Port $port is busy. Stop the other instance or set MALL_PORT to a free port."
        }
    } finally { $tcp.Dispose() }
    $null = New-Item -ItemType Directory -Path $run -Force
    $token = [Guid]::NewGuid().ToString('N')
    $arguments = @('-Dfile.encoding=UTF-8','-jar','target/qinghe-mall.jar',"--server.port=$port","--mall.control-token=$token")
    $running = Start-Process -FilePath $java -ArgumentList $arguments -WorkingDirectory $root -WindowStyle Hidden -PassThru -RedirectStandardOutput (Join-Path $run 'server.log') -RedirectStandardError (Join-Path $run 'server.err.log')
    $state = @{ id=$running.Id; started=$running.StartTime.ToUniversalTime().Ticks.ToString(); token=$token; port=$port }
    $state | ConvertTo-Json -Compress | Set-Content -LiteralPath $statePath -Encoding ascii
}
Write-Host 'Starting Qinghe Mall...'
for ($i=0;$i -lt 40;$i++) {
    if ($running.HasExited) {
        Get-Content -LiteralPath (Join-Path $run 'server.err.log') -Tail 6
        Get-Content -LiteralPath (Join-Path $run 'server.log') -Tail 12
        throw 'Startup failed. See .run/server.log.'
    }
    if (Test-MallReady $url) {
        Show-Mall $url
        exit 0
    }
    Start-Sleep -Milliseconds 700
}
throw 'Startup timed out. Check .run/server.log.'
