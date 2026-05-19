import os
import json
from pathlib import Path

from langchain_classic.text_splitter import RecursiveCharacterTextSplitter
from langchain_community.vectorstores import FAISS
from langchain_community.embeddings import BedrockEmbeddings
from langchain_classic.schema import Document
from rich import print

VECTOR_STORE_PATH = Path("vector_store/invoices_faiss")
FAISS_INDEX_FILE = VECTOR_STORE_PATH / "index.faiss"
FAISS_STORE_FILE = VECTOR_STORE_PATH / "index.pkl"



class IndexingAgent:
    def __init__(self):
        self.embeddings = BedrockEmbeddings(model_id="amazon.titan-embed-text-v1")
        self.splitter = RecursiveCharacterTextSplitter(
            chunk_size=800,
            chunk_overlap=150
        )

    def index_invoice(self, state: dict) -> None:
        """Incrementally index one invoice per workflow execution"""

        VECTOR_STORE_PATH.mkdir(parents=True, exist_ok=True)

        invoice_id = state['structured_data']['invoice_number']
        translated_text = state.get('translated_text')
        report_summery = state.get('audit_summary')
        
        combined_text = f"""
        INVOICE TEXT:
        {translated_text}

        AUDIT REPORT SUMMARY:
        {report_summery}
        """
        
        chunks = self.splitter.split_text(combined_text)

        documents = [
            Document(
                page_content=chunk,
                metadata={"invoice_id": invoice_id}
            )
            for chunk in chunks
        ]

        if self._faiss_exists():
            vector_store = FAISS.load_local(
                VECTOR_STORE_PATH,
                self.embeddings,
                allow_dangerous_deserialization=True
            )
            if self._invoice_already_indexed(vector_store, invoice_id):
                return
            vector_store.add_documents(documents)
        else:
            vector_store = FAISS.from_documents(documents, self.embeddings)

        vector_store.save_local(VECTOR_STORE_PATH)
        print(f"✅ Indexed invoice {invoice_id} with {len(documents)} chunks")


    def index_feedback(self, filename: str, feedback: dict) -> None:
        """Index user feedback for an invoice"""

        VECTOR_STORE_PATH.mkdir(parents=True, exist_ok=True)

        # Load the report to get the actual invoice_number
        report_path = f"outputs/reports/{filename}"
        if os.path.exists(report_path):
            with open(report_path) as f:
                report = json.load(f)
            invoice_id = report.get("structured_data", {}).get("invoice_number", filename.split(".")[0])
        else:
            invoice_id = filename.split(".")[0]

        human_decision = feedback.get('human_decision', 'unknown')
        human_notes = feedback.get('notes', '')
        human_timestamp = feedback.get('timestamp', '')
        manual_approval_flag = 'yes' if human_decision in ['approved', 'rejected', 'manual_review'] else 'no'

        feedback_text = f"""
        USER FEEDBACK:
        Invoice ID: {invoice_id}
        Feedback Source: human
        Manual Approval: {manual_approval_flag}
        Human Decision: {human_decision}
        Notes: {human_notes}
        Timestamp: {human_timestamp}
        """

        chunks = self.splitter.split_text(feedback_text)

        documents = [
            Document(
                page_content=chunk,
                metadata={"invoice_id": invoice_id, "type": "feedback"}
            )
            for chunk in chunks
        ]

        if self._faiss_exists():
            vector_store = FAISS.load_local(
                VECTOR_STORE_PATH,
                self.embeddings,
                allow_dangerous_deserialization=True
            )
            vector_store.add_documents(documents)
        else:
            vector_store = FAISS.from_documents(documents, self.embeddings)

        vector_store.save_local(VECTOR_STORE_PATH)
        print(f"✅ Indexed feedback for invoice {invoice_id}")


    def _faiss_exists(self) -> bool:
        return FAISS_INDEX_FILE.exists() and FAISS_STORE_FILE.exists()
    
    def _invoice_already_indexed(self, vector_store: FAISS, invoice_id: str) -> bool:
        
        results = vector_store.similarity_search(
            query="invoice existence check",
            k=1,
            filter={"invoice_id": invoice_id}
        )
        return len(results)> 0
    
