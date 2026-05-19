import logging
import os
from importlib.util import find_spec
from contextlib import contextmanager

logger = logging.getLogger("Observability")

LANGFUSE_AVAILABLE = find_spec("langfuse") is not None


class LangFuseTracer:
    def __init__(self, project_name: str = "invoice-auditor"):
        self.project_name = project_name
        self.api_key = os.getenv("LANGFUSE_SECRET_KEY", "")
        self.public_key = os.getenv("LANGFUSE_PUBLIC_KEY", "")
        self.base_url = os.getenv("LANGFUSE_BASE_URL", "https://us.cloud.langfuse.com")
        self.enabled = LANGFUSE_AVAILABLE and bool(self.api_key) and bool(self.public_key)
        self._observation_stack = []

        if self.enabled:
            try:
                # Initialize Langfuse client
                from langfuse import Langfuse
                self.client = Langfuse(
                    secret_key=self.api_key,
                    public_key=self.public_key,
                    host=self.base_url
                )
                logger.info("LangFuse initialized successfully")
            except Exception as e:
                logger.warning("LangFuse initialization failed: %s", e)
                self.enabled = False
                self.client = None

    @contextmanager
    def trace(self, operation_name: str, metadata: dict = None):
        metadata = metadata or {}
        logger.info("Trace start: %s", operation_name)
        trace = None
        try:
            if self.enabled:
                # Get parent context if available
                parent_context = None
                if self._observation_stack:
                    parent_trace = self._observation_stack[-1]
                    from langfuse.types import TraceContext
                    parent_context = TraceContext(
                        trace_id=parent_trace['trace_id'],
                        parent_span_id=parent_trace['observation_id']
                    )
                
                # Create observation (span) with parent context
                trace = self.client.start_observation(
                    name=operation_name, 
                    as_type='span',
                    metadata=metadata, 
                    trace_context=parent_context
                )
                
                # Store trace info for nesting
                self._observation_stack.append({
                    'trace_id': trace.trace_id,
                    'observation_id': trace.id,
                    'object': trace
                })
                logger.info("Trace created: %s (parent: %s)", operation_name, 
                           "root" if not parent_context else parent_trace['observation_id'])
            yield trace
        except Exception as e:
            logger.warning("LangFuse trace failed: %s", e)
            yield
        finally:
            try:
                if trace:
                    trace.end()
                    logger.info("Trace ended: %s", operation_name)
            except Exception as e:
                logger.warning("Failed to end trace: %s", e)
            if self._observation_stack:
                self._observation_stack.pop()


def emit_trace_event(name: str, payload: dict = None):
    payload = payload or {}
    logger.info("Trace event: %s %s", name, payload)
    # Note: emit_trace_event is kept for backward compatibility
    # Tool tracing is now done through tracer.trace() context manager in mcp.py
