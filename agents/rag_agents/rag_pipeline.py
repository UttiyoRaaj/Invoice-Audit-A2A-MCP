from agents.rag_agents.retrieval_agent import RetrievalAgent
from agents.rag_agents.augmentation_agent import AugmentationAgent
from agents.rag_agents.generation_agent import GenerationAgent
from agents.rag_agents.reflection_agent import ReflectionAgent


class RAGPipeline:
    def __init__(self):
        self.retriever = RetrievalAgent()
        self.augmentor = AugmentationAgent()
        self.generator = GenerationAgent()
        self.reflector = ReflectionAgent()

    # =========================
    # Main Query Flow
    # =========================
    def query(self, question: str):

        self.retriever = RetrievalAgent()
        self.augmentor = AugmentationAgent()
        self.generator = GenerationAgent()
        self.reflector = ReflectionAgent()

        # 🔍 Step 1: Retrieve
        retrieved_docs = self.retriever.retrieve(
            query=question,
            k=8
        )

        # 🧠 Step 2: Augment (rerank + filter)
        refined_docs = self.augmentor.augment(
            query=question,
            docs=retrieved_docs
        )

        # 🤖 Step 3: Generate Answer
        answer = self.generator.generate(question, refined_docs)

        # 🧠 Step 4: Compute Evaluation Metrics
        retrieval_evaluation = {
            "answer_relevance": self.retriever.compute_answer_relevance(question, answer),
            "groundedness": self.retriever.compute_groundedness(answer, refined_docs),
            "context_relevance": self.retriever.compute_context_relevance(refined_docs)
        }

        reflection_evaluation = self.reflector.evaluate(question, answer, refined_docs)

        evaluation = {
            # "retrieval": retrieval_evaluation,
            "reflection": reflection_evaluation
        }

        return {
            "question": question,
            "answer": answer,
            "evaluation": evaluation,
            "documents": refined_docs
        }