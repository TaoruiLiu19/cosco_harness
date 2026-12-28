param([string]$SmokeSource)
$ErrorActionPreference='Stop'
Push-Location $PSScriptRoot
try {
    $compiler = Join-Path $env:SystemRoot 'Microsoft.NET\Framework64\v4.0.30319\csc.exe'
    $entry = '中远海运大件运输综合验算系统.exe'
    $flags = @('/target:winexe','/define:PORTABLE')
    $sources = @('src\Desktop.cs','src\Panels.cs','src\Engineering.cs','src\DshChat.cs')
    if ($SmokeSource) {
        $entry = 'PortableCheck.exe'
        $flags = @('/target:exe','/define:PORTABLE;VERIFY')
        $sources += $SmokeSource
    }
    & $compiler /nologo @flags /platform:x64 /optimize+ /codepage:65001 /win32manifest:src\app.manifest /win32icon:assets\cosco.ico "/out:$entry" /reference:System.Windows.Forms.dll /reference:System.Drawing.dll /reference:System.Web.dll /reference:Microsoft.Web.WebView2.Core.dll /reference:Microsoft.Web.WebView2.WinForms.dll @sources
    if ($LASTEXITCODE) {throw "Build failed ($LASTEXITCODE)"}
} finally { Pop-Location }
