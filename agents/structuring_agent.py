import logging
from langchain_aws import ChatBedrockConverse
from langchain_core.prompts import PromptTemplate
from langchain_core.output_parsers import StrOutputParser
import json

from agents.prompt_templates import STRUCTURING_PROMPT

logger = logging.getLogger("StructuringAgent")


class StructuringAgent:

    def __init__(self):
        self.llm = ChatBedrockConverse(
            model_id="cohere.command-r-plus-v1:0",
            region_name="us-east-1",
            temperature=0.1,
            max_tokens=4096
        )

    def run(self, state):

        text = state.get("translated_text", "")

        if not text:
            state["structured_data"] = {}
            return state

        prompt = PromptTemplate.from_template(STRUCTURING_PROMPT)
        chain = prompt | self.llm | StrOutputParser()

        try:
            response = chain.invoke({"text": text})

            structured_data = json.loads(response)

        except Exception as e:
            logger.error(f"Structuring failed: {e}")
            structured_data = {}

        state["structured_data"] = structured_data
        state["status"] = "structured"

        return state