from agents.ag2ag import a2a_client


def register_agentic_components(include_watcher_agent: bool = True, include_rag_agent: bool = True):
    """Import MCP tools and register A2A agents used by the invoice auditor."""
    import agents.tools  # noqa: F401 - imports register @mcp_tool functions

    from agents.google_adk.business_validation_adk_agent import GoogleADKBusinessValidationAgent

    a2a_client.register(GoogleADKBusinessValidationAgent())

    if include_watcher_agent:
        from agents.google_adk.invoice_watcher_adk_agent import GoogleADKInvoiceWatcherAgent

        a2a_client.register(GoogleADKInvoiceWatcherAgent())

    if include_rag_agent:
        from agents.google_adk.rag_adk_agent import GoogleADKRAGAgent

        a2a_client.register(GoogleADKRAGAgent())
