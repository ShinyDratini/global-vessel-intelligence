@echo off
setlocal

REM ====================================================
REM Global Vessel Intelligence System (GVIS)
REM Automated Pipeline Execution
REM ====================================================

cd /d "%~dp0.."

if errorlevel 1 exit /b 1

REM Allow custom Python executable configuration
if not defined GVIS_PYTHON_EXE (
    set "GVIS_PYTHON_EXE=%USERPROFILE%\anaconda3\envs\gvis\python.exe"
)

set "PYTHON_EXE=%GVIS_PYTHON_EXE%"

REM Create logs directory if required
if not exist "logs" mkdir "logs"

REM Validate Python executable
if not exist "%PYTHON_EXE%" (
    echo Python executable not found.
    echo Please configure GVIS_PYTHON_EXE.
    exit /b 1
)

REM Record execution start
echo. >> "logs\scheduler_execution.log"
echo ================================================== >> "logs\scheduler_execution.log"
echo Pipeline started: %date% %time% >> "logs\scheduler_execution.log"

REM Execute GVIS pipeline
"%PYTHON_EXE%" -u -m src.pipeline.run_pipeline %* >> "logs\scheduler_execution.log" 2>&1

REM Capture pipeline exit code
set "EXIT_CODE=%ERRORLEVEL%"

echo Pipeline completed: %date% %time% >> "logs\scheduler_execution.log"
echo Exit code: %EXIT_CODE% >> "logs\scheduler_execution.log"
echo ================================================== >> "logs\scheduler_execution.log"

exit /b %EXIT_CODE%