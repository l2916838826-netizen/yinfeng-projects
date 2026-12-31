param(
    [ValidateSet('start','stop')][string]$Action = 'start',
    [switch]$External,
    [switch]$Native,
    [switch]$NoBrowser
)
# A dedicated pair of local Java processes. Never reuse the single-user H2 database.
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $root
$run = Join-Path $root '.run\mq'
$state = Join-Path $run 'mode.txt'
$compose = Join-Path $root 'compose.mq.yml'
$ports = @(18094,18095)
if ($External -and $Native) { throw 'Select just one middleware mode.' }
$mode = if ($External) { 'external' } elseif ($Native) { 'windows' } else { 'compose' }
$existing = if (Test-Path -LiteralPath $state) { (Get-Content -LiteralPath $state -Raw).Trim() }
if ($Action -eq 'stop' -and $existing) { $mode = $existing }
$envFile = Join-Path $run ($mode + '.env')
$ps = Join-Path $PSHOME 'powershell.exe'
if (!(Test-Path -LiteralPath $ps)) { $ps = (Get-Command powershell.exe).Source }

function Use-LocalEnvironment {
    if ($mode -eq 'compose' -and !(Get-Command docker.exe -ErrorAction SilentlyContinue)) {
        throw 'Docker Compose is required for this mode. Use start-mq-windows.cmd for prepared local tools or start-mq.cmd -External for existing services.'
    }
    if (!(Test-Path -LiteralPath $envFile)) {
        if ($existing) { throw "Missing $envFile. Restore the original file to keep using these data." }
        $values = @('QH_PROJECT=qinghe-mq-' + [guid]::NewGuid().ToString('N').Substring(0,10))
        foreach ($name in @('DB','ROOT','REDIS','RABBIT','STOP')) {
            $values += ('QH_' + $name + '_PASS=' + [guid]::NewGuid().ToString('N'))
        }
        $values | Set-Content -LiteralPath $envFile -Encoding ascii
    }
    $config = ConvertFrom-StringData (Get-Content -LiteralPath $envFile -Raw)
    if ($config.QH_PROJECT -notmatch '^qinghe-mq-[a-f0-9]{10}$') { throw 'Invalid middleware project.' }
    foreach ($key in @('QH_DB_PASS','QH_ROOT_PASS','QH_RABBIT_PASS','QH_REDIS_PASS')) {
        if ($config[$key] -notmatch '^[a-f0-9]{32}$') { throw "Invalid local settings. Restore $envFile." }
        # Compose prefers shell variables to --env-file. Always use this copy's credentials.
        [Environment]::SetEnvironmentVariable($key,$null,'Process')
    }
    $script:composeArgs = @('compose','--env-file',$envFile,'-p',$config.QH_PROJECT,'-f',$compose)
    if ($Action -eq 'stop') { return }
    $env:MALL_DB_URL='jdbc:mysql://127.0.0.1:33191/qinghe?useUnicode=true&characterEncoding=utf8&serverTimezone=Asia/Shanghai&allowPublicKeyRetrieval=true'
    $env:MALL_DB_USER='qinghe'
    $env:MALL_DB_PASSWORD=$config.QH_DB_PASS
    $env:MALL_RABBIT_HOST='127.0.0.1'
    $env:MALL_RABBIT_PORT='15673'
    $env:MALL_RABBIT_USER='qinghe'
    $env:MALL_RABBIT_PASSWORD=$config.QH_RABBIT_PASS
    $env:MALL_RABBIT_VHOST='/'
    $env:MALL_REDIS_HOST='127.0.0.1'
    $env:MALL_REDIS_PORT='16379'
    $env:MALL_REDIS_PASSWORD=$config.QH_REDIS_PASS
    $env:MALL_REDIS='true'
    $env:MALL_ORDER_QUEUE='qinghe.orders.v1'
    $env:MALL_DEMO='true'
    $env:MALL_UPLOADS=Join-Path $root ("data\mq-uploads\" + $mode)
}

function Invoke-WindowsMiddleware {
    & $ps -NoProfile -ExecutionPolicy RemoteSigned -File (Join-Path $PSScriptRoot 'windows-mq.ps1') -Action $Action
    if ($LASTEXITCODE) { throw "Windows middleware failed to $Action. Check logs and run stop-mq.cmd before retrying." }
}

function Invoke-MallNode([int]$port, [string]$command) {
    $homeDir = Join-Path $run "$port"
    $scriptFile = Join-Path $homeDir 'scripts\mall.ps1'
    $instance = Join-Path $homeDir '.run\server.json'
    $env:MALL_PORT = "$port"
    $env:MALL_SESSION_COOKIE = "QINGHE_MQ_$port"
    if ($command -eq 'stop' -and !(Test-Path -LiteralPath $instance)) { return }
    if ($command -eq 'start') {
        $live = $false
        if ((Test-Path -LiteralPath $instance) -and (Test-Path -LiteralPath $scriptFile)) {
            & $ps -NoProfile -ExecutionPolicy RemoteSigned -File $scriptFile -Action status | Out-Null
            $live = $LASTEXITCODE -eq 0
        }
        if (!$live) {
            $null = New-Item -ItemType Directory -Force -Path (Join-Path $homeDir 'scripts'),(Join-Path $homeDir 'target')
            Copy-Item -LiteralPath (Join-Path $PSScriptRoot 'mall.ps1') -Destination $scriptFile -Force
            Copy-Item -LiteralPath $jar -Destination (Join-Path $homeDir 'target\qinghe-mall.jar') -Force
        }
    }
    & $ps -NoProfile -ExecutionPolicy RemoteSigned -File $scriptFile -Action $command -NoBrowser
    if ($LASTEXITCODE) { throw "Instance $port could not $command. Check .run\mq\$port\.run\server.log" }
    if ($command -eq 'start') {
        $session = Invoke-RestMethod -UseBasicParsing -Uri "http://127.0.0.1:$port/api/auth/session" -TimeoutSec 5
        if (!$session.asyncOrders) { throw "Instance $port has asynchronous orders disabled. Check your environment." }
    }
}

if ($Action -eq 'stop') {
    if (!$existing) { Write-Host 'MQ demo is already stopped.'; exit 0 }
    foreach ($port in $ports) { Invoke-MallNode $port stop }
    if ($existing -eq 'compose') {
        Use-LocalEnvironment
        & docker.exe @composeArgs stop
        if ($LASTEXITCODE) { throw 'Compose stop failed. Check Docker and retry stop-mq.cmd.' }
    }
    if ($existing -eq 'windows') { Invoke-WindowsMiddleware }
    Remove-Item -LiteralPath $state
    Write-Host 'MQ demo stopped. Database, uploads and local configuration were kept.'
    exit 0
}

if ($existing -and $existing -ne $mode) { throw 'Run stop-mq.cmd before switching middleware modes.' }
$jar = Join-Path $root 'target\qinghe-mall.jar'
if (!(Test-Path -LiteralPath $jar)) { throw 'Missing target\qinghe-mall.jar. Run build.cmd first.' }
$null = New-Item -ItemType Directory -Path $run -Force
if ($External) {
    if (!$env:MALL_DB_PASSWORD -or $env:MALL_DB_URL -notmatch '^jdbc:mysql://') {
        throw 'Set MALL_DB_URL and MALL_DB_PASSWORD for your dedicated MySQL database. See docs.'
    }
    if (!$env:MALL_UPLOADS) { $env:MALL_UPLOADS = Join-Path $root 'data\mq-uploads' }
    if (![IO.Path]::IsPathRooted($env:MALL_UPLOADS)) { throw 'Use an absolute path for MALL_UPLOADS.' }
} else {
    Use-LocalEnvironment
}
if ($mode -eq 'windows' -and !$existing) {
    & $ps -NoProfile -ExecutionPolicy RemoteSigned -File (Join-Path $PSScriptRoot 'windows-mq.ps1') -Action check
    if ($LASTEXITCODE) { throw 'Check Windows binaries and ports. See the MQ guide.' }
}
$mode | Set-Content -LiteralPath $state -Encoding ascii
if ($mode -eq 'windows') { Invoke-WindowsMiddleware }
if ($mode -eq 'compose') {
    & docker.exe @composeArgs up -d --wait --wait-timeout 210
    if ($LASTEXITCODE) { throw 'Check Docker Compose, available ports and container health. Run stop-mq.cmd to stop this project.' }
}
$env:SPRING_PROFILES_ACTIVE='mysql'
$env:MALL_ASYNC_ORDERS='true'
$env:MALL_BIND='127.0.0.1'
# Bring up one node first so the empty database is initialized only once.
foreach ($port in $ports) { Invoke-MallNode $port start }
Write-Host 'Both instances are ready. To stop this pair, run stop-mq.cmd.'
if (!$NoBrowser) { Start-Process -FilePath 'http://127.0.0.1:18094/' }
