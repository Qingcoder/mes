@echo off
chcp 65001 >nul
cd /d "%~dp0"
title MES - Scheduled Doubao Design Check

set "CODEBUDDY_SKIP_GIT_BASH_CHECK=1"
set /p CODEBUDDY_AUTH_TOKEN=<"%~dp0.tmp-cli-token.txt"
set "NODE=C:\Users\15971\.workbuddy\binaries\node\versions\22.22.2-6\node.exe"
set "CLI=C:\Users\15971\AppData\Local\Programs\WorkBuddy\resources\app.asar.unpacked\cli\dist\codebuddy-lite-wb.mjs"
set "DESIGN=C:\Users\15971\Desktop\戴盟MES设计稿"
set "PROMPT=检查目录 C:\Users\15971\Desktop\戴盟MES设计稿（含子目录）是否有在 2026-11-29T12:55 之后新增或修改的设计稿/说明文件。若有更新：读取新增/更新的图片与文档，理解设计意图，在 C:\Users\15971\Desktop\MES 项目中自行继续开发；完成后重建前端/重启必要后端、自动验证页面、提交 Git（沿用仓库已有提交身份）。若没有更新，只报告未发现新设计。不要询问用户。"

"%NODE%" "%CLI%" -p -y --permission-mode auto --add-dir "%DESIGN%" "%PROMPT%" > "%~dp0.scheduled-design-check.log" 2>&1
