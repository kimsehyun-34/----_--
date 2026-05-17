@echo off
chcp 65001 > nul
echo ===================================================
echo  한국 주식 커뮤니티 통합 크롤러
echo ===================================================

set PYTHON=C:\Users\AISW0\AppData\Local\Programs\Python\Python310\python.exe

if "%1"=="help" (
    %PYTHON% main.py --list-platforms
    echo.
    echo 사용법:
    echo   run.bat                       전체 크롤링 (주요 종목)
    echo   run.bat naver                 네이버만
    echo   run.bat naver dcinside        복수 플랫폼
    echo   run.bat test                  빠른 테스트 (1페이지씩)
    goto END
)

if "%1"=="test" (
    %PYTHON% test_crawl.py
    goto END
)

if "%1"=="" (
    %PYTHON% main.py --platform naver dcinside clien fmkorea --stocks major --max-pages 50
) else (
    %PYTHON% main.py --platform %* --stocks major
)

:END
pause
