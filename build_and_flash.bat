@echo off
set "IDF_PATH=D:\espidfcode\.espressif\v5.5.3\esp-idf"
set "IDF_TOOLS_PATH=C:\Espressif"
set "PYTHONPATH=C:\Espressif\tools\python\v5.5.3\venv\Lib\site-packages"
set "PATH=C:\Espressif\tools\python\v5.5.3\venv\Scripts;%IDF_PATH%\tools;%PATH%"

echo Activating ESP-IDF environment...
call "%IDF_PATH%\export.bat"

echo Building and flashing...
python "%IDF_PATH%\tools\idf.py" -p COM13 build flash
