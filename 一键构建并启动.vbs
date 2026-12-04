Option Explicit
Dim ws, root, fe, be, ret, pyw

Set ws = CreateObject("WScript.Shell")
root = Left(WScript.ScriptFullName, InStrRev(WScript.ScriptFullName, "\") - 1)
fe = root & "\frontend"
be = root & "\backend"
pyw = be & "\.venv\Scripts\pythonw.exe"

ws.CurrentDirectory = fe
ret = ws.Run("cmd /c node node_modules\vite\bin\vite.js build", 0, True)
If ret <> 0 Then
    MsgBox "前端构建失败，退出码：" & ret, 16, "戴盟 MES 启动失败"
    WScript.Quit
End If

ws.CurrentDirectory = be
ws.Run "cmd /c """ & pyw & """ -m uvicorn app.main:app --host 0.0.0.0 --port 8007 > server_8007.log 2>&1", 0, False
ws.Run "cmd /c """ & pyw & """ -m uvicorn app.main:app --host 0.0.0.0 --port 8443 --ssl-keyfile certs\mes.key --ssl-certfile certs\mes.crt > server_8443.log 2>&1", 0, False

WScript.Sleep 6000
ws.Run "cmd /c start """" msedge ""https://10.30.111.223:8443/login""", 1, False
