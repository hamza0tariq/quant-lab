@echo off
setlocal
title Quant Lab - Complete System Test Suite
cd /d "%~dp0"
set "PYTHONPATH=%~dp0"

echo ==============================================================================
echo                 QUANT LAB UPGRADED - COMPLETE SYSTEM TEST SUITE
echo ==============================================================================
echo.
python tests\run_all_tests.py
echo.
pause
