@echo off
setlocal
cd /d "%~dp0"
set "CSC=%SystemRoot%\Microsoft.NET\Framework64\v4.0.30319\csc.exe"
set "SDK=build\webview2"
set "OUT=build\dev"
set "TARGET=%OUT%\CoscoWorkbench.exe"
set "FLAGS=/target:winexe"
set "TEST="
if /i "%~1"=="--verify" goto verify
if not exist "%TARGET%" goto compile
powershell.exe -NoProfile -NonInteractive -Command "$target=Get-Item -LiteralPath $env:TARGET; if (Get-Process -Name CoscoWorkbench -ErrorAction SilentlyContinue | Where-Object { $_.Path -eq $target.FullName }) {exit 0}; $files=@('src/Desktop.cs','src/Panels.cs','src/Engineering.cs','src/DshChat.cs','src/BrandIcon.cs','src/app.manifest','assets/cosco.jpg','build/webview2/lib/net462/Microsoft.Web.WebView2.Core.dll','build/webview2/lib/net462/Microsoft.Web.WebView2.WinForms.dll','build/webview2/runtimes/win-x64/native/WebView2Loader.dll'); foreach($f in $files){if(!(Test-Path $f) -or (Get-Item $f).LastWriteTimeUtc -gt $target.LastWriteTimeUtc){exit 1}}; foreach($f in @('assets/cosco.ico','build/dev/Microsoft.Web.WebView2.Core.dll','build/dev/Microsoft.Web.WebView2.WinForms.dll','build/dev/WebView2Loader.dll')){if(!(Test-Path $f)){exit 1}}; exit 0"
if not errorlevel 1 goto launch
goto compile

:verify
set "OUT=build\verify"
set "TARGET=%OUT%\DesktopCheck.exe"
set "FLAGS=/target:exe /define:VERIFY"
set "TEST=tests\DesktopSmoke.cs"

:compile
if not exist "%OUT%" mkdir "%OUT%"
if not exist "%SDK%\lib\net462\Microsoft.Web.WebView2.Core.dll" goto missing
"%CSC%" /nologo /codepage:65001 /reference:System.Drawing.dll /out:"%OUT%\icon.exe" src\BrandIcon.cs || goto failed
"%OUT%\icon.exe" || goto failed
for %%F in (Microsoft.Web.WebView2.Core Microsoft.Web.WebView2.WinForms) do copy /y "%SDK%\lib\net462\%%F.dll" "%OUT%\" >nul || goto failed
copy /y "%SDK%\runtimes\win-x64\native\WebView2Loader.dll" "%OUT%\" >nul || goto failed
"%CSC%" /nologo %FLAGS% /platform:x64 /codepage:65001 /win32manifest:src\app.manifest /win32icon:assets\cosco.ico /out:"%TARGET%" /reference:System.Windows.Forms.dll /reference:System.Drawing.dll /reference:System.Web.dll /reference:"%OUT%\Microsoft.Web.WebView2.Core.dll" /reference:"%OUT%\Microsoft.Web.WebView2.WinForms.dll" src\Desktop.cs src\Panels.cs src\Engineering.cs src\DshChat.cs %TEST% || goto failed
if defined TEST goto test
:launch
if /i "%~1"=="--workbench" (
    start "" "%TARGET%" --workbench
    exit /b 0
)
start "" "%TARGET%"
exit /b 0
:test
"%TARGET%"
exit /b %errorlevel%
:missing
echo Microsoft.Web.WebView2 1.0.3650.58 SDK missing in build\webview2.
:failed
if not defined TEST pause
exit /b 1
