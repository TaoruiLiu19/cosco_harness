param([switch]$Verify)
$ErrorActionPreference='Stop'
Set-Location -LiteralPath $PSScriptRoot
node build.mjs
if($LASTEXITCODE -ne 0){throw 'Build failed'}
node --check build/plugin/client.js
if($LASTEXITCODE -ne 0){throw 'Invalid plugin'}
New-Item -ItemType Directory -Force dist | Out-Null
$compiler=Join-Path $env:WINDIR 'Microsoft.NET\Framework64\v4.0.30319\csc.exe'
function Build-Launcher([string]$File,[switch]$TestMode) {
    $options=@('/nologo','/optimize+','/codepage:65001','/reference:System.Windows.Forms.dll',
        "/out:$File",'/resource:build\package.json,profile','/resource:src\defaults.yml,defaults')
    if($TestMode){$options+='/define:VERIFY'; $options+='/target:exe'}else{$options+='/target:winexe'}
    foreach($name in @('index.js','package.json','cordis.patch.yml','client.js')){
        $options+="/resource:build\plugin\$name,module.$name"
    }
    & $compiler @options .\src\Launcher.cs
    if($LASTEXITCODE -ne 0){throw 'Launcher compile failed'}
}
Build-Launcher 'dist\中远海运投标工作台.exe'
if($Verify){
    Build-Launcher 'build\test.exe' -TestMode
    & .\build\test.exe
    if($LASTEXITCODE -ne 0){throw 'Test startup failed'}
}
Copy-Item -LiteralPath '离线预览.html','使用说明.txt' -Destination dist
Compress-Archive -LiteralPath 'dist/中远海运投标工作台.exe','dist/离线预览.html','dist/使用说明.txt' -DestinationPath 'dist/中远海运投标工作台-预览版.zip' -Force
