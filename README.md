# Invoice Auditor AI System

An agentic AI-powered multilingual invoice validation system built with LangGraph, Google ADK, MCP (Model Context Protocol), and the A2A SDK.

## Architecture

- **LangGraph**: Orchestrates the invoice processing pipeline and is exposed as an A2A-discoverable workflow agent
- **MCP Tools**: Modular tool interfaces for different capabilities
- **Google ADK Agents**: Specialized agents for watcher, ERP validation, and invoice RAG tasks
- **A2A SDK**: Agent cards, skills, capabilities, discovery, and message invocation
- **Observability**: LangFuse integration for tracing and monitoring
- **RAI Guardrails**: Responsible AI safety measures

## Quick Start

### Prerequisites
- Python 3.10+
- Virtual environment tools

### Setup

1. **Clone and setup environment:**
   ```bash
   cd /path/to/invoice-auditor
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```

2. **Configure environment variables:**
   Copy the example file and edit your local `.env` file with your API keys:
   ```bash
   cp .env.example .env
   ```
   Then update `.env` with your values:
   ```env
   ERP_BASE_URL=http://localhost:8000
   MCP_SERVER_URL=http://localhost:8100/mcp
   LANGFUSE_SECRET_KEY=your_LANGFUSE_SECRET_KEY
   LANGFUSE_PUBLIC_KEY=your_LANGFUSE_PUBLIC_KEY
   LANGFUSE_BASE_URL=https://us.cloud.langfuse.com
   ```

   > `.env` is ignored by Git and should not be committed.


3. **Start the system:**
   ```bash
   ./start.sh
   ```

   Or start components individually:

   **Terminal 1 - Mock ERP Backend:**
   ```bash
   source .venv/bin/activate
   uvicorn mock_erp.app:app --reload --host 0.0.0.0 --port 8000
   ```

   **Terminal 2 - MCP Tool Server:**
   ```bash
   source .venv/bin/activate
   uvicorn agents.mcp_server:app --host 0.0.0.0 --port 8100
   ```

   **Terminal 3 - Invoice Pipeline:**
   ```bash
   source .venv/bin/activate
   MCP_SERVER_URL=http://localhost:8100/mcp python lgflow.py
   ```

   **Terminal 4 - Streamlit UI:**
   ```bash
   source .venv/bin/activate
   streamlit run ui/streamlit_app.py
   ```

## Usage

1. **Access the UI** at `http://localhost:8501`
2. **Drop invoice files** into `data/incoming/` directory
3. **Monitor processing** through the UI dashboard
4. **Review audit reports** and make manual decisions

## Components

### MCP Tools
- `InvoiceWatcherTool`: Monitors file system for new invoices
- `DataHarvesterTool`: Extracts text and tables from documents
- `LangBridgeTool`: Translates non-English invoices
- `DataCompletenessCheckerTool`: Validates data completeness
- `BusinessValidationTool`: Cross-checks against ERP system
- `InsightReporterTool`: Generates audit reports

MCP tools are plain functions decorated with `@mcp_tool` in `agents/tools/`. The LangGraph pipeline imports and calls those functions directly; when `MCP_SERVER_URL` is configured, the decorator dispatches JSON-serializable tools to the hosted MCP server. `InvoiceWatcherTool` remains local because it passes a live Python callback to the file watcher.

The MCP tool server is implemented with the official Python MCP SDK in `agents/mcp_sdk.py` and mounted by `agents/mcp_server.py`. It exposes:
- `GET /health`: server health and registered tools
- `POST /mcp`: SDK Streamable HTTP MCP transport for `initialize`, `tools/list`, and `tools/call`
- `GET /mcp/tools`: compatibility tool discovery for local testing
- `POST /mcp/tools/{tool_name}/call`: compatibility direct tool call endpoint for local testing

### A2A Agents
- `LangGraphInvoiceAuditAgent`: LangGraph workflow agent for end-to-end invoice processing
- `InvoiceWatcherAgent`: File system monitoring
- `BusinessValidationAgent`: ERP validation
- `RAGAgent`: Question-answering over indexed invoices

### Pipeline Flow
1. **Extract**: OCR and text extraction
2. **Translate**: Language detection and translation
3. **Structure**: Parse into structured data
4. **Validate**: Business rule and ERP validation
5. **Report**: Generate audit reports
6. **Index**: Add to RAG vector store

## API Endpoints

### Mock ERP API
- `GET /`: Health check
- `GET /po/{po_number}`: Get purchase order details
- `GET /vendor_name/{vendor_name}`: Get vendor details

## Configuration

### Rules Engine
Edit `config/rules.yaml` to customize validation rules.

### Logging
Logs are stored in `logs/` directory with structured logging.

## Development

### Project Structure
```
├── agents/                 # Agent implementations
│   ├── core/              # Core types and state
│   ├── tools/             # MCP tool wrappers
│   ├── google_adk/        # Google ADK agents
│   ├── rag_agents/        # RAG pipeline components
│   └── ...
├── config/                # Configuration files
├── data/                  # Sample data and mock ERP
├── ui/                    # Streamlit UI
├── outputs/               # Generated reports and data
├── vector_store/          # FAISS vector indices
└── mock_erp/              # Mock ERP backend
```

### Adding New Tools
1. Create a plain function in `agents/tools/`
2. Decorate it with `@mcp_tool(name="YourToolName", description="...")`
3. Export it from `agents/tools/__init__.py`
4. Call it directly from the pipeline node that needs it

### Adding New Agents
1. Create a Google ADK agent by extending `GoogleADKAgent`, or wrap a framework-owned callable with `FunctionA2AAgent`
2. Declare capabilities as A2A SDK `AgentSkill`s or capability mappings
3. Register it through `a2a_client.register(...)`
4. Invoke it with `a2a_client.invoke(...)` and discover it through agent cards

## Troubleshooting

### Common Issues

1. **Import errors**: Ensure virtual environment is activated
2. **LangFuse not working**: Check API keys in `.env`
3. **File watcher not triggering**: Check file permissions on `data/incoming/`
4. **OCR failures**: Ensure Tesseract is installed for image processing

### Logs
Check `logs/` directory for detailed error information.

## License

This project is for demonstration purposes.
