"""RAG (Retrieval-Augmented Generation) module for knowledge retrieval."""
from typing import Optional

import numpy as np
from pydantic import BaseModel

from ..knowledge.solana_knowledge import SolanaKnowledgeBase, KnowledgeEntry


class RetrievalResult(BaseModel):
    """Result of a knowledge retrieval."""
    query: str
    entries: list[KnowledgeEntry]
    scores: list[float]


class RAGRetriever:
    """RAG retriever using FAISS for efficient similarity search.

    Uses sentence-transformers for embedding and FAISS for vector search.
    """

    def __init__(
        self,
        knowledge_base: Optional[SolanaKnowledgeBase] = None,
        embedding_model: str = "all-MiniLM-L6-v2",
        top_k: int = 3,
    ):
        """Initialize the RAG retriever.

        Args:
            knowledge_base: Knowledge base to index. Creates default if None.
            embedding_model: Sentence-transformer model for embeddings.
            top_k: Default number of results to return.
        """
        self.knowledge_base = knowledge_base or SolanaKnowledgeBase()
        self.embedding_model_name = embedding_model
        self.top_k = top_k

        self._encoder = None
        self._index = None
        self._id_mapping: list[str] = []

    def _load_encoder(self):
        """Lazy load the sentence transformer model."""
        if self._encoder is None:
            try:
                from sentence_transformers import SentenceTransformer
                self._encoder = SentenceTransformer(self.embedding_model_name)
            except ImportError:
                raise ImportError(
                    "sentence-transformers is required. Install with: "
                    "pip install sentence-transformers"
                )

    def _build_index(self):
        """Build FAISS index from knowledge base."""
        if self._index is not None:
            return

        self._load_encoder()

        try:
            import faiss
        except ImportError:
            raise ImportError(
                "faiss-cpu is required. Install with: pip install faiss-cpu"
            )

        # Get texts and create embeddings
        texts_with_ids = self.knowledge_base.get_texts_for_embedding()
        self._id_mapping = [id for id, _ in texts_with_ids]
        texts = [text for _, text in texts_with_ids]

        # Create embeddings
        embeddings = self._encoder.encode(texts, convert_to_numpy=True)
        embeddings = embeddings.astype(np.float32)

        # Normalize for cosine similarity
        faiss.normalize_L2(embeddings)

        # Create FAISS index
        dimension = embeddings.shape[1]
        self._index = faiss.IndexFlatIP(dimension)  # Inner product (cosine after normalization)
        self._index.add(embeddings)

    def retrieve(
        self,
        query: str,
        top_k: Optional[int] = None
    ) -> RetrievalResult:
        """Retrieve relevant knowledge entries for a query.

        Args:
            query: The query string.
            top_k: Number of results to return. Uses default if None.

        Returns:
            RetrievalResult with matching entries and scores.
        """
        self._build_index()

        top_k = top_k or self.top_k

        # Encode query
        query_embedding = self._encoder.encode([query], convert_to_numpy=True)
        query_embedding = query_embedding.astype(np.float32)

        import faiss
        faiss.normalize_L2(query_embedding)

        # Search
        scores, indices = self._index.search(query_embedding, top_k)

        # Get matching entries
        entries = []
        result_scores = []
        for idx, score in zip(indices[0], scores[0]):
            if idx < len(self._id_mapping):
                entry_id = self._id_mapping[idx]
                entry = next(
                    (e for e in self.knowledge_base.entries if e.id == entry_id),
                    None
                )
                if entry:
                    entries.append(entry)
                    result_scores.append(float(score))

        return RetrievalResult(
            query=query,
            entries=entries,
            scores=result_scores,
        )

    def retrieve_for_prediction(
        self,
        predicted_change_pct: float,
        confidence: float,
        volatility: Optional[float] = None,
    ) -> RetrievalResult:
        """Retrieve knowledge relevant to a specific prediction context.

        Args:
            predicted_change_pct: Predicted percentage change.
            confidence: Model confidence score (0-1).
            volatility: Current market volatility if available.

        Returns:
            RetrievalResult with contextually relevant entries.
        """
        # Build context-aware query
        query_parts = []

        # Direction-based context
        if predicted_change_pct > 1:
            query_parts.append("bullish trend following position sizing")
        elif predicted_change_pct < -1:
            query_parts.append("bearish risk management stop loss")
        else:
            query_parts.append("ranging market mean reversion")

        # Confidence-based context
        if confidence < 0.5:
            query_parts.append("low confidence conservative position")
        else:
            query_parts.append("high confidence trading execution")

        # Volatility-based context
        if volatility is not None:
            if volatility > 0.05:
                query_parts.append("high volatility caution slippage")
            elif volatility < 0.02:
                query_parts.append("low volatility stable execution")

        query = " ".join(query_parts)
        return self.retrieve(query)

    def format_context(self, retrieval_result: RetrievalResult) -> str:
        """Format retrieved entries as context string for LLM.

        Args:
            retrieval_result: The retrieval result to format.

        Returns:
            Formatted context string.
        """
        if not retrieval_result.entries:
            return "No relevant knowledge found."

        context_parts = []
        for i, entry in enumerate(retrieval_result.entries, 1):
            context_parts.append(
                f"[{i}] {entry.title}\n{entry.content}"
            )

        return "\n\n".join(context_parts)
