@echo off
rem Start the desktop widget on Windows: double-click this file, or run it with options if you like.
rem The first time it installs what it needs, which takes a minute or two.
cd /d "%~dp0"
if exist .venv\Scripts\python.exe goto packages
py -3 -m venv .venv 2>nul || python -m venv .venv
if exist .venv\Scripts\python.exe goto packages
echo Python 3 is missing. Get it at https://www.python.org/downloads/ and run this again.
pause
exit /b 1

:packages
.venv\Scripts\python.exe -c "import pygame, PySide6.QtWidgets" 2>nul && goto start
.venv\Scripts\python.exe -m pip install pygame-ce PySide6-Essentials && goto start
echo The installation did not work. The reason is above.
pause
exit /b 1

:start
.venv\Scripts\python.exe get_pictures.py && goto cat
echo The pictures could not be downloaded. The reason is above.
pause
exit /b 1

:cat
start "" .venv\Scripts\pythonw.exe widget.py %*
echo The cat is on. Its menu is the cat's head next to the clock; it may be behind the ^^ arrow.
echo Next time, open Cat Shelf from the Start menu.
timeout /t 6 >nul
