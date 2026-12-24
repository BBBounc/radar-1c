using System;
using System.IO;
using System.Diagnostics;
class Radar {
    static int Main() {
        var folder = AppDomain.CurrentDomain.BaseDirectory;
        var python = Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.UserProfile), @".cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe");
        var venv = Path.Combine(folder, @".venv\Scripts\python.exe");
        if (File.Exists(venv)) python = venv;
        var info = new ProcessStartInfo(python,"launch.py") { WorkingDirectory=folder, UseShellExecute=false };
        try {
            using(var child=Process.Start(info)) {
                child.WaitForExit();
                if(child.ExitCode==0) return 0;
            }
        } catch(Exception e) { Console.WriteLine(e.Message); }
        Console.ReadLine();
        return 1;
    }
}

