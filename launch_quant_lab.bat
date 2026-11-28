@echo off
setlocal enabledelayedexpansion

:: ====================================================================
:: QUANT LAB 24/7 AUTONOMOUS ENGINE - LOCAL LAUNCHER & TEST SUITE
:: Protocol v3.0 Certified Institutional Quant Engine
:: ====================================================================

title Quant Lab 24/7 Launcher
cd /d "%~dp0"
set "PYTHONPATH=%~dp0"

:: 1. Check Python Availability
python --version >nul 2>&1
if %errorlevel% neq 0 (
    echo [ERROR] Python is not found in system PATH.
    echo Please install Python 3.10+ and add it to PATH.
    pause
    exit /b 1
)

:: 2. CLI Argument Handling
if /i "%~1"=="web" goto :LAUNCH_WEB
if /i "%~1"=="test" goto :RUN_TESTS
if /i "%~1"=="daemon" goto :LAUNCH_DAEMON
if /i "%~1"=="bot" goto :LAUNCH_BOT
if /i "%~1"=="status" goto :CHECK_STATUS
if /i "%~1"=="reset" goto :RESET_LAB

:: 3. Interactive Menu
:MENU
cls
echo ==============================================================================
echo                      QUANT LAB 24/7 AUTONOMOUS ENGINE
echo             Autonomous Edge Research ^& Prop-Firm Qualification
echo ==============================================================================
echo  Current Directory : %~dp0
echo  Environment       : Local Windows Development / Testbed
echo ==============================================================================
echo.
echo   [1] Launch Web Terminal Dashboard  (FastAPI Server on http://127.0.0.1:8000)
echo   [2] Run Complete System Tests      (Executes All 20 Subsystem Module Tests)
echo   [3] Start 24/7 Master Daemon       (Autonomous FIFO Ingestion ^& WFO Worker)
echo   [4] Start Telegram Agent Bot       (Conversational Bot with Real-time Alerts)
echo   [5] View Live System Status        (Telemetry, Queues ^& AI Account Pool)
echo   [6] Reset Strategy ID ^& Clean Temp (Resets Counter to STRAT-001 ^& Clears Temp)
echo   [0] Exit
echo.
echo ==============================================================================
set /p "CHOICE=Select an option [0-6]: "

if "%CHOICE%"=="1" goto :LAUNCH_WEB
if "%CHOICE%"=="2" goto :RUN_TESTS
if "%CHOICE%"=="3" goto :LAUNCH_DAEMON
if "%CHOICE%"=="4" goto :LAUNCH_BOT
if "%CHOICE%"=="5" goto :CHECK_STATUS
if "%CHOICE%"=="6" goto :RESET_LAB
if "%CHOICE%"=="0" exit /b 0

echo [ERROR] Invalid selection. Please choose 0 to 6.
timeout /t 2 >nul
goto :MENU


:: --------------------------------------------------------------------
:: [1] LAUNCH WEB TERMINAL
:: --------------------------------------------------------------------
:LAUNCH_WEB
cls
echo ==============================================================================
echo                  LAUNCHING QUANT LAB WEB TERMINAL DASHBOARD
echo ==============================================================================
echo.
echo Starting FastAPI Web Server on http://127.0.0.1:8000 ...
echo Opening default web browser in 3 seconds...
echo Press CTRL+C at any time to shut down the server.
echo.

start "" "http://127.0.0.1:8000"
python -m uvicorn web_dashboard.backend.server:app --host 127.0.0.1 --port 8000 --reload
goto :MENU


:: --------------------------------------------------------------------
:: [2] RUN COMPLETE MODULAR TEST SUITE
:: --------------------------------------------------------------------
:RUN_TESTS
cls
echo ==============================================================================
echo                  RUNNING COMPLETE MODULAR TEST SUITE
echo ==============================================================================
echo.
echo Testing all 7 core subsystems:
echo  1. Common Subsystem      (Schemas, Queues, PhaseStore, StrategyID, Watchdog)
echo  2. AI Engine Subsystem   (Account Pool, Quota Tracker, CLI Drivers)
echo  3. Intake Subsystem      (Intake Coordinator, Knowledge Indexer, Scrapers)
echo  4. Quant Core Subsystem  (Anti-Overfitting, Adaptive WFO, D1, Regimes, Prop Sim)
echo  5. Agent Subsystem       (Quant Agent Core, Telegram Bot)
echo  6. Web Dashboard Backend (FastAPI Endpoints, Health Telemetry, Graph Stats)
echo  7. Master Daemon Subsystem (MasterQuantDaemon instantiation ^& polling)
echo.
echo ------------------------------------------------------------------------------

python tests\run_all_tests.py
set "TEST_EXIT_CODE=%errorlevel%"
if %TEST_EXIT_CODE% equ 0 (
    echo.
    echo ------------------------------------------------------------------------------
    echo [SUCCESS] ALL 20 MODULAR TESTS PASSED 100%%!
    echo Every subsystem in Quant Lab Upgraded is functional and verified.
    echo ------------------------------------------------------------------------------
) else (
    echo.
    echo ------------------------------------------------------------------------------
    echo [FAILURE] One or more tests encountered an error. Check output above.
    echo ------------------------------------------------------------------------------
)
echo.
if /i not "%~1"=="test" (
    pause
    goto :MENU
)
exit /b %TEST_EXIT_CODE%


:: --------------------------------------------------------------------
:: [3] START 24/7 AUTONOMOUS MASTER DAEMON
:: --------------------------------------------------------------------
:LAUNCH_DAEMON
cls
echo ==============================================================================
echo                 STARTING 24/7 AUTONOMOUS MASTER DAEMON
echo ==============================================================================
echo.
echo Starting non-blocking FIFO event loop...
echo Monitoring queues: intake, extraction, validation, mt5_parity, notifications.
echo Press CTRL+C to terminate.
echo.

python daemon\master_daemon.py
pause
goto :MENU


:: --------------------------------------------------------------------
:: [4] START TELEGRAM CONVERSATIONAL BOT
:: --------------------------------------------------------------------
:LAUNCH_BOT
cls
echo ==============================================================================
echo                   STARTING TELEGRAM CONVERSATIONAL BOT
echo ==============================================================================
echo.
echo Initializing Telegram long-polling bot...
echo Press CTRL+C to exit.
echo.

python agent\telegram_bot.py
pause
goto :MENU


:: --------------------------------------------------------------------
:: [5] CHECK CLUSTER STATUS
:: --------------------------------------------------------------------
:CHECK_STATUS
cls
echo ==============================================================================
echo                    QUANT LAB SYSTEM TELEMETRY ^& STATUS
echo ==============================================================================
echo.

python tools\status.py

echo.
echo ==============================================================================
if /i not "%~1"=="status" (
    pause
    goto :MENU
)
exit /b 0


:: --------------------------------------------------------------------
:: [6] RESET LAB TO STRAT-001 & CLEAN TEMP
:: --------------------------------------------------------------------
:RESET_LAB
cls
echo ==============================================================================
echo                    RESET STRATEGY COUNTER ^& CLEAN TEMP
echo ==============================================================================
echo.

python tools\reset.py

echo.
echo ==============================================================================
if /i not "%~1"=="reset" (
    pause
    goto :MENU
)
exit /b 0
