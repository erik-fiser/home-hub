Set objShell = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")
baseDir = fso.GetParentFolderName(WScript.ScriptFullName)
pythonwPath = baseDir & "\.venv\Scripts\pythonw.exe"
scriptPath = baseDir & "\hub.py"

If fso.FileExists(pythonwPath) Then
    objShell.CurrentDirectory = baseDir
    objShell.Run """" & pythonwPath & """ """ & scriptPath & """", 1, False
Else
    objShell.CurrentDirectory = baseDir
    objShell.Run """pythonw.exe"" """ & scriptPath & """", 1, False
End If