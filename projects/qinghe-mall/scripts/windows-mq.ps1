param([ValidateSet('check','start','stop')][string]$Action = 'check')
# Invoked by mq.ps1. Everything runs as the current user on IPv4 loopback.
$ErrorActionPreference = 'Stop'
$base = if ($env:QH_MQ_HOME) { $env:QH_MQ_HOME } else { Join-Path $env:LOCALAPPDATA 'QingheMall' }
if ($base -notmatch '^[a-zA-Z]:\\[a-zA-Z0-9_\\.-]+$' -or $base.Length -gt 68) { throw 'Invalid QH_MQ_HOME.' }
$tools = Join-Path $base 'tools-1.1.0'
if (!(Test-Path -LiteralPath "$tools\ready")) {
    throw 'Run scripts\prepare-mq-windows.ps1 -ArchiveDirectory <folder> once, or use start-mq.cmd for Docker.'
}
$config = ConvertFrom-StringData (Get-Content -LiteralPath "$PSScriptRoot\..\.run\mq\windows.env" -Raw)
if ($config.QH_PROJECT -notmatch '^qinghe-mq-[a-f0-9]{10}$') { throw 'Invalid project ID.' }
foreach ($key in @('QH_DB_PASS','QH_ROOT_PASS','QH_REDIS_PASS','QH_RABBIT_PASS','QH_STOP_PASS')) {
    if ($config[$key] -notmatch '^[a-f0-9]{32}$') { throw 'Invalid credentials file. Restore .run\mq\windows.env.' }
}
$work = Join-Path $base $config.QH_PROJECT
$mysql = "$tools\mysql\mysql-8.4.8-winx64"
$redis = "$tools\redis\Redis-8.12.2-Windows-x64-msys2"
function Test-Listener([int]$port) {
    # Windows can hide process and listener tables. Probe the actual loopback endpoint.
    $client = New-Object Net.Sockets.TcpClient
    try {
        $op = $client.BeginConnect('127.0.0.1',$port,$null,$null)
        if (!$op.AsyncWaitHandle.WaitOne(320)) { return $false }
        $client.EndConnect($op)
        return $client.Connected
    } catch [Net.Sockets.SocketException] { return $false }
    finally { $client.Dispose() }
}
if ($Action -eq 'check') {
    foreach ($port in @(33191,16379,15673,14369,35672,18094,18095)) {
        if (Test-Listener $port) { throw "TCP port $port is busy. Stop the conflicting instance before starting." }
    }
    exit 0
}
if ($Action -eq 'stop' -and !(Test-Path -LiteralPath $work)) { throw "Missing local instance directory: $work" }
$null = [IO.Directory]::CreateDirectory($work)
Set-Location -LiteralPath $work
Write-Host "Windows data and logs: $work"
function Start-LocalComponent([string]$name, [string]$exe, [string[]]$arguments, [int]$port) {
    $record = "$work\$name.json"
    if (Test-Listener $port) {
        if (Test-Path -LiteralPath $record) {
            $meta = Get-Content -LiteralPath $record -Raw | ConvertFrom-Json
            $p = Get-Process -Id $meta.id -ErrorAction SilentlyContinue
            if ($p -and $p.StartTime.ToUniversalTime().Ticks.ToString() -eq $meta.started) { return }
        }
        throw "Port $port is already in use."
    }
    Write-Host "Starting $name..."
    $options = @{
        FilePath=$exe; WorkingDirectory=$work; PassThru=$true; WindowStyle='Hidden'
        RedirectStandardOutput="$work\$name.out.log"; RedirectStandardError="$work\$name.error.log"
    }
    if ($arguments) { $options.ArgumentList=$arguments }
    $p = Start-Process @options
    @{id=$p.Id; started=$p.StartTime.ToUniversalTime().Ticks.ToString()} | ConvertTo-Json -Compress |
        Set-Content -LiteralPath $record -Encoding ascii
    for ($i=0; $i -lt 160; $i++) {
        if ($p.HasExited) { break }
        if (Test-Listener $port) { return }
        Start-Sleep -Milliseconds 500
    }
    throw "Cannot start $name. See $work\$name.error.log and $name.out.log."
}
function Use-LocalRabbit {
    $env:ERLANG_HOME = "$tools\otp"
    $env:RABBITMQ_HOME = "$tools\rabbit\rabbitmq_server-4.4.2"
    $env:RABBITMQ_BASE = "$work\rabbit"
    $null = [IO.Directory]::CreateDirectory($env:RABBITMQ_BASE)
    $env:HOME = $env:RABBITMQ_BASE
    $env:USERPROFILE = $env:HOME
    $env:HOMEDRIVE = $env:HOME.Substring(0,2)
    $env:HOMEPATH = $env:HOME.Substring(2)
    $env:ERL_EPMD_ADDRESS = '127.0.0.1'
    $env:ERL_EPMD_PORT = '14369'
    $env:ERL_FLAGS = '+S 2:2 +A 6'
    $env:RABBITMQ_NODENAME = $config.QH_PROJECT.Replace('-','') + '@localhost'
    $env:RABBITMQ_DIST_PORT = '35672'
    $env:RABBITMQ_SERVER_ADDITIONAL_ERL_ARGS = '-kernel inet_dist_use_interface {127,0,0,1}'
    $env:RABBITMQ_CONFIG_FILE = "$work\rabbit\rabbitmq.conf"
    $env:RABBITMQ_LOG_BASE = "$work\rabbit\log"
    $env:PATH = "$env:ERLANG_HOME\bin;$env:RABBITMQ_HOME\sbin;$env:PATH"
}

if ($Action -eq 'stop') {
    if ((Test-Listener 16379) -and (Test-Path -LiteralPath "$work\redis.json")) {
        $env:REDISCLI_AUTH = $config.QH_REDIS_PASS
        $pong = & "$redis\redis-cli.exe" -h 127.0.0.1 -p 16379 ping
        if ($pong -ne 'PONG') { throw 'Redis identity check failed.' }
        & "$redis\redis-cli.exe" -h 127.0.0.1 -p 16379 shutdown nosave
        $env:REDISCLI_AUTH = $null
        if ($LASTEXITCODE) { throw 'Cannot stop local Redis.' }
    }
    if ((Test-Listener 33191) -and (Test-Path -LiteralPath "$work\mysql.json")) {
        & "$mysql\bin\mysqladmin.exe" "--defaults-file=$work\stop.ini" shutdown
        if ($LASTEXITCODE) { throw 'Cannot stop local MySQL.' }
    }
    Use-LocalRabbit
    if (Test-Path -LiteralPath "$work\rabbit.json") {
        if (Test-Listener 35672) {
            & "$env:RABBITMQ_HOME\sbin\rabbitmqctl.bat" -n $env:RABBITMQ_NODENAME -q shutdown
            if ($LASTEXITCODE) { throw 'Cannot stop local RabbitMQ.' }
        }
        if (Test-Listener 14369) {
            $epmd = "$env:ERLANG_HOME\erts-16.4.0.10\bin\epmd.exe"
            $names = & $epmd -port 14369 -names
            if (!$LASTEXITCODE -and !($names -match '^name ')) { & $epmd -port 14369 -kill | Out-Null }
        }
    }
    foreach ($port in @(33191,16379,15673,35672)) {
        for ($i=0; $i -lt 50 -and (Test-Listener $port); $i++) { Start-Sleep -Milliseconds 200 }
        if (Test-Listener $port) { throw "Port $port is still in use. Check $work." }
    }
    exit 0
}

$bootstrap = "$work\init.sql"
$database = "$work\mysql-data"
if (!(Test-Path -LiteralPath "$database\mysql")) {
    Write-Host 'Initializing an isolated MySQL demo database...'
    @(
        "ALTER USER 'root'@'localhost' IDENTIFIED BY '$($config.QH_ROOT_PASS)';",
        "CREATE DATABASE IF NOT EXISTS qinghe CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;",
        "CREATE USER IF NOT EXISTS 'qinghe'@'127.0.0.1' IDENTIFIED BY '$($config.QH_DB_PASS)';",
        "GRANT ALL ON qinghe.* TO 'qinghe'@'127.0.0.1';",
        "CREATE USER IF NOT EXISTS 'qhstop'@'127.0.0.1' IDENTIFIED BY '$($config.QH_STOP_PASS)';",
        "GRANT SHUTDOWN ON *.* TO 'qhstop'@'127.0.0.1';"
    ) | Set-Content -LiteralPath $bootstrap -Encoding ascii
    $init = Start-Process -FilePath "$mysql\bin\mysqld.exe" -WorkingDirectory $work -WindowStyle Hidden -Wait -PassThru -RedirectStandardError "$work\init.log" -ArgumentList @('--no-defaults','--initialize-insecure',"--basedir=$mysql","--datadir=$database",'--console')
    if ($init.ExitCode) { throw "Database initialization failed. See $work\init.log." }
}
@('[client]','host=127.0.0.1','port=33191','protocol=tcp','user=qhstop',"password=$($config.QH_STOP_PASS)") |
    Set-Content -LiteralPath "$work\stop.ini" -Encoding ascii
$sqlArgs = @('--no-defaults','--no-monitor',"--basedir=$mysql","--datadir=$database",'--bind-address=127.0.0.1','--port=33191','--mysqlx=OFF','--skip-log-bin','--skip-name-resolve','--secure-file-priv=NULL','--local-infile=OFF','--max-connections=64','--innodb-buffer-pool-size=64M','--console')
if (Test-Path -LiteralPath $bootstrap) { $sqlArgs += "--init-file=$bootstrap" }
Start-LocalComponent mysql "$mysql\bin\mysqld.exe" $sqlArgs 33191
$env:MYSQL_PWD=$config.QH_DB_PASS
$ok = & "$mysql\bin\mysql.exe" --no-defaults -h 127.0.0.1 -P 33191 -u qinghe -BN qinghe -e 'select 1'
$env:MYSQL_PWD=$null
if ($ok -ne '1') { throw "Cannot connect to the local database. See $work\mysql.error.log." }
if (Test-Path -LiteralPath $bootstrap) { Remove-Item -LiteralPath $bootstrap }
@('bind 127.0.0.1','port 16379','protected-mode yes',"requirepass $($config.QH_REDIS_PASS)",'save ""','appendonly no','logfile redis.log','maxmemory-policy noeviction') |
    Set-Content -LiteralPath "$work\redis.conf" -Encoding ascii
Start-LocalComponent redis "$redis\redis-server.exe" @('redis.conf') 16379
$env:REDISCLI_AUTH = $config.QH_REDIS_PASS
$pong = & "$redis\redis-cli.exe" -h 127.0.0.1 -p 16379 ping
$env:REDISCLI_AUTH = $null
if ($pong -ne 'PONG') { throw 'Redis health check failed.' }
Use-LocalRabbit
@('listeners.tcp.1 = 127.0.0.1:15673','default_user = qinghe',"default_pass = $($config.QH_RABBIT_PASS)",'distribution.listener.interface = 127.0.0.1','disk_free_limit.absolute = 128MB','log.console.level = warning') |
    Set-Content -LiteralPath $env:RABBITMQ_CONFIG_FILE -Encoding ascii
Start-LocalComponent rabbit "$env:RABBITMQ_HOME\sbin\rabbitmq-server.bat" @() 15673
Write-Host 'Local MySQL, Redis and RabbitMQ are ready.'
