' Starts Reachy.ps1 with no console window (the Start-menu and desktop shortcuts run this).
' Any arguments (for example -Sim) are passed on.
Option Explicit
Dim shell, fso, here, args, i
Set shell = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")
here = fso.GetParentFolderName(WScript.ScriptFullName)
args = ""
For i = 0 To WScript.Arguments.Count - 1
    args = args & " " & WScript.Arguments(i)
Next
shell.Run "powershell.exe -NoProfile -NonInteractive -ExecutionPolicy Bypass -STA -WindowStyle Hidden -File """ & _
    here & "\Reachy.ps1""" & args, 0, False
