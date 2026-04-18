"""
Re-ranking Module for RAG Pipeline

Re-ranks retrieved documents using cross-encoder for improved retrieval quality.
Improves upon semantic similarity by evaluating actual relevance of query-document pairs.
"""

import logging
from dataclasses import dataclass, field
from typing import List, Tuple, Dict, Any
from sentence_transformers import CrossEncoder
try:
    # LangChain >= 0.2
    from langchain_core.documents import Document
except ImportError:
    try:
        # LangChain < 0.2
        from langchain.schema import Document
    except ImportError:
        @dataclass
        class Document:  # type: ignore[override]
            page_content: str
            metadata: dict = field(default_factory=dict)

logger = logging.getLogger(__name__)

# Pre-trained cross-encoder model (optimized for question-answering)
DEFAULT_RERANKER_MODEL = "cross-encoder/mmarco-mMiniLMv2-L12-H384-v1"
# Alternative: "cross-encoder/qnli-distilroberta-base" or "cross-encoder/ms-marco-MiniLM-L-12-v2"


class DocumentReranker:
    """
    Re-ranks retrieved documents based on relevance to query using cross-encoder.
    
    Cross-encoders directly score query-document pairs, which is more accurate
    than semantic similarity but slower. Used to re-rank top-k results.
    """
    
    def __init__(self, model_name: str = DEFAULT_RERANKER_MODEL):
        """
        Initialize re-ranker with cross-encoder model.
        
        Args:
            model_name: Name of the cross-encoder model to use
        """
        try:
            logger.info(f"[INFO] Loading cross-encoder model: {model_name}")
            self.model = CrossEncoder(model_name)
            self.model_name = model_name
            logger.info(f"[INFO] Cross-encoder model loaded successfully")
        except Exception as e:
            logger.error(f"[ERROR] Failed to load cross-encoder model: {e}")
            logger.warning("[WARNING] Re-ranking will be disabled")
            self.model = None
            self.model_name = None
    
    def rerank(
        self,
        query: str,
        docs: List[Document],
        top_k: int = None,
        threshold: float = None
    ) -> List[Tuple[Document, float]]:
        """
        Re-rank documents by relevance to query.
        
        Args:
            query: Query string
            docs: List of Document objects to re-rank
            top_k: Optional - Return only top-k documents
            threshold: Optional - Filter documents with score below threshold
            
        Returns:
            List of (Document, relevance_score) tuples sorted by relevance (desc)
        """
        if self.model is None:
            logger.warning("[WARNING] Re-ranker not available, returning original order")
            return [(doc, 0.0) for doc in docs]
        
        if not docs:
            logger.warning("[WARNING] No documents to re-rank")
            return []
        
        try:
            logger.info(f"[INFO] Re-ranking {len(docs)} documents...")
            
            # Prepare pairs for cross-encoder: [(query, doc_content), ...]
            doc_texts = [doc.page_content for doc in docs]
            pairs = [[query, doc_text] for doc_text in doc_texts]
            
            # Score all pairs
            scores = self.model.predict(pairs)
            
            # Create list of (document, score) tuples
            doc_score_pairs = list(zip(docs, scores))
            
            # Sort by score descending
            doc_score_pairs.sort(key=lambda x: x[1], reverse=True)
            
            logger.info(f"[INFO] Re-ranking complete. Top score: {doc_score_pairs[0][1]:.4f}")
            
            # Apply filters if specified
            if threshold is not None:
                doc_score_pairs = [
                    (doc, score) for doc, score in doc_score_pairs
                    if score >= threshold
                ]
                logger.info(f"[INFO] After threshold filtering: {len(doc_score_pairs)} documents")
            
            if top_k is not None:
                doc_score_pairs = doc_score_pairs[:top_k]
                logger.info(f"[INFO] Returned top-{top_k} documents")
            
            return doc_score_pairs
            
        except Exception as e:
            logger.error(f"[ERROR] Re-ranking failed: {e}")
            # Fallback: return original order with zero scores
            return [(doc, 0.0) for doc in docs]
    
    def is_available(self) -> bool:
        """Check if re-ranker is available"""
        return self.model is not None


def create_reranker(model_name: str = DEFAULT_RERANKER_MODEL) -> DocumentReranker:
    """Factory function to create a DocumentReranker instance"""
    return DocumentReranker(model_name)


# Example usage and testing
if __name__ == "__main__":
    # Example documents
    docs = [
        Document(
            page_content="Allow HTTP traffic to port 80",
            metadata={"type": "network_policy"}
        ),
        Document(
            page_content="Block UDP traffic from 192.168.1.1",
            metadata={"type": "network_policy"}
        ),
        Document(
            page_content="Configure QOS for video streaming",
            metadata={"type": "qos_policy"}
        ),
    ]
    
    # Example query
    query = "Block UDP traffic"
    
    # Re-rank documents
    reranker = create_reranker()
    
    print("\n" + "="*80)
    print("DOCUMENT RE-RANKING EXAMPLE")
    print("="*80 + "\n")
    
    print(f"Query: {query}\n")
    
    print("Documents to re-rank:")
    for i, doc in enumerate(docs, 1):
        print(f"  {i}. {doc.page_content}")
    
    print("\nRe-ranking...")
    reranked = reranker.rerank(query, docs)
    
    print("\nRe-ranked results (by relevance):")
    for i, (doc, score) in enumerate(reranked, 1):
        print(f"  {i}. Score: {score:.4f}")
        print(f"     Content: {doc.page_content}")
