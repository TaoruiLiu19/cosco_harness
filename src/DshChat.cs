using System;
using System.Diagnostics;
using System.IO;
using System.Threading.Tasks;
using System.Text.RegularExpressions;
using System.Windows.Forms;
using Microsoft.Web.WebView2.Core;
using Microsoft.Web.WebView2.WinForms;

// DSH runs in a separate web surface. Only its local server exchanges review tool messages.
sealed partial class Workbench
{
    const string DshFile = "DeepSeek Harness.exe";

    static bool IsDsh(string path)
    {
        try {
            return !String.IsNullOrWhiteSpace(path) && Path.IsPathRooted(path)
                && String.Equals(Path.GetFileName(path),DshFile,StringComparison.OrdinalIgnoreCase)
                && File.Exists(path)
                && File.Exists(Path.Combine(Path.GetDirectoryName(path),"resources","app.asar"))
                && FileVersionInfo.GetVersionInfo(path).ProductName=="DeepSeek Harness";
        } catch(IOException){return false;}
          catch(UnauthorizedAccessException){return false;}
          catch(ArgumentException){return false;}
    }
    static string FindDsh()
    {
        var exe=Path.Combine(Desktop.Project,"runtime","DSH",DshFile);
        return IsDsh(exe)?exe:null;
    }
    const string Profile="cosco-bid";
    readonly Stopwatch startup=Stopwatch.StartNew();
    [Conditional("VERIFY")]
    void Mark(string step){Console.WriteLine("{0,6} ms {1}",startup.ElapsedMilliseconds,step);}
    WebView2 chat;
    Process server;
    int top=75, loadId;
#if VERIFY
    volatile bool reviewVerified;
#endif
    bool onChat, covered, ready, closing, shellReady;
    string chatFailure;
    void SelectPage(bool ai)
    {
        RestoreWindow();
        if(shellReady)
            view.CoreWebView2.ExecuteScriptAsync("document.getElementById('app').selectPage('"+(ai?"chat":"home")+"')");
    }
    void HandleCommand(string command)
    {
        if(closing || IsDisposed)return;
        int n;
        if(command.StartsWith("top:") && int.TryParse(command.Substring(4),out n))top=Math.Max(30,Math.Min(400,n));
        switch(command){
            case "cover":covered=true;break;
            case "uncover":covered=false;break;
            case "work":onChat=false;break;
            case "chat":
                onChat=true;
                if(chat==null && shellReady)StartChat();
                break;
        }
        LayoutChat();
    }
    void LayoutChat()
    {
        LayoutRoad();
        if(chat==null || closing)return;
        chat.Bounds=new System.Drawing.Rectangle(0,top,ClientSize.Width,Math.Max(1,ClientSize.Height-top));
        chat.Visible=ready && onChat && !covered;
        if(ready && onChat && !covered)chat.BringToFront();
    }
    void ApplyTheme()
    {
        if(chat==null || chat.CoreWebView2==null)return;
        chat.CoreWebView2.Profile.PreferredColorScheme=CoreWebView2PreferredColorScheme.Light;
        if(ready)chat.CoreWebView2.ExecuteScriptAsync("document.body.removeAttribute('data-ds-dark-theme');document.body.style.colorScheme='light'");
    }

    // DSH reads its own credentials and session store. Only our profile and UI package
    // are provisioned here; never write to profiles/desktop, profiles/web or the ASAR.
    // Dev runs keep the whole home under build/dev-profile/DSH; set DSH_HOME to override.
    static string PrepareProfile()
    {
#if VERIFY
        string home=Path.Combine(Desktop.Root,"dsh-test");
#elif PORTABLE
        string home=Path.Combine(Desktop.Root,"DSH");
#else
        string home=Environment.GetEnvironmentVariable("DSH_HOME");
        if(String.IsNullOrWhiteSpace(home))home=Path.Combine(Desktop.Root,"DSH");
#endif
        string profile=Path.Combine(home,"profiles",Profile);
        string source=Path.Combine(Desktop.Project,"src","chat");
        string dest=Path.Combine(profile,"node_modules","dsh-cosco-brand");
        string manifest=Path.Combine(profile,"package.json");
        if(File.Exists(manifest) && !File.ReadAllText(manifest).Contains("dsh-cosco-brand"))
            throw new IOException("Company profile name in use.");
        Directory.CreateDirectory(dest);
        if(!File.Exists(manifest))File.Copy(Path.Combine(source,"profile.json"),manifest);
        foreach(string file in new[]{"cordis.yml","cordis.patch.yml"}){
            var path=Path.Combine(profile,file);
            if(!File.Exists(path))File.WriteAllText(path,"[]\n");
        }
        foreach(string file in new[]{"package.json","index.js","cordis.patch.yml"})
            WriteChanged(Path.Combine(dest,file),File.ReadAllText(Path.Combine(source,file)));
        var js=File.ReadAllText(Path.Combine(source,"client.js"))
            .Replace("__COMPANY_JPEG__",Desktop.Photo("cosco.jpg"))
            .Replace("__COMPANY_CSS__",System.Web.HttpUtility.JavaScriptStringEncode(File.ReadAllText(Path.Combine(source,"theme.css"))));
        WriteChanged(Path.Combine(dest,"client.js"),js);
        return home;
    }
    static void WriteChanged(string path,string content)
    {
        if(!File.Exists(path) || File.ReadAllText(path)!=content)File.WriteAllText(path,content);
    }

    // Follow the bundled runtime/cli/bin/dsh.cmd entrypoint, without a shell or
    // desktop window. Capture the per-launch URL only in memory.
    async Task<Uri> StartServer(string exe, int id)
    {
        string dir=Path.GetDirectoryName(exe);
        string cli=Path.Combine(dir,@"resources\app.asar\dsh\node_modules\@deepseek-ai\dsh-desktop-host\lib\cli.js");
        var start=new ProcessStartInfo(exe,"--expose-internals \""+cli+"\" --profile "+Profile+" --host 127.0.0.1 --port 0 --no-open"){
            WorkingDirectory=Desktop.Project,UseShellExecute=false,CreateNoWindow=true,
            RedirectStandardOutput=true,RedirectStandardError=true,RedirectStandardInput=true
        };
        start.EnvironmentVariables["COSCO_CHANNEL"]=reviewChannel;
#if VERIFY
        start.EnvironmentVariables["COSCO_VERIFY"]="1";
#else
        start.EnvironmentVariables.Remove("COSCO_VERIFY");
#endif
        start.EnvironmentVariables["ELECTRON_RUN_AS_NODE"]="1";
#if PORTABLE
        // DSH detects shell support on first load. The caller may have a stripped PATH.
        string system=Environment.SystemDirectory;
        start.EnvironmentVariables["PATH"]=Path.Combine(system,@"WindowsPowerShell\v1.0")+";"+
            Path.Combine(system,"Wbem")+";"+system+";"+start.EnvironmentVariables["PATH"];
#endif
        start.EnvironmentVariables["DSH_HOME"]=PrepareProfile();
        start.EnvironmentVariables["DSH_TELEMETRY_DISABLED"]="1";
        start.EnvironmentVariables["NODE_COMPILE_CACHE"]=Path.Combine(start.EnvironmentVariables["DSH_HOME"],"profiles",Profile,".code-cache");
        var url=new TaskCompletionSource<Uri>(TaskCreationOptions.RunContinuationsAsynchronously);
        var child=new Process{StartInfo=start,EnableRaisingEvents=true};
        server=child;
        DataReceivedEventHandler receive=(s,e)=>{
            string line=e.Data;
            if(String.IsNullOrEmpty(line))return;
            if(line.StartsWith(reviewChannel+":",StringComparison.Ordinal)){
                var payload=line.Substring(reviewChannel.Length+1);
#if VERIFY
                if(payload=="verified"){reviewVerified=true;Mark("Review tools connected");return;}
#endif
                if(!closing && IsHandleCreated)BeginInvoke((Action)(()=>RequestReview(payload)));
                return;
            }
            var match=Regex.Match(line,@"http://127\.0\.0\.1:[0-9]+/\?token=[a-zA-Z0-9._~-]+");
            if(match.Success)url.TrySetResult(new Uri(match.Value));
        };
        child.OutputDataReceived+=receive;
        child.ErrorDataReceived+=receive;
        child.Exited+=(s,e)=>{
            url.TrySetException(new IOException("Local chat service exited."));
            if(closing || !IsHandleCreated || IsDisposed)return;
            try{BeginInvoke((Action)(()=>{
                if(id==loadId && !closing)ChatFailed("Local service stopped.");
            }));}catch(InvalidOperationException){}
        };
        child.Start();
        Mark("DSH process started");
        child.BeginOutputReadLine();
        child.BeginErrorReadLine();
        if(await Task.WhenAny(url.Task,Task.Delay(35000))!=url.Task)throw new TimeoutException("Local server start timed out.");
        Uri local=await url.Task;
        Mark("DSH listening");
        return local;
    }
    async Task PrepareChatView(WebView2 pane,int id)
    {
        var env=await CoreWebView2Environment.CreateAsync(Desktop.BrowserFolder,Path.Combine(Desktop.Root,"ChatView"));
        if(id!=loadId)return;
        var options=env.CreateCoreWebView2ControllerOptions();
        options.IsInPrivateModeEnabled=true;
        await pane.EnsureCoreWebView2Async(env,options);
        Mark("AI WebView ready");
    }
    async void StartChat()
    {
        Mark("AI initialization");
        int id=++loadId;
        chatFailure=null;
        var pane=new WebView2{Visible=false};
        chat=pane;
        Controls.Add(pane);
        try {
            if(shellReady)await view.CoreWebView2.ExecuteScriptAsync("document.querySelector('#app').chatError(false)");
            if(id!=loadId)return;
            string exe=FindDsh();
            if(exe==null)throw new FileNotFoundException("DSH desktop runtime missing.");
            var service=StartServer(exe,id);
            await Task.WhenAll(service,PrepareChatView(pane,id));
            if(id!=loadId)return;
            Uri endpoint=await service;
            var core=pane.CoreWebView2;
            core.Settings.AreHostObjectsAllowed=false;
            core.Settings.IsWebMessageEnabled=true;
            core.Settings.AreDevToolsEnabled=false;
            core.Settings.IsPasswordAutosaveEnabled=false;
            core.Settings.IsGeneralAutofillEnabled=false;
            core.Settings.IsStatusBarEnabled=false;
            core.Settings.AreBrowserAcceleratorKeysEnabled=false;
            core.NewWindowRequested+=(s,e)=>e.Handled=true;
            core.PermissionRequested+=(s,e)=>e.State=CoreWebView2PermissionState.Deny;
            string origin=endpoint.GetLeftPart(UriPartial.Authority);
            core.NavigationStarting+=(s,e)=>e.Cancel=!e.Uri.StartsWith(origin+"/",StringComparison.Ordinal);
            var mounted=new TaskCompletionSource<bool>(TaskCreationOptions.RunContinuationsAsynchronously);
            core.WebMessageReceived+=(s,e)=>{
                if(e.Source.StartsWith(origin+"/",StringComparison.Ordinal) && e.WebMessageAsJson=="\"cosco-ready\"")
                    mounted.TrySetResult(true);
            };
            ApplyTheme();
            Mark("AI navigation");
            core.Navigate(endpoint.AbsoluteUri);
            if(await Task.WhenAny(mounted.Task,Task.Delay(30000))!=mounted.Task)
                throw new TimeoutException("Chat interface did not start.");
            if(id!=loadId)return;
            core.Settings.IsWebMessageEnabled=false;
            ready=true;
            Mark("AI plugin ready");
            ApplyTheme();
            LayoutChat();
        } catch(Exception ex){
            if(id==loadId)ChatFailed(ex.GetType().Name+": "+ex.Message);
        }
    }
    void ChatFailed(string error)
    {
        chatFailure=error;
        StopChat();
        if(shellReady)view.CoreWebView2.ExecuteScriptAsync("document.querySelector('#app').chatError(true)");
    }
    void StopChat()
    {
        ++loadId;
        ready=false;
        if(chat!=null){chat.Dispose();chat=null;}
        if(server!=null){
            try{if(!server.HasExited)server.Kill();}
            catch(InvalidOperationException){}
            catch(System.ComponentModel.Win32Exception){}
            server.Dispose();
            server=null;
        }
    }
    void CloseChat(){closing=true;StopChat();}
}
