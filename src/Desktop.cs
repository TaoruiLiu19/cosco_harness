using System;
using System.Drawing;
using System.IO;
using System.Reflection;
using System.Runtime.InteropServices;
using System.Threading;
using System.Web;
using System.Windows.Forms;
using Microsoft.Web.WebView2.Core;
using Microsoft.Web.WebView2.WinForms;

[assembly: AssemblyTitle("中远海运大件运输综合验算系统")]
[assembly: AssemblyProduct("中远海运大件运输综合验算系统")]
[assembly: AssemblyVersion("0.9.0.0")]

static class Desktop
{
    public const string Title = "中远海运大件运输综合验算系统";
#if PORTABLE
    public static readonly string Project = AppDomain.CurrentDomain.BaseDirectory;
    public static readonly string BrowserFolder = Path.Combine(Project,@"runtime\WebView2");
#else
    public static readonly string Project = Path.GetFullPath(Path.Combine(AppDomain.CurrentDomain.BaseDirectory, @"..\.."));
    public static readonly string BrowserFolder = null;
#endif
#if VERIFY
#if PORTABLE
    public static readonly string Root = Path.Combine(Path.GetTempPath(),"CoscoPortableCheck-"+Guid.NewGuid().ToString("N"));
#else
    public static readonly string Root = Path.Combine(AppDomain.CurrentDomain.BaseDirectory, "desktop-test");
#endif
    const string Channel = @"Local\CoscoBid.Workbench.Test.";
#else
#if PORTABLE
    public static readonly string Root = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"CoscoEngineering","Workbench");
#else
    public static readonly string Root = Path.Combine(Project,"build","dev-profile");
#endif
    const string Channel = @"Local\CoscoBid.Workbench.";
#endif
    public static string Photo(string name)
    {
        return "data:image/jpeg;base64," + Convert.ToBase64String(File.ReadAllBytes(Path.Combine(Project,"assets",name)));
    }
    public static string Page()
    {
        string css=File.ReadAllText(Path.Combine(Project,"src","style.css"));
        string js=File.ReadAllText(Path.Combine(Project,"src","schema.js"))+"\n"+File.ReadAllText(Path.Combine(Project,"src","forms.js"))+"\n"+File.ReadAllText(Path.Combine(Project,"src","cad-blocks.js"))+"\n"+File.ReadAllText(Path.Combine(Project,"src","drawings.js"))+"\n"+File.ReadAllText(Path.Combine(Project,"src","workbench.js"));
        return "<!doctype html><html lang='zh-CN'><head><meta charset='UTF-8'>"+
            "<meta http-equiv='Content-Security-Policy' content=\"default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data: blob:; frame-src blob: 'self' about:; form-action 'none'\">"+
            "<title>"+Title+"</title></head><body style='margin:0'><div id='app'></div><script>"+
            "const style="+HttpUtility.JavaScriptStringEncode(css,true)+",logo='"+Photo("cosco.jpg")+"';\n"+
            js+"\nwindow.coscoDesktopPanels=true;mount(document.querySelector('#app'),'desktop');</script></body></html>";
    }
    public static void Error(Exception error)
    {
#if VERIFY
        Console.Error.WriteLine(error);
#else
        MessageBox.Show("工作台无法打开，请检查源码目录及 WebView2 运行时。\n\n"+error.Message,Title,MessageBoxButtons.OK,MessageBoxIcon.Error);
#endif
        Environment.ExitCode=1;
    }
    [STAThread]
    static void Main()
    {
        try {
            bool first;
            string user=System.Security.Principal.WindowsIdentity.GetCurrent().User.Value;
            using(var wake=new EventWaitHandle(false,EventResetMode.AutoReset,Channel+user,out first)){
                if(!first){wake.Set();return;}
                Application.EnableVisualStyles();
                Application.SetCompatibleTextRenderingDefault(false);
                Directory.CreateDirectory(Root);
                Run(AppDomain.CurrentDomain.BaseDirectory,wake);
            }
        } catch(Exception ex){Error(ex);}
    }
    [System.Runtime.CompilerServices.MethodImpl(System.Runtime.CompilerServices.MethodImplOptions.NoInlining)]
    static void Run(string folder, EventWaitHandle wake)
    {
        CoreWebView2Environment.SetLoaderDllFolderPath(folder);
        using(var window=new Workbench(wake)) Application.Run(window);
    }
}
sealed partial class Workbench : Form
{
    readonly WebView2 view=new WebView2();
    readonly NotifyIcon tray=new NotifyIcon();
    readonly ContextMenuStrip menu=new ContextMenuStrip();
    readonly System.Windows.Forms.Timer poll=new System.Windows.Forms.Timer {Interval=250};
    readonly Icon brand;
    readonly Icon small;
    readonly Label loading=new Label{Dock=DockStyle.Fill,Text="正在打开中远海运大件运输综合验算系统…",TextAlign=ContentAlignment.MiddleCenter,ForeColor=Color.FromArgb(0,78,140)};
    [StructLayout(LayoutKind.Sequential)]
    struct FrameRect { public int Left,Top,Right,Bottom; }
    [DllImport("dwmapi.dll")]
    static extern int DwmGetWindowAttribute(IntPtr handle,int attribute,out FrameRect bounds,int size);
    [DllImport("user32.dll")]
    static extern bool SetWindowPos(IntPtr handle,IntPtr after,int x,int y,int width,int height,uint flags);
    Rectangle VisibleFrame()
    {
        FrameRect box;
        if(DwmGetWindowAttribute(Handle,9,out box,Marshal.SizeOf(typeof(FrameRect)))!=0)return Rectangle.Empty;
        return Rectangle.FromLTRB(box.Left,box.Top,box.Right,box.Bottom);
    }
    bool pendingFrameCheck;
    void FitMaximizedFrame()
    {
        if(!Visible || WindowState!=FormWindowState.Maximized)return;
        // Window bounds include an invisible resize margin. Compare the actual
        // DWM frame with the current monitor's work area, preserving that margin.
        var work=Screen.FromHandle(Handle).WorkingArea;
        var frame=VisibleFrame();
        if(frame.IsEmpty || frame==work || !work.IntersectsWith(frame))return;
        var rect=Bounds;
        SetWindowPos(Handle,IntPtr.Zero,rect.Left+work.Left-frame.Left,rect.Top+work.Top-frame.Top,
            rect.Width+work.Width-frame.Width,rect.Height+work.Height-frame.Height,0x14);
    }
    protected override void WndProc(ref Message message)
    {
        base.WndProc(ref message);
        // Recheck after changes to monitor, scaling or the taskbar work area.
        if(message.Msg==0x02E0 || message.Msg==0x007E || message.Msg==0x001A)
            pendingFrameCheck=true;
    }
    public Workbench(EventWaitHandle wake)
    {
        Text=Desktop.Title;
        StartPosition=FormStartPosition.Manual;
        BackColor=Color.White;
        var area=Screen.FromPoint(Cursor.Position).WorkingArea;
        MinimumSize=new Size(620,460);
        var width=Math.Min(1380,area.Width*9/10);
        var height=Math.Min(940,area.Height*9/10);
        Bounds=new Rectangle(area.X+(area.Width-width)/2,area.Y+(area.Height-height)/2,width,height);
        WindowState=FormWindowState.Maximized;
        brand=new Icon(Path.Combine(Desktop.Project,"assets","cosco.ico"),new Size(48,48));
        small=new Icon(brand,SystemInformation.SmallIconSize);
        Icon=brand;
        tray.Icon=small;
        tray.Text=Desktop.Title;
        menu.Items.Add("AI工作",null,(s,e)=>SelectPage(true));
        menu.Items.Add("验算工作台",null,(s,e)=>SelectPage(false));
        menu.Items.Add(new ToolStripSeparator());
        menu.Items.Add("退出工作台",null,(s,e)=>Close());
        tray.ContextMenuStrip=menu;
        tray.MouseClick+=(s,e)=>{if(e.Button==MouseButtons.Left)RestoreWindow();};
        tray.Visible=true;
        poll.Tick+=(s,e)=>{
            if(wake.WaitOne(0))RestoreWindow();
            if(pendingFrameCheck){FitMaximizedFrame();pendingFrameCheck=false;}
        };
        poll.Start();
        view.Dock=DockStyle.Fill;
        ClientSizeChanged+=(s,e)=>{pendingFrameCheck=true;LayoutChat();};
        Controls.Add(view);
        Controls.Add(loading);
        loading.BringToFront();
        Shown+=Initialize;
    }
    void RestoreWindow()
    {
        if(!Visible) Show();
        if(WindowState==FormWindowState.Minimized) WindowState=FormWindowState.Maximized;
        Activate();
        BringToFront();
        view.Focus();
    }
    async void Initialize(object sender,EventArgs args)
    {
        Mark("window shown");
        pendingFrameCheck=true;
        try {
            StartChat();
            var env=await CoreWebView2Environment.CreateAsync(Desktop.BrowserFolder,Path.Combine(Desktop.Root,"WebView"));
            if(IsDisposed)return;
            await view.EnsureCoreWebView2Async(env);
            if(IsDisposed)return;
            var core=view.CoreWebView2;
            var options=core.Settings;
            options.AreHostObjectsAllowed=false;
            options.AreBrowserAcceleratorKeysEnabled=false;
            options.AreDevToolsEnabled=false;
            options.AreDefaultContextMenusEnabled=false;
            options.IsGeneralAutofillEnabled=false;
            options.IsPasswordAutosaveEnabled=false;
            options.IsStatusBarEnabled=false;
            options.IsSwipeNavigationEnabled=false;
            core.NewWindowRequested+=(s,e)=>e.Handled=true;
            // Only the single in-memory document provided by NavigateToString may open.
            bool initial=true;
            core.NavigationStarting+=(s,e)=>{
                e.Cancel=!initial || !(e.Uri=="about:blank" || e.Uri.StartsWith("data:text/html",StringComparison.OrdinalIgnoreCase));
                initial=false;
#if VERIFY
                Console.WriteLine("Navigation: "+e.Uri.Substring(0,Math.Min(e.Uri.Length,24)));
#endif
            };
            core.PermissionRequested+=(s,e)=>e.State=CoreWebView2PermissionState.Deny;
            core.WebMessageReceived+=(s,e)=>{
                if(e.Source!=core.Source)return;
                var command=e.TryGetWebMessageAsString();
                BeginInvoke((Action)(()=>{
                    if(PanelCommand(command))return;
                    if(command=="load-hoist")LoadHoist(core);
                    else if(command=="load-survey")LoadModule(core,"survey");
                    else if(command=="load-lashing")LoadModule(core,"lashing");
                    else if(command.StartsWith("save:",StringComparison.Ordinal))SavePreview(command.Substring(5));
                    else if(command.StartsWith("engine:"))Engineering(command);
                    else if(command.StartsWith("agent:"))ReplyToAgent(command.Substring(6));
                    else if(command.StartsWith("draft:"))DraftReview(command.Substring(6));
                    else HandleCommand(command);
                }));
            };
            core.NavigationCompleted+=Ready;
            core.NavigateToString(Desktop.Page());
        } catch(Exception ex){Fail(ex);}
    }
    async void LoadHoist(CoreWebView2 core){
        try{
            var script=File.ReadAllText(Path.Combine(Desktop.Project,"src","hoist-panel.js"));
            await core.ExecuteScriptAsync(script);
            await core.ExecuteScriptAsync("document.getElementById(\"app\").hoistReady()");
        }catch(Exception ex){if(!IsDisposed)Desktop.Error(ex);}
    }
    async void LoadModule(CoreWebView2 core,string name){
        try{
            var script=File.ReadAllText(Path.Combine(Desktop.Project,"src",name+"-panel.js"));
            await core.ExecuteScriptAsync(script);
            await core.ExecuteScriptAsync("document.getElementById(\"app\").extraReady(\""+name+"\")");
        }catch(Exception ex){if(!IsDisposed)Desktop.Error(ex);}
    }
    string SavePreview(string message)
    {
        int split=message.IndexOf('\n');
        if(split<1 || split>128 || message.Length>144000000)return null;
        string name=message.Substring(0,split);
        if(name.IndexOfAny(Path.GetInvalidFileNameChars())>=0)return null;
        string data=message.Substring(split+1);
        string ext=Path.GetExtension(name).ToLowerInvariant();
        bool binary=ext==".dxf"||ext==".png"||ext==".docx"||ext==".html"||ext==".zip"||ext==".csv"||ext==".db"||ext==".pdf";
        if(!binary && ext!=".json" && ext!=".svg" && ext!=".model" && ext!=".stab_model" && ext!=".trans_model")return null;
#if VERIFY
        if(binary)File.WriteAllBytes(Path.Combine(Desktop.Root,"sample"+ext),Convert.FromBase64String(data));
        else File.WriteAllText(Path.Combine(Desktop.Root,"sample"+ext),data);
        return name;
#else
        try {
            using(var picker=new SaveFileDialog()){
                picker.Filter=ext.Substring(1).ToUpperInvariant()+" 文件 (*"+ext+")|*"+ext;
                picker.FileName=name;
                picker.RestoreDirectory=true;
                if(picker.ShowDialog(this)==DialogResult.OK){
                    if(!String.Equals(Path.GetExtension(picker.FileName),ext,StringComparison.OrdinalIgnoreCase))
                        throw new IOException("文件扩展名应为 "+ext);
                    if(binary)File.WriteAllBytes(picker.FileName,Convert.FromBase64String(data));
                    else File.WriteAllText(picker.FileName,data);
                    return Path.GetFileName(picker.FileName);
                }
            }
        } catch(Exception ex){
            MessageBox.Show(this,ex.Message,"无法保存文件",MessageBoxButtons.OK,MessageBoxIcon.Warning);
        }
        return null;
#endif
    }
    async void Ready(object sender,CoreWebView2NavigationCompletedEventArgs args)
    {
        try {
            if(!args.IsSuccess) throw new IOException(args.WebErrorStatus.ToString());
            var shellOpen=await view.CoreWebView2.ExecuteScriptAsync("document.querySelector('#app').shadowRoot.querySelector('#desk').open");
            if(IsDisposed)return;
            if(shellOpen!="true")throw new InvalidDataException("The workbench did not open.");
            shellReady=true;
            if(Array.IndexOf(Environment.GetCommandLineArgs(),"--workbench")>=0)
                await view.CoreWebView2.ExecuteScriptAsync("document.querySelector('#app').selectPage('home')");
            if(chatFailure!=null)await view.CoreWebView2.ExecuteScriptAsync("document.querySelector('#app').chatError(true)");
            loading.Visible=false;
            Mark("shell usable");
            view.Focus();
#if VERIFY
            await Verify();
#endif
        } catch(Exception ex){Fail(ex);}
    }
    void Fail(Exception ex)
    {
        if(IsDisposed || Disposing)return;
        Desktop.Error(ex);
        Close();
    }
    protected override void Dispose(bool disposing)
    {
        if(disposing && !IsDisposed) {
            CloseRoad();
            CloseChat();
            poll.Dispose();
            tray.Visible=false;
            tray.Dispose();
            menu.Dispose();
            Icon=null;
            small.Dispose();
            brand.Dispose();
        }
        base.Dispose(disposing);
    }
}
