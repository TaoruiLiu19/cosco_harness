# Run with PowerShell 7 from the development tree.
param([switch]$Verify, [switch]$Zip)
$ErrorActionPreference='Stop'
$root=Split-Path $PSScriptRoot
$name='中远海运大件运输综合验算系统'
$out=Join-Path $root "交付\$name"
function Copy-Tree([string]$From,[string]$To,[string[]]$Excluded=@()) {
    $opts=@('/E','/XJ','/R:1','/W:1','/MT:12','/NFL','/NDL','/NJH','/NJS','/NP','/XF','*.pyc','direct_url.json','/XD','__pycache__')+$Excluded
    robocopy.exe $From $To @opts
    if($LASTEXITCODE -ge 8){throw "Copy failed $From ($LASTEXITCODE)"}
}
Push-Location $root
try {
    foreach($folder in @('src','assets','licenses')){
        New-Item -ItemType Directory -Force -Path "$out\$folder" | Out-Null
    }
    Copy-Tree "$root\runtime" "$out\runtime" @("$root\runtime\venv\Lib\site-packages\bin")
    $browser=@(Get-ChildItem "$root\build\fixed-webview" -Filter 'Microsoft.WebView2.FixedVersionRuntime.*.x64' -Directory)
    if ($browser.Count -ne 1 -or !(Test-Path "$($browser[0].FullName)\msedgewebview2.exe")) {throw 'One fixed WebView2 x64 runtime must be staged.'}
    Copy-Tree $browser[0].FullName "$out\runtime\WebView2"
    Copy-Tree "$root\engines" "$out\engines"
    Copy-Tree "$root\src\chat" "$out\src\chat"
    Copy-Tree "$root\src\hoist-ui" "$out\src\hoist-ui"
    Copy-Tree "$root\src\stable-ui" "$out\src\stable-ui"
    foreach($file in 'Panels.cs','stability-panel.js','stability_service.py','bend_panel.py','hoist-panel.js','hoist.py','app.manifest','Desktop.cs','DshChat.cs','Engineering.cs','engineering.py','forms.js','schema.js','cad-blocks.js','drawings.js','workbench.js','style.css','lashing-panel.js','survey-panel.js','lashing_bridge.py','survey_bridge.py'){
        Copy-Item -LiteralPath "src\$file" -Destination "$out\src"
    }
    Copy-Item -LiteralPath 'assets\cosco.ico','assets\cosco.jpg' -Destination "$out\assets"
    Copy-Item -LiteralPath "build\webview2\lib\net462\Microsoft.Web.WebView2.Core.dll","build\webview2\lib\net462\Microsoft.Web.WebView2.WinForms.dll","build\webview2\runtimes\win-x64\native\WebView2Loader.dll",'使用说明.txt' -Destination $out
    Copy-Item -LiteralPath 'build\webview2\LICENSE.txt','build\webview2\NOTICE.txt' -Destination "$out\licenses"
    Get-Content -LiteralPath 'tools\rebuild.ps1' -Raw -Encoding utf8 | Set-Content -LiteralPath "$out\rebuild.ps1" -Encoding utf8BOM
    Push-Location $out
    try {
        $deps=& .\runtime\venv\Scripts\python.exe -I -B -X utf8 -c "from importlib.metadata import distributions;print('\n'.join(sorted(d.name+'=='+d.version for d in distributions())))"
        if($LASTEXITCODE -or $deps.Count -lt 25){throw 'Incomplete venv'}
        $deps | Set-Content requirements.txt -Encoding ascii
        & .\rebuild.ps1
        if ($Verify){
            $test=Join-Path $out 'PortableCheck.exe'
            if(Test-Path -LiteralPath $test){throw 'Existing PortableCheck.exe'}
            & .\rebuild.ps1 -SmokeSource "$root\tests\DesktopSmoke.cs"
            try {
                & $test
                if ($LASTEXITCODE){throw "Portable test failed ($LASTEXITCODE)"}
            } finally {
                if ((Resolve-Path -LiteralPath $test).Path -eq "$root\交付\$name\PortableCheck.exe") {
                    Remove-Item -LiteralPath $test
                }
            }
        }
    } finally {Pop-Location}
    if ($Zip){
        & "$root\runtime\venv\Scripts\python.exe" -I -B -X utf8 "$root\tools\archive_portable.py" $out
        if($LASTEXITCODE){throw 'Zip failed'}
    }
    Write-Host "Ready $out"
} finally {Pop-Location}
