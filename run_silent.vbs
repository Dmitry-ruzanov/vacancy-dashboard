Set fso = CreateObject("Scripting.FileSystemObject")
dir_ = fso.GetParentFolderName(WScript.ScriptFullName)
Set sh = CreateObject("WScript.Shell")
sh.CurrentDirectory = dir_
sh.Run Chr(34) & dir_ & "\run.bat" & Chr(34), 0, False
