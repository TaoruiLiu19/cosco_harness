using System;
using System.Diagnostics;
using System.IO;
using System.Text;
using System.Threading.Tasks;
using System.Web;
using System.Windows.Forms;

sealed partial class Workbench
{
    static string QuoteJs(string s){return HttpUtility.JavaScriptStringEncode(s,true);}
    static string RunLocal(string kind,string json)
    {
        string exe=Path.Combine(Desktop.Project,@"runtime\venv\Scripts\python.exe");
        if(!File.Exists(exe))throw new IOException("随附的 Python 环境缺失，请完整解压工作台目录。");
        var utf8=new UTF8Encoding(false);
        string script=kind=="lashing"?"lashing_bridge.py":kind=="survey"?"survey_bridge.py":"engineering.py";
        string args="-I -B -X utf8 \""+Path.Combine(Desktop.Project,"src",script)+"\""+(kind=="lashing"||kind=="survey"?"":" "+kind);
        var start=new ProcessStartInfo(exe,args){
            WorkingDirectory=Desktop.Project, UseShellExecute=false,CreateNoWindow=true,
            RedirectStandardOutput=true,RedirectStandardError=true,RedirectStandardInput=true,
            StandardOutputEncoding=utf8,StandardErrorEncoding=utf8
        };
        start.EnvironmentVariables["COSCO_DATA"]=Desktop.Root;
        start.EnvironmentVariables["MPLCONFIGDIR"]=Path.Combine(Desktop.Root,"matplotlib");
        start.EnvironmentVariables.Remove("PYTHONHOME");
        start.EnvironmentVariables.Remove("PYTHONPATH");
        using(var p=Process.Start(start)){
            var output=p.StandardOutput.ReadToEndAsync();
            var errors=p.StandardError.ReadToEndAsync();
            var bytes=utf8.GetBytes(json);
            p.StandardInput.BaseStream.Write(bytes,0,bytes.Length);
            p.StandardInput.Close();
            if(!p.WaitForExit(kind=="hoist"||kind=="stability"||kind=="lashing"||kind=="survey"?240000:90000)){p.Kill();throw new TimeoutException("本次任务超时，已中止。");}
            if(p.ExitCode!=0 || String.IsNullOrWhiteSpace(output.Result))
                throw new IOException("本机模块执行失败，请检查依赖或文件。"+(errors.Result.Length<300?errors.Result:""));
            return output.Result;
        }
    }
    async void Engineering(string command)
    {
        string[] parts=command.Split(new[]{':'},4);
        int id;
        if(parts.Length!=4||!int.TryParse(parts[1],out id))return;
        string kind=parts[2],data=parts[3],reply;
        try {
            if(kind=="verifyarchive"){
                using(var picker=new OpenFileDialog()){
                    picker.Filter="复核资料|*.zip";picker.RestoreDirectory=true;
                    if(picker.ShowDialog(this)!=DialogResult.OK)throw new OperationCanceledException("已取消选择。");
                    data="{\"path\":\"/api/verify\",\"data\":"+QuoteJs(picker.FileName)+"}";kind="stability";
                }
            }else if(kind=="document"){
                using(var picker=new OpenFileDialog()){
                    picker.Filter="方案与计算书|*.docx;*.xlsx;*.pdf";
                    picker.RestoreDirectory=true;
                    if(picker.ShowDialog(this)!=DialogResult.OK)throw new OperationCanceledException("已取消导入。");
                    data=QuoteJs(picker.FileName);
                }
            }else if(kind!="stability"&&kind!="stable"&&kind!="lift"&&kind!="bend"&&kind!="hoist"&&kind!="export"&&kind!="lashing"&&kind!="survey")return;
            if(data.Length>(kind=="survey"?24000000:2000000))throw new IOException("输入超过本版容量。");
            reply=await Task.Run(()=>RunLocal(kind,data));
        } catch(Exception ex){reply="{\"error\":"+QuoteJs(ex.Message)+"}";}
        if(!closing && !IsDisposed)await view.CoreWebView2.ExecuteScriptAsync("document.getElementById('app').receive("+id+","+QuoteJs(reply)+")");
    }

    // Only the companion DSH process can exchange tool requests over its redirected streams.
    readonly string reviewChannel=Guid.NewGuid().ToString("N");
    readonly System.Threading.SemaphoreSlim agentWriter=new System.Threading.SemaphoreSlim(1,1);
    async void DraftReview(string request)
    {
        if(closing||!onChat||request.Length>650||!ready||chat==null)return;
        // Draft only. Never submit or replace text already entered by the user.
        try{
            await chat.CoreWebView2.ExecuteScriptAsync(@"(()=>{
                const input=document.querySelector('[contenteditable=true]');
                if(!input || !input.getClientRects().length || input.textContent.trim() || input.querySelector('img,[contenteditable=false]'))return;
                input.focus();
                document.execCommand('insertText',false,"+QuoteJs(request)+@");
            })()");
        }catch(InvalidOperationException){}catch(System.Runtime.InteropServices.COMException){}
    }
    async void RequestReview(string payload)
    {
        if(closing||!shellReady||payload.Length>360000)return;
        await view.CoreWebView2.ExecuteScriptAsync("document.getElementById('app').review("+QuoteJs(payload)+")");
    }
    async void ReplyToAgent(string payload)
    {
        if(server==null||closing||payload.Length>400000)return;
        await agentWriter.WaitAsync();
        try {
            if(server==null||closing)return;
            await server.StandardInput.WriteLineAsync(reviewChannel+":"+Convert.ToBase64String(Encoding.UTF8.GetBytes(payload)));
        } catch(IOException){} catch(InvalidOperationException){} finally{agentWriter.Release();}
    }
}
