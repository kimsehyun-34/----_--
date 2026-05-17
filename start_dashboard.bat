@echo off
cd /d "d:\한국주식_분석"
"C:\Users\AISW0\AppData\Local\Programs\Python\Python310\python.exe" -m streamlit run dashboard.py --server.port 8501 --server.headless true --browser.gatherUsageStats false > logs\dashboard.log 2>&1
