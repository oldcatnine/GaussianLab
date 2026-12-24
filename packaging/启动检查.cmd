@echo off
setlocal DisableDelayedExpansion
for /f "tokens=2 delims=:" %%C in ('chcp') do set "original_cp=%%C"
chcp 65001 >nul
pushd "%~dp0" || exit /b 1
if not exist ".\GaussianLab.exe" goto incomplete
if not exist ".\_internal\" goto incomplete
echo 正在启动 GaussianLab。正常退出后本窗口会自动关闭。
".\GaussianLab.exe"
set "app_exit=%errorlevel%"
if "%app_exit%"=="0" goto done
echo GaussianLab 异常退出，返回码 %app_exit%。
if "%app_exit%"=="-1073741819" goto access_error
echo 请检查运行依赖和当前用户 GaussianLab 日志目录。
goto hold
:access_error
echo 0xC0000005 表示本机组件访问冲突。若开着游戏加加等叠加层，请先正常退出它们再试。
echo 如仍然失败，请记录发生问题的操作和显示驱动版本。
goto hold
:incomplete
set "app_exit=2"
echo 找不到程序或运行库。请完整解压 Windows 便携包后再启动。
:hold
echo 需要查看离线示例时，请打开 docs\项目学习手册.html。
pause
:done
popd
if defined original_cp chcp %original_cp% >nul
exit /b %app_exit%
