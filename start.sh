#!/bin/bash

# QuantMC 启动脚本
# 用法: ./start.sh [mode]
# mode: dev (开发模式) | docker (Docker 模式) | build (构建镜像)

set -e

MODE=${1:-dev}

echo "🦞 QuantMC 启动脚本"
echo "模式: $MODE"
echo ""

case $MODE in
  dev)
    echo "📦 开发模式启动..."
    
    # 检查后端虚拟环境
    if [ ! -d "backend/venv" ]; then
      echo "创建后端虚拟环境..."
      cd backend && python3 -m venv venv && source venv/bin/activate && pip install -r requirements.txt && cd ..
    fi
    
    # 启动后端
    echo "启动后端服务..."
    cd backend
    source venv/bin/activate
    uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload &
    BACKEND_PID=$!
    cd ..
    
    # 等待后端启动
    sleep 3
    
    # 启动前端
    echo "启动前端服务..."
    cd frontend
    npm run dev -- --host 0.0.0.0 --port 3000 &
    FRONTEND_PID=$!
    cd ..
    
    echo ""
    echo "✅ 服务已启动!"
    echo "   前端: http://localhost:3000"
    echo "   后端: http://localhost:8000"
    echo "   API文档: http://localhost:8000/docs"
    echo ""
    echo "按 Ctrl+C 停止所有服务"
    
    # 等待子进程
    trap "kill $BACKEND_PID $FRONTEND_PID 2>/dev/null" EXIT
    wait
    ;;
    
  docker)
    echo "🐳 Docker 模式启动..."
    
    # 创建数据目录
    mkdir -p data
    
    # 启动服务
    docker-compose up -d
    
    echo ""
    echo "✅ 服务已启动!"
    echo "   前端: http://localhost:3000"
    echo "   后端: http://localhost:8000"
    echo "   API文档: http://localhost:8000/docs"
    echo ""
    echo "查看日志: docker-compose logs -f"
    echo "停止服务: docker-compose down"
    ;;
    
  build)
    echo "🔨 构建镜像..."
    docker-compose build --no-cache
    echo "✅ 镜像构建完成!"
    ;;
    
  stop)
    echo "🛑 停止服务..."
    docker-compose down
    echo "✅ 服务已停止"
    ;;
    
  *)
    echo "用法: $0 [dev|docker|build|stop]"
    echo "  dev    - 开发模式（本地启动）"
    echo "  docker - Docker 模式启动"
    echo "  build  - 构建 Docker 镜像"
    echo "  stop   - 停止 Docker 服务"
    exit 1
    ;;
esac
