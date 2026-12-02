' james_signals.vbs — autostart the James signal pipe (hidden) at login
Set sh = CreateObject("WScript.Shell")
sh.CurrentDirectory = "C:\Trading\james-signals"
sh.Run "cmd /c python james_pipe.py >> run_stdout.log 2>&1", 0, False
