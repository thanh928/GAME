@echo off
chcp 65001 >nul
cd /d "%~dp0"
title VO LAM GIANG HO - 2 BAN TAY

echo ================================================
echo       VO LAM GIANG HO - PHIEN BAN 2D HD
echo ================================================
echo.
where py >nul 2>nul
if errorlevel 1 (
  echo [LOI] Khong tim thay Python Launcher.
  echo Hay cai Python 3.11 va chon Add Python to PATH.
  pause
  exit /b 1
)
py -3.11 -c "import pygame, cv2, mediapipe" >nul 2>nul
if errorlevel 1 (
  echo Dang cai thu vien can thiet...
  py -3.11 -m pip install pygame opencv-python mediapipe==0.10.21
  if errorlevel 1 (
    echo [LOI] Cai thu vien that bai. Kiem tra Internet va thu lai.
    pause
    exit /b 1
  )
)
if not exist "%~dp0vo_lam_hand_hd_fixed.py" (
  echo [LOI] Thieu vo_lam_hand_hd_fixed.py
  pause
  exit /b 1
)
if not exist "%~dp0vo_lam_kiem_khach_sheet.png" (
  echo [LOI] Thieu vo_lam_kiem_khach_sheet.png
  pause
  exit /b 1
)
if not exist "%~dp0vo_lam_hd_background.png" (
  echo [LOI] Thieu vo_lam_hd_background.png
  pause
  exit /b 1
)
echo Dang khoi dong game...
echo Nhan ESC de thoat, R de choi lai.
echo.
py -3.11 "%~dp0vo_lam_hand_hd_fixed.py"
echo.
echo Game da dong hoac gap loi. Neu co loi, chup man hinh cua so nay gui lai.
pause
