@echo off
chcp 65001 >nul
echo ========================================
echo  数据要素资讯采集与智能问答系统
echo ========================================
echo.
echo  请选择操作：
echo  1. 手动采集资讯
echo  2. 启动定时采集服务
echo  3. 启动问答 Web 界面
echo  4. 构建知识库
echo  5. 退出
echo.

set /p choice="请输入编号 (1-5): "

if "%choice%"=="1" (
    echo.
    echo 正在采集资讯...
    python collector/crawler.py
    echo.
    echo 采集完成！
    pause
)
if "%choice%"=="2" (
    echo.
    echo 启动定时采集服务（每天 09:00 自动执行）...
    python scheduled_crawler.py
    pause
)
if "%choice%"=="3" (
    echo.
    echo 启动 Streamlit Web 界面...
    echo 浏览器访问 http://localhost:8501
    echo.
    streamlit run qa/app.py
    pause
)
if "%choice%"=="4" (
    echo.
    echo 正在构建知识库...
    python -c "from qa.vector_store import build_knowledge_base; build_knowledge_base()"
    echo.
    echo 知识库构建完成！
    pause
)
if "%choice%"=="5" (
    exit /b
)
