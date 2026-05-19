#!/bin/bash

# Invoice Auditor Startup Script
# This script starts all components of the Invoice Auditor system

echo "🚀 Starting Invoice Auditor System..."

# Check if virtual environment exists
if [ ! -d ".venv" ]; then
    echo "❌ Virtual environment not found. Please run: python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt"
    exit 1
fi

# Activate virtual environment
echo "📦 Activating virtual environment..."
source .venv/bin/activate

# Create necessary directories
echo "📁 Creating directories..."
mkdir -p data/incoming data/demo_incoming outputs/before_audit_json outputs/reports logs vector_store/invoices_faiss

# Start Mock ERP Backend (in background)
echo "🏭 Starting Mock ERP Backend on port 8000..."
uvicorn mock_erp.app:app --reload --host 0.0.0.0 --port 8000 &
ERP_PID=$!
echo "ERP Backend started with PID: $ERP_PID"

# Wait a moment for ERP to start
sleep 3

# Start MCP Tool Server (in background)
echo "🧰 Starting MCP Tool Server on port 8100..."
MCP_SERVER_MODE=server uvicorn agents.mcp_server:app --host 0.0.0.0 --port 8100 &
MCP_PID=$!
echo "MCP Tool Server started with PID: $MCP_PID"

# Wait a moment for MCP server to start
sleep 2

# Start Invoice Pipeline/Watcher (in background)
echo "🔍 Starting Invoice Pipeline..."
MCP_SERVER_URL=http://localhost:8100/mcp python lgflow.py &
PIPELINE_PID=$!
echo "Pipeline started with PID: $PIPELINE_PID"

# Wait a moment for pipeline to start
sleep 2

# Start Streamlit UI (in foreground - this will block)
echo "🖥️  Starting Streamlit UI on port 8501..."
echo ""
echo "📋 System Status:"
echo "   • Mock ERP: http://localhost:8000"
echo "   • MCP Tool Server: http://localhost:8100/mcp"
echo "   • Streamlit UI: http://localhost:8501"
echo "   • Invoice Watcher: Monitoring data/incoming/"
echo ""
echo "🛑 Press Ctrl+C to stop all services"

# Function to cleanup on exit
cleanup() {
    echo ""
    echo "🛑 Shutting down services..."
    kill $PIPELINE_PID 2>/dev/null
    kill $MCP_PID 2>/dev/null
    kill $ERP_PID 2>/dev/null
    echo "✅ All services stopped"
    exit 0
}

# Set trap for cleanup
trap cleanup SIGINT SIGTERM

# Start Streamlit (this will run in foreground)
streamlit run ui/streamlit_app.py --server.port 8501 --server.address 0.0.0.0

# If we get here, cleanup
cleanup
