from agents.google_adk.base import GoogleADKAgent
from agents.rag_agents.rag_pipeline import RAGPipeline


class GoogleADKRAGAgent(GoogleADKAgent):
    def __init__(self):
        super().__init__(
            name="RAGAgent",
            description="Google ADK agent that answers questions over indexed invoices.",
            capabilities={
                "query_rag": "Answer invoice-related questions using the indexed vector store"
            },
        )
        self.pipeline = RAGPipeline()

    def perform_task(self, payload: str) -> dict:
        return self.pipeline.query(payload)
