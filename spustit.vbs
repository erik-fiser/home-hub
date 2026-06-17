CreateObject("WScript.Shell").Run "pythonw """ & _
    CreateObject("Scripting.FileSystemObject") _
    .GetParentFolderName(WScript.ScriptFullName) & "\hub.py""", 0, False