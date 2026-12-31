param([string]$Name = 'qinghe-mall.zip')
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
if ($Name -notmatch '^[^/\\:*?"<>|]+\.zip$') { throw 'Provide only a .zip filename' }
$destination = Join-Path $root 'release'
$null = New-Item -ItemType Directory -Path $destination -Force
$zip = Join-Path $destination $Name
if (Test-Path -LiteralPath $zip) { throw 'Choose a new filename with -Name to keep the previous release.' }
Add-Type -AssemblyName System.IO.Compression
Add-Type -AssemblyName System.IO.Compression.FileSystem
$files = @(
    '.gitignore','.gitattributes','README.md','DEPENDENCIES.md','快速开始.txt','pom.xml','start.cmd','stop.cmd','build.cmd','target/qinghe-mall.jar',
    'compose.mq.yml','start-mq.cmd','start-mq-windows.cmd','stop-mq.cmd',
    'web/.prettierrc.json','web/index.html','web/package.json','web/pnpm-lock.yaml','web/tsconfig.json',
    'web/vite.config.ts','web/playwright.config.ts'
)
$paths = foreach ($file in $files) {
    Get-Item -LiteralPath (Join-Path $root $file) -Force
}
foreach ($folder in @('scripts','src','docs','web/src','web/public','web/tests')) {
    $paths += @(Get-ChildItem -LiteralPath (Join-Path $root $folder) -Recurse -File |
        Where-Object { $_.Extension -in @('.java','.ps1','.mjs','.sql','.properties','.yml','.json','.md','.txt','.ts','.css','.vue','.svg','.webp','.png') })
}
$jar = [IO.Compression.ZipFile]::OpenRead((Join-Path $root 'target/qinghe-mall.jar'))
try {
    foreach ($resource in @('static/index.html','static/images/orange.webp','schema.sql','seed/products.json','cn/qinghe/mall/QingheApplication.class','cn/qinghe/mall/checkout/RabbitOrderRelay.class','cn/qinghe/mall/checkout/RedisStockLock.class')) {
        if (!$jar.GetEntry('BOOT-INF/classes/'+$resource)) { throw "JAR missing $resource. Run build.cmd." }
    }
} finally { $jar.Dispose() }
$archive = [IO.Compression.ZipFile]::Open($zip,[IO.Compression.ZipArchiveMode]::Create,[Text.Encoding]::UTF8)
try {
    foreach ($file in $paths) {
        if ($file.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw 'Unexpected link' }
        $relative = $file.FullName.Substring($root.Length+1).Replace('\','/')
        $level = [IO.Compression.CompressionLevel]::Optimal
        if ($file.Extension -in @('.png','.webp','.jar')) { $level = [IO.Compression.CompressionLevel]::NoCompression }
        $entry = $archive.CreateEntry('qinghe-mall/'+$relative,$level)
        $output = $entry.Open()
        try {
            $source = [IO.File]::OpenRead($file.FullName)
            try { $source.CopyTo($output) } finally { $source.Dispose() }
        } finally { $output.Dispose() }
    }
} finally { $archive.Dispose() }
Write-Output "Packaged $($paths.Count) files: $zip"
