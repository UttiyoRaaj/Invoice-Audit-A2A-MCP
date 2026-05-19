import warnings
import os
import json
from pathlib import Path
from datetime import datetime
from dotenv import load_dotenv
from langgraph.graph import StateGraph, END

from config.logger import get_logger
from agents.core.initstate import InvoiceState
from agents.monitor_agent import load_metadata
from agents.rag_agents.indexing_agent import IndexingAgent
from agents.structuring_agent import StructuringAgent
from agents.invoice_validation_agent import load_rules
from agents.reporting_agent import ReportingAgent
from agents.ag2ag import FunctionA2AAgent, a2a_client, agent_discovery_as_dict, make_agent_skill
from agents.mcp import list_mcp_tools, set_tracer
from agents.bootstrap import register_agentic_components
from agents.observability import LangFuseTracer, emit_trace_event
from agents.rai_guardrails import RAIGuardrail
from agents.tools import (
    business_validation_tool,
    data_completeness_checker_tool,
    data_harvester_tool,
    insight_reporter_tool,
    invoice_watcher_tool,
    lang_bridge_tool,
)

# Load environment variables from .env file
load_dotenv()
warnings.filterwarnings("ignore")

# =========================
# Logging
# =========================
logger = get_logger("Main Pipeline")

# =========================
# Paths
# =========================
INCOMING_DIR = Path("data/incoming")
OUTPUT_DIR = Path("outputs")
RAW_JSON_DIR = OUTPUT_DIR / "before_audit_json"

REPORT_DIR = OUTPUT_DIR / "reports"


tracer = LangFuseTracer()
guardrail = RAIGuardrail()

# Set tracer for MCP tool tracing
set_tracer(tracer)


def register_agents():
    register_agentic_components()


register_agents()

# =========================
# Save pipeline state JSON
# =========================
def save_state_json(state: dict, outputdir: Path):
    outputdir.mkdir(parents=True, exist_ok=True)
    filename = os.path.basename(state.get("file_path", "unknown"))
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_file = outputdir / f"{filename}_{timestamp}.json"

    with open(output_file, "w", encoding="utf-8") as f:
        json.dump(state, f, indent=4, ensure_ascii=False)

    logger.info(f"💾 Saved: {output_file}")


# =========================
# LangGraph Nodes
# =========================

def extractor_node(state: InvoiceState) -> InvoiceState:
    logger.info("🔍 DataHarvesterTool running...")
    with tracer.trace("extractor_node", {"file": state.get("file_path") or "unknown"}):
        result = data_harvester_tool(state)
        emit_trace_event("extractor.completed", {"file": state.get("file_path")})
        return result


def translator_node(state: InvoiceState) -> InvoiceState:
    logger.info("🌐 LangBridgeTool running...")
    with tracer.trace("translator_node", {"file": state.get("file_path") or "unknown"}):
        result = lang_bridge_tool(state)
        emit_trace_event("translator.completed", {"confidence": result.get("translation_confidence")})
        return result


def structuring_node(state: InvoiceState) -> InvoiceState:
    logger.info("🧱 StructuringAgent running...")
    with tracer.trace("structuring_node", {"file": state.get("file_path") or "unknown"}):
        structurer = StructuringAgent()
        result = structurer.run(state)
        emit_trace_event("structuring.completed", {})
        return result


def validation_node(state: InvoiceState) -> InvoiceState:
    logger.info("✅ ValidationAgents running...")
    rules = load_rules()

    with tracer.trace("validation_node", {"file": state.get("file_path") or "unknown"}):
        with tracer.trace("data_completeness_check", {"file": state.get("file_path")}):
            state = data_completeness_checker_tool(state)
        with tracer.trace("business_validation", {"file": state.get("file_path")}):
            state = business_validation_tool(state)

        invoice_report = state.get("invoice_validation", {})
        business_report = state.get("business_validation", {})

        # =========================
        # MERGE REPORTS
        # =========================
        final_report = {
            "status": "approved",
            "errors": [],
            "warnings": []
        }

    # Merge errors & warnings
    final_report["errors"].extend(invoice_report.get("errors", []))
    final_report["errors"].extend(business_report.get("errors", []))

    final_report["warnings"].extend(invoice_report.get("warnings", []))
    final_report["warnings"].extend(business_report.get("warnings", []))

    # =========================
    # STATUS PRIORITY LOGIC
    # =========================
    priority = {
        "approved": 0,
        "flagged": 1,
        "manual_review": 2,
        "rejected": 3
    }

    statuses = [
        invoice_report.get("status", "approved"),
        business_report.get("status", "approved")
    ]

    final_status = max(statuses, key=lambda s: priority.get(s, 0))
    final_report["status"] = final_status

    # =========================
    # AUTO-APPROVAL LOGIC
    # =========================
    threshold = rules.get("validation_policies", {}).get(
        "auto_approve_confidence_threshold", 0.95
    )

    translation_conf = state.get("translation_confidence", 1.0)

    if final_status == "approved" and translation_conf >= threshold:
        final_report["final_decision"] = "approved"
    else:
        final_report["final_decision"] = "manual_review"

    # =========================
    # STORE IN STATE
    # =========================
    state["invoice_validation"] = invoice_report
    state["business_validation"] = business_report
    state["validation_report"] = final_report

    return state

def save_raw_node(state: InvoiceState) -> InvoiceState:
    logger.info("💾 Saving raw JSON...")
    with tracer.trace("save_raw_node", {"file": state.get("file_path") or "unknown"}):
        save_state_json(state, RAW_JSON_DIR)
        return state


def reporting_node(state: InvoiceState) -> InvoiceState:
    logger.info("📊 InsightReporterTool running...")

    with tracer.trace("reporting_node", {"file": state.get("file_path") or "unknown"}):
        with tracer.trace("insight_reporting", {"file": state.get("file_path")}):
            state = insight_reporter_tool(state)

        save_state_json(state, REPORT_DIR)
        with tracer.trace("html_report_generation", {"file": state.get("file_path")}):
            reporter = ReportingAgent()
            reporter.generate_html_report(state, REPORT_DIR)

        state["status"] = "completed"
        return state


def indexing_node(state: InvoiceState) -> InvoiceState:
    logger.info("🧱 IndexingAgent running...")
    with tracer.trace("indexing_node", {"file": state.get("file_path") or "unknown"}):
        indexer = IndexingAgent()
        indexer.index_invoice(state)
        state["status"] = "indexed"
        return state


# =========================
# Build LangGraph
# =========================
def build_graph():
    builder = StateGraph(InvoiceState)

    # Nodes
    builder.add_node("extract", extractor_node)
    builder.add_node("translate", translator_node)
    builder.add_node("structure", structuring_node)
    builder.add_node("validate", validation_node)
    builder.add_node("save_raw", save_raw_node)
    builder.add_node("report", reporting_node)
    builder.add_node("index", indexing_node)

    # Flow
    builder.set_entry_point("extract")

    builder.add_edge("extract", "translate")
    builder.add_edge("translate", "structure")
    builder.add_edge("structure", "validate")
    builder.add_edge("validate", "save_raw")
    builder.add_edge("save_raw", "report")
    builder.add_edge("report", "index")
    builder.add_edge("index", END)

    return builder.compile()


# =========================
# Initialize Graph
# =========================
graph = build_graph()

# =========================
# Run Pipeline via Graph
# =========================
def run_pipeline(file_path: str) -> InvoiceState:
    file_path = Path(file_path)

    logger.info(f"🚀 Running pipeline for: {file_path.name}")

    state: InvoiceState = InvoiceState(
        file_path=str(file_path),
        metadata=load_metadata(file_path),
        raw_text="",
        tables=[],
        structured_data={},
        translated_text="",
        original_language="",
        translation_confidence=1.0,
        invoice_validation={},
        business_validation={},
        validation_report={},
        audit_summary={},
        status="started"
    )

    try:
        with tracer.trace("invoice_processing_pipeline", {"file": str(file_path)}):
            result = graph.invoke(state)

        logger.info(f"✅ Pipeline completed: {file_path.name}")
        return result

    except Exception as e:
        logger.error(f"❌ Pipeline failed for {file_path.name}: {e}")

        state["status"] = "failed"
        state["error"] = str(e)

        return state


def _run_langgraph_a2a_task(payload):
    if isinstance(payload, dict):
        file_path = payload.get("file_path")
    else:
        file_path = payload

    if not file_path:
        return {
            "status": "failed",
            "error": "file_path is required",
        }

    return run_pipeline(str(file_path))


a2a_client.register(
    FunctionA2AAgent(
        name="LangGraphInvoiceAuditAgent",
        description="LangGraph agent that orchestrates the full invoice audit workflow.",
        framework="langgraph",
        skills=[
            make_agent_skill(
                skill_id="process_invoice",
                name="Process Invoice",
                description="Run extraction, translation, structuring, validation, reporting, and indexing for one invoice.",
                tags=["langgraph", "invoice-audit"],
                examples=["{\"file_path\": \"data/incoming/INV_EN_001.pdf\"}"],
            )
        ],
        handler=_run_langgraph_a2a_task,
    )
)


# =========================
# Process a single file
# =========================
def process_file(file_path: Path):
    return run_pipeline(str(file_path))


# =========================
# Main function
# =========================
def main():
    logger.info("🚀 Starting Invoice Auditor System...")

    try:
        # Start the invoice watcher
        logger.info("📡 Starting invoice watcher via MCP tool...")
        result = invoice_watcher_tool(INCOMING_DIR, process_file)

        if result.get("status") == "watching":
            logger.info("✅ Invoice watcher started successfully")
            logger.info("📁 Monitoring directory: %s", INCOMING_DIR)
            logger.info("🔄 System is now running. Press Ctrl+C to stop.")

            # Keep the main thread alive
            try:
                import time
                while True:
                    time.sleep(1)
            except KeyboardInterrupt:
                logger.info("🛑 Shutting down gracefully...")
                return 0
        else:
            logger.error("❌ Failed to start invoice watcher: %s", result.get("error"))
            return 1

    except Exception as e:
        logger.error("❌ Critical error in main(): %s", str(e))
        return 1


def query_invoices(question: str):
    """
    Query indexed invoices using RAG pipeline using a Google ADK agent.
    Applies RAI guardrails to user queries to detect sensitive content.
    """
    logger.info(f"RAG Query: {question}")

    # =========================
    # APPLY GUARDRAILS TO QUERY
    # =========================
    guardrail_result = guardrail.validate_prompt(question)
    
    if not guardrail_result.valid:
        logger.warning(f"Query blocked by guardrails: {guardrail_result.issues}")
        return {
            "question": question,
            "answer": f"⚠️ Your question contains sensitive content that cannot be processed. {' '.join(guardrail_result.issues)}",
            "evaluation": {},
            "documents": [],
            "guardrail_blocked": True,
            "guardrail_issues": guardrail_result.issues
        }

    try:
        result = a2a_client.invoke(
            receiver="RAGAgent",
            payload=question,
            sender="QueryService"
        )

        logger.info("RAG query successful")
        return result

    except Exception as e:
        logger.error(f"RAG query failed: {e}")

        return {
            "question": question,
            "answer": "Error occurred during query",
            "evaluation": {},
            "documents": [],
            "error": str(e)
        }


def discover_agents_and_tools():
    return {
        "tools": list_mcp_tools(),
        "agents": agent_discovery_as_dict(),
    }


# =========================
# Entry point
# =========================
if __name__ == "__main__":
    print(graph.get_graph().draw_ascii())
    main()
