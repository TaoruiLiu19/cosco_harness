using System;
using System.IO;
using System.Diagnostics;
using System.Reflection;
using System.Windows.Forms;

[assembly:AssemblyTitle("中远海运大件运输综合验算系统（预览）")]
[assembly:AssemblyVersion("0.1.0.0")]
internal static class Launcher
{
    const string AppName = "DeepSeek Harness.exe";
    const string Title = "中远海运大件运输综合验算系统";
    static bool Valid(string exe)
    {
        if (String.IsNullOrWhiteSpace(exe) || !File.Exists(exe) ||
            !String.Equals(Path.GetFileName(exe), AppName, StringComparison.OrdinalIgnoreCase)) return false;
        return File.Exists(Path.Combine(Path.GetDirectoryName(exe), "resources", "app.asar"))
            && FileVersionInfo.GetVersionInfo(exe).ProductName == "DeepSeek Harness";
    }
    static string Locate(string memo)
    {
        if (File.Exists(memo)) {
            var last = File.ReadAllText(memo).Trim();
            if (Valid(last)) return last;
        }
        foreach (var proc in Process.GetProcessesByName("DeepSeek Harness")) {
            using (proc) {
                try {
                    string exe = proc.MainModule.FileName;
                    if (Valid(exe)) return exe;
                } catch (System.ComponentModel.Win32Exception) {}
                  catch (InvalidOperationException) {}
            }
        }
        foreach (string dir in new string[] {
            Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"Programs"),
            Environment.GetFolderPath(Environment.SpecialFolder.ProgramFiles)
        }) {
            var exe = Path.Combine(dir, "DeepSeek Harness", AppName);
            if (Valid(exe)) return exe;
        }
        using (var dialog = new OpenFileDialog()) {
            dialog.Title = "请选择本机已安装的 DeepSeek Harness 桌面程序";
            dialog.Filter = "DeepSeek Harness|DeepSeek Harness.exe";
            dialog.CheckFileExists=true;
            if (dialog.ShowDialog()!=DialogResult.OK) return null;
            if (!Valid(dialog.FileName)) throw new IOException("未找到完整的桌面版，请选择安装目录中的 DeepSeek Harness.exe。");
            return dialog.FileName;
        }
    }
    // Write a complete file once, never replace settings changed by the host.
    static void Seed(string resource, string target)
    {
        if (File.Exists(target)) return;
        string temp=target+"."+Guid.NewGuid().ToString("N")+".tmp";
        using (var stream=Assembly.GetExecutingAssembly().GetManifestResourceStream(resource))
        using (var output=new FileStream(temp,FileMode.CreateNew,FileAccess.Write,FileShare.None))
            stream.CopyTo(output);
        try { File.Move(temp,target); }
        catch (IOException) { if (!File.Exists(target)) throw; }
        finally { if (File.Exists(temp)) File.Delete(temp); }
    }
    [STAThread]
    static int Main()
    {
        try {
            Application.EnableVisualStyles();
#if VERIFY
            string root=Path.Combine(AppDomain.CurrentDomain.BaseDirectory,"smoke-final");
#else
            string root=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),
                "CoscoBidPreview","v0.1.0");
#endif
            string memo=Path.Combine(root,"desktop.path");
            string exe=Locate(memo);
            if (exe==null) return 0;
            string home=Path.Combine(root,"home");
            string profile=Path.Combine(home,"profiles","desktop");
            string plugin=Path.Combine(profile,"node_modules","dsh-cosco-workbench");
            Directory.CreateDirectory(plugin);
            foreach(string file in new[]{"package.json","index.js","client.js","cordis.patch.yml"})
                Seed("module."+file, Path.Combine(plugin,file));
            Seed("profile",Path.Combine(profile,"package.json"));
            Seed("defaults",Path.Combine(profile,"cordis.patch.yml"));
            File.WriteAllText(memo,exe);
            var start=new ProcessStartInfo(exe);
            start.UseShellExecute=false;
            start.WorkingDirectory=Path.GetDirectoryName(exe);
            start.EnvironmentVariables["DSH_HOME"]=home;
            start.Arguments="--user-data-dir=\""+Path.Combine(root,"shell")+"\"";
#if VERIFY
            start.Arguments+=" --enable-logging=file --log-file=\""+Path.Combine(root,"test.log")+"\"";
            start.WindowStyle=ProcessWindowStyle.Hidden;
#endif
            using (var app=Process.Start(start)) {
#if VERIFY
                File.WriteAllText(Path.Combine(root,"test.pid"),app.Id.ToString());
#endif
            }
            return 0;
        } catch(Exception ex) {
#if VERIFY
            Console.Error.WriteLine(ex.Message);
#else
            MessageBox.Show("未能启动公司版。请检查桌面程序和当前账户的目录权限。\n\n"+ex.Message,
                Title,MessageBoxButtons.OK,MessageBoxIcon.Error);
#endif
            return 1;
        }
    }
}
