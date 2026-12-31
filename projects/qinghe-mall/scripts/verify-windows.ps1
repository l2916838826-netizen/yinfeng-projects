param([int]$Port = 18092)
$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$root = Split-Path -Parent $PSScriptRoot
$testHome = Join-Path $root ('target\restart-test-' + [guid]::NewGuid().ToString('N').Substring(0,8))
$null = New-Item -ItemType Directory -Path (Join-Path $testHome 'target') -Force
$null = New-Item -ItemType Directory -Path (Join-Path $testHome 'scripts') -Force
foreach ($name in @('start.cmd','stop.cmd','target\qinghe-mall.jar','scripts\mall.ps1')) {
    Copy-Item -LiteralPath (Join-Path $root $name) -Destination (Join-Path $testHome $name)
}
$env:MALL_PORT = "$Port"
$env:MALL_BIND = '127.0.0.1'
$env:MALL_DEMO = 'true'
$env:MALL_REDIS = 'false'
$env:MALL_ASYNC_ORDERS = 'false'
$env:MALL_SECURE_COOKIE = 'false'
$env:MALL_UPLOADS = './data/uploads'
$env:SPRING_PROFILES_ACTIVE = 'restart-test'
$env:SPRING_DATASOURCE_URL = 'jdbc:h2:file:./data/qinghe;MODE=MySQL;DATABASE_TO_LOWER=TRUE;LOCK_TIMEOUT=10000'
$env:SPRING_DATASOURCE_USERNAME = 'sa'
$env:SPRING_DATASOURCE_PASSWORD = 'local-restart-check'
$rootUrl = "http://127.0.0.1:$Port/"
function Start-TestShop {
    & (Join-Path $testHome 'start.cmd') -NoBrowser
    if ($LASTEXITCODE -ne 0) { throw 'Start failed' }
    $html = Invoke-WebRequest -UseBasicParsing -Uri $rootUrl -TimeoutSec 8
    if ($html.StatusCode -ne 200 -or $html.Content -notmatch '/assets/.+\.js') { throw 'Missing website assets' }
}
function Stop-TestShop {
    & (Join-Path $testHome 'stop.cmd')
    if ($LASTEXITCODE -ne 0 -or (Test-Path -LiteralPath (Join-Path $testHome '.run\server.json'))) {
        throw 'Stop failed'
    }
}
function Connect-Buyer {
    $state = Invoke-RestMethod -UseBasicParsing -Uri ($rootUrl+'api/auth/session') -SessionVariable client -TimeoutSec 8
    $script:req = @{ WebSession=$client; Headers=@{'X-CSRF-Token'=$state.csrf}; ContentType='application/json'; TimeoutSec=8; UseBasicParsing=$true }
    $identity = Invoke-RestMethod -Uri ($rootUrl+'api/auth/login') -Method Post -Body '{"username":"demo","password":"Fresh@2026"}' @req
    if ($identity.customer.username -ne 'demo') { throw 'Login failed' }
}
function Get-OrangeStock {
    $catalog = Invoke-RestMethod -Uri ($rootUrl+'api/public/catalog') @req
    if ($catalog.products.Count -ne 36 -or $catalog.categories.Count -ne 9) { throw 'Wrong seed' }
    return ($catalog.products | Where-Object { $_.id -eq 7 }).stock
}
function Get-InstanceId {
    return (Get-Content -LiteralPath (Join-Path $testHome '.run\server.json') -Raw | ConvertFrom-Json).id
}
try {
    Start-TestShop
    $first = Get-InstanceId
    Start-TestShop
    if ((Get-InstanceId) -ne $first) { throw 'Two instances started' }
    Connect-Buyer
    $before = Get-OrangeStock
    $basket = Invoke-RestMethod -Uri ($rootUrl+'api/me/basket') @req
    $payload = @{
        requestId=[guid]::NewGuid().ToString('N')
        addressId=$basket.addresses[0].id
        items=@(@{ productId=7; quantity=1 })
        expectedTotal=3590
        remark='restart check'
        fromCart=$false
    } | ConvertTo-Json -Depth 5 -Compress
    $order = Invoke-RestMethod -Uri ($rootUrl+'api/me/orders') -Method Post -Body $payload @req
    $address = $rootUrl+'api/me/orders/'+$order.order.orderNo
    $paid = Invoke-RestMethod -Uri ($address+'/pay') -Method Post @req
    if ($paid.order.status -ne 'PAID' -or (Get-OrangeStock) -ne ($before-1)) { throw 'Purchase failed' }
    Write-Output "Order $($paid.order.orderNo) is paid. Stock $before -> $($before-1)"
    Stop-TestShop
    if (!(Test-Path -LiteralPath (Join-Path $testHome 'data\qinghe.mv.db'))) { throw 'Missing database' }
    Start-TestShop
    Connect-Buyer
    $persisted = Invoke-RestMethod -Uri $address @req
    if ($persisted.order.status -ne 'PAID' -or $persisted.order.total -ne 3590 -or
        $persisted.events.Count -ne 2 -or (Get-OrangeStock) -ne ($before-1)) { throw 'Order was not persisted' }
    $refund = Invoke-RestMethod -Uri ($address+'/cancel') -Method Post -Body '{"reason":"test complete"}' @req
    if ($refund.order.status -ne 'CANCELLED' -or (Get-OrangeStock) -ne $before) { throw 'Stock not restored' }
    Write-Output "Restart OK. Order retained. Cancelled. Stock restored to $before."
} finally {
    Stop-TestShop
}
Write-Output "PASS. Isolated test files: $testHome"
