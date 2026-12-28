using System;
using System.Diagnostics;
using System.IO;
using System.Text;
using System.Threading.Tasks;
using System.Windows.Forms;

sealed partial class Workbench
{
    Panel roadHost;
    Process roadWorker;
    int roadTop,roadBottom;
    bool roadReady;
    string roadPending;
    bool PanelCommand(string command){
        if(command=="load-stability"){LoadStability();return true;}
        if(command.StartsWith("stable-save:",StringComparison.Ordinal)){
            var parts=command.Split(new[]{':'},3);int id;
            if(parts.Length==3 && int.TryParse(parts[1],out id)){
                string name=SavePreview(parts[2]);
                view.CoreWebView2.ExecuteScriptAsync("document.getElementById('app').receive("+id+",JSON.stringify({name:"+QuoteJs(name??"")+"}))");
            }
            return true;
        }
        if(command.StartsWith("road:",StringComparison.Ordinal)){
            int y,bottom;
            var bounds=command.Substring(5).Split(':');
            if(bounds.Length==2 && int.TryParse(bounds[0],out y) && int.TryParse(bounds[1],out bottom)){
                roadBottom=Math.Max(0,Math.Min(bottom,ClientSize.Height));
                roadTop=Math.Max(0,Math.Min(y,ClientSize.Height));
                if(roadTop>0 && (roadWorker==null||roadWorker.HasExited))StartRoad();
                LayoutRoad();
            }
            return true;
        }
        if(command.StartsWith("road-input:",StringComparison.Ordinal)){
            SendRoad(command.Substring(11));return true;
        }
        return false;
    }
    async void LoadStability(){
        try{
            var script=File.ReadAllText(Path.Combine(Desktop.Project,"src","stability-panel.js"));
            await view.CoreWebView2.ExecuteScriptAsync(script+"\ndocument.getElementById('app').stabilityReady()");
        }catch(Exception ex){if(!IsDisposed)Desktop.Error(ex);}
    }
    void LayoutRoad(){
        if(roadHost==null||closing)return;
        roadHost.Bounds=new System.Drawing.Rectangle(0,roadTop,ClientSize.Width,Math.Max(1,ClientSize.Height-roadTop-roadBottom));
        bool visible=roadReady&&roadTop>0&&!onChat&&!covered;
        roadHost.Visible=visible;
        if(visible)roadHost.BringToFront();
    }
    void StartRoad(){
        if(roadHost==null){
            roadHost=new Panel{Visible=false,BackColor=System.Drawing.Color.White};
            Controls.Add(roadHost);
        }
        roadReady=false;LayoutRoad();
        string exe=Path.Combine(Desktop.Project,@"runtime\venv\Scripts\python.exe");
        var info=new ProcessStartInfo(exe,"-I -B -X utf8 \""+Path.Combine(Desktop.Project,"src","bend_panel.py")+"\" "+roadHost.Handle.ToInt64()){
            UseShellExecute=false,CreateNoWindow=true,WorkingDirectory=Desktop.Project,
            RedirectStandardInput=true,RedirectStandardOutput=true,RedirectStandardError=true,
            StandardOutputEncoding=Encoding.UTF8,StandardErrorEncoding=Encoding.UTF8
        };
        info.EnvironmentVariables["MPLCONFIGDIR"]=Path.Combine(Desktop.Root,"matplotlib");
        info.EnvironmentVariables["COSCO_DATA"]=Desktop.Root;
        foreach(string k in new[]{"PYTHONHOME","PYTHONPATH","QT_PLUGIN_PATH","QT_QPA_PLATFORM_PLUGIN_PATH","QT_QPA_PLATFORM"})info.EnvironmentVariables.Remove(k);
        try{
            if(roadWorker!=null)roadWorker.Dispose();
            roadWorker=Process.Start(info);
            ListenRoad(roadWorker);
        }catch(Exception ex){Desktop.Error(ex);}
    }
    async void SendRoad(string data){
        if(data.Length>1500000||data.Contains("\n")||data.Contains("\r"))return;
        if(!roadReady){roadPending=data;return;}
        try{
            var bytes=Encoding.UTF8.GetBytes(data+"\n");
            await roadWorker.StandardInput.BaseStream.WriteAsync(bytes,0,bytes.Length);
            await roadWorker.StandardInput.BaseStream.FlushAsync();
        }catch(Exception ex){if(!closing)Desktop.Error(ex);}
    }
    async void ListenRoad(Process worker){
                var stderr=worker.StandardError.ReadToEndAsync();
        try{
            while(!closing && worker==roadWorker){
                var line=await worker.StandardOutput.ReadLineAsync();
                if(line==null)break;

                if(closing||worker!=roadWorker)return;
                if(line.Length>3000000 || !line.StartsWith("{"))continue;
                await view.CoreWebView2.ExecuteScriptAsync("document.getElementById('app').roadUpdate(JSON.parse("+QuoteJs(line)+"))");
                if(!roadReady && line.Contains("\"model\":")){
                    roadReady=true;LayoutRoad();
                    if(roadPending!=null){SendRoad(roadPending);roadPending=null;}
                }
            }
            if(!closing && worker==roadWorker){
                roadReady=false;LayoutRoad();
                var error=await stderr;
#if VERIFY
                Console.WriteLine(error);
#endif
                if(!closing)await view.CoreWebView2.ExecuteScriptAsync("document.getElementById('app').roadUpdate({error:'弯道面板已停止，请切换模块重试。'})");
            }
        }catch(Exception ex){if(!closing && !IsDisposed)Desktop.Error(ex);}
    }
    void CloseRoad(){
        var worker=roadWorker;roadWorker=null;
        if(worker==null)return;
        try{worker.StandardInput.Close();}catch{}
        worker.Dispose();
    }
}
