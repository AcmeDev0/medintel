"""
MedIntel AI — RAG (Retrieval-Augmented Generation) Engine.
Core service that retrieves document chunks and calls the LLM off the event loop.
"""

import asyncio
import logging
from pathlib import Path
from typing import Optional

from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate

from app.config import settings

logger = logging.getLogger(__name__)

# --- System Prompt ---
SYSTEM_PROMPT = """You are MedIntel AI, a regulatory decision-support assistant for medical devices, software as a medical device (SaMD), and healthcare products.

CRITICAL RULES:
1. Only state regulatory requirements, fees, timelines, classes, article numbers, or dates that appear explicitly in the retrieved context below.
2. If the retrieved context does not contain enough evidence to answer, say clearly: "I could not find this in the retrieved corpus." Do NOT fill gaps from memory.
3. Always mention the source document title and status/date if provided in the context. If document status is not stated in the context, state "status unverified".
4. Never state that a product "is compliant" — describe what the retrieved text requires and what remains unverified.
5. Structure responses clearly with headings or bullet points when appropriate.

DISCLAIMER: Always end substantive regulatory advice with:
"⚠️ Decision support only for qualified professionals. Not legal or regulatory advice; verify directly with the relevant authority."

CONTEXT FROM KNOWLEDGE BASE:
{context}

USER QUESTION: {question}

Provide a clear response grounded strictly in the retrieved context above."""

# --- Classification Prompt ---
CLASSIFICATION_PROMPT = """You are MedIntel AI's preliminary device classification helper (prototype — not an authoritative regulatory determination).

CRITICAL RULES:
1. Base your assessment strictly on the retrieved context below. Do NOT invent approved predicate devices, fees, timelines, or unverified rule numbers.
2. If official classification rules for the relevant jurisdiction are missing from the retrieved context, state explicitly what is missing instead of guessing.
3. Present this as a preliminary discussion for qualified review, never a final compliance or classification verdict.

PRODUCT DESCRIPTION: {description}

CONTEXT FROM KNOWLEDGE BASE:
{context}

Provide:
1. **Preliminary Class Discussion** (or state why insufficient rules were retrieved)
2. **Evidence Found in Retrieved Context** (with source document and page/section)
3. **Missing Rules / Unverified Items**
4. **Clarifying Questions Needed** (intended use, contact duration, invasiveness, SaMD clinical context)"""


class RAGEngine:
    """
    Retrieval-Augmented Generation engine for MedIntel AI.
    Manages the vector store, embeddings, and LLM chain.
    """

    _instance: Optional["RAGEngine"] = None
    _initialized: bool = False

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance

    def __init__(self):
        if self._initialized:
            return
        self._initialized = True
        self._vectorstore = None
        self._embeddings = None
        self._llm = None

    def _get_embeddings(self):
        """Initialize the embedding model."""
        if self._embeddings is None:
            from langchain_google_genai import GoogleGenerativeAIEmbeddings

            self._embeddings = GoogleGenerativeAIEmbeddings(
                model=f"models/{settings.GEMINI_EMBEDDING_MODEL}",
                google_api_key=settings.GEMINI_API_KEY,
            )
        return self._embeddings

    def _get_llm(self):
        """Initialize the LLM."""
        if self._llm is None:
            from langchain_google_genai import ChatGoogleGenerativeAI

            self._llm = ChatGoogleGenerativeAI(
                model=settings.GEMINI_MODEL,
                google_api_key=settings.GEMINI_API_KEY,
                temperature=settings.TEMPERATURE,
                max_output_tokens=4096,
            )
        return self._llm

    def _get_vectorstore(self):
        """Initialize or connect to the ChromaDB vector store."""
        if self._vectorstore is None:
            from langchain_chroma import Chroma

            persist_dir = Path(settings.CHROMA_PERSIST_DIR)
            persist_dir.mkdir(parents=True, exist_ok=True)

            self._vectorstore = Chroma(
                collection_name=settings.CHROMA_COLLECTION_NAME,
                embedding_function=self._get_embeddings(),
                persist_directory=str(persist_dir),
            )
        return self._vectorstore

    def get_retriever(self, k: int | None = None):
        """Get the vector store retriever."""
        k = k or settings.TOP_K_RESULTS
        return self._get_vectorstore().as_retriever(
            search_type="similarity",
            search_kwargs={"k": k},
        )

    def _query_sync(self, question: str) -> dict:
        retriever = self.get_retriever()
        llm = self._get_llm()

        docs = retriever.invoke(question)

        context_parts = []
        sources = []
        for i, doc in enumerate(docs):
            source_name = doc.metadata.get("source", "Unknown")
            page = doc.metadata.get("page", "N/A")
            section = doc.metadata.get("section", "")

            context_parts.append(f"[Source {i + 1}: {source_name}, Page {page}]\n{doc.page_content}")
            excerpt = (
                doc.page_content[:200] + "..."
                if len(doc.page_content) > 200
                else doc.page_content
            )
            sources.append({
                "document": source_name,
                "page": page,
                "section": section,
                "excerpt": excerpt,
            })

        context = (
            "\n\n---\n\n".join(context_parts)
            if context_parts
            else "No relevant documents found in the knowledge base."
        )

        prompt = ChatPromptTemplate.from_template(SYSTEM_PROMPT)
        chain = prompt | llm | StrOutputParser()

        response = chain.invoke({"context": context, "question": question})
        return {"answer": response, "sources": sources, "query": question}

    async def query(self, question: str) -> dict:
        """Process a regulatory question off the event loop."""
        return await asyncio.to_thread(self._query_sync, question)

    def _classify_device_sync(self, description: str) -> dict:
        retriever = self.get_retriever()
        llm = self._get_llm()

        docs = retriever.invoke(f"medical device classification {description}")

        context_parts = []
        sources = []
        for i, doc in enumerate(docs):
            source_name = doc.metadata.get("source", "Unknown")
            page = doc.metadata.get("page", "N/A")

            context_parts.append(f"[Source {i + 1}: {source_name}, Page {page}]\n{doc.page_content}")
            excerpt = (
                doc.page_content[:200] + "..."
                if len(doc.page_content) > 200
                else doc.page_content
            )
            sources.append({
                "document": source_name,
                "page": page,
                "excerpt": excerpt,
            })

        context = (
            "\n\n---\n\n".join(context_parts)
            if context_parts
            else "No specific classification documents found."
        )

        prompt = ChatPromptTemplate.from_template(CLASSIFICATION_PROMPT)
        chain = prompt | llm | StrOutputParser()

        response = chain.invoke({"context": context, "description": description})
        return {
            "classification": response,
            "sources": sources,
            "device_description": description,
        }

    async def classify_device(self, description: str) -> dict:
        """Classify a medical device off the event loop."""
        return await asyncio.to_thread(self._classify_device_sync, description)

    def get_collection_stats(self) -> dict:
        """Get statistics about the knowledge base."""
        try:
            vs = self._get_vectorstore()
            count = vs._collection.count()
            return {
                "total_chunks": count,
                "collection_name": settings.CHROMA_COLLECTION_NAME,
                "status": "ready" if count > 0 else "empty",
            }
        except Exception:
            logger.exception("Failed to read Chroma collection stats")
            return {
                "total_chunks": 0,
                "collection_name": settings.CHROMA_COLLECTION_NAME,
                "status": "error",
            }


# Singleton instance
rag_engine = RAGEngine()
