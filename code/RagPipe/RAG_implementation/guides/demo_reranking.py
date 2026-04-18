#!/usr/bin/env python3
"""
Re-ranking Demonstration

Shows how re-ranking improves document retrieval quality in the RAG pipeline.
Compares semantic search order vs cross-encoder re-ranking.
"""

import logging
from datetime import datetime
from langchain.schema import Document
from document_reranker import DocumentReranker, create_reranker

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Example documents simulating retrieval results
SAMPLE_DOCUMENTS = [
    Document(
        page_content="Allow HTTP traffic to port 80 from any source",
        metadata={"type": "ACL", "score": 0.85}
    ),
    Document(
        page_content="Block all UDP traffic originating from 192.168.1.0/24",
        metadata={"type": "ACL", "score": 0.78}
    ),
    Document(
        page_content="Configure QOS priority for video streaming traffic",
        metadata={"type": "QOS", "score": 0.72}
    ),
    Document(
        page_content="Set bandwidth limit of 10Mbps for background applications",
        metadata={"type": "QOS", "score": 0.68}
    ),
    Document(
        page_content="Enable logging for DNS queries from 10.0.0.0/8 network",
        metadata={"type": "LOGS", "score": 0.65}
    ),
    Document(
        page_content="Block UDP DNS amplification attacks from any source",
        metadata={"type": "SECURITY", "score": 0.62}
    ),
]

SAMPLE_QUERIES = [
    "Block all UDP traffic",
    "HTTP traffic configuration",
    "Video streaming QOS",
    "DNS traffic filtering",
]


def demo_1_basic_reranking():
    """Demo 1: Basic re-ranking demonstration"""
    print("\n" + "="*80)
    print("DEMO 1: Basic Document Re-ranking")
    print("="*80 + "\n")
    
    query = "Block UDP traffic"
    print(f"Query: '{query}'\n")
    
    # Create re-ranker
    reranker = create_reranker()
    
    print("Original Order (Semantic Search Score):")
    print("-" * 60)
    for i, doc in enumerate(SAMPLE_DOCUMENTS[:4], 1):
        score = doc.metadata.get('score', 0)
        print(f"{i}. [{score:.2f}] {doc.page_content[:60]}...")
    
    # Re-rank
    print("\nRe-ranking documents using cross-encoder...")
    reranked = reranker.rerank(query, SAMPLE_DOCUMENTS[:4], top_k=3)
    
    print("\nRe-ranked Order (Cross-encoder Score):")
    print("-" * 60)
    for i, (doc, score) in enumerate(reranked, 1):
        print(f"{i}. [{score:.4f}] {doc.page_content[:60]}...")


def demo_2_multiple_queries():
    """Demo 2: Re-ranking with multiple queries"""
    print("\n" + "="*80)
    print("DEMO 2: Re-ranking Multiple Queries")
    print("="*80 + "\n")
    
    reranker = create_reranker()
    
    for query in SAMPLE_QUERIES:
        print(f"\nQuery: '{query}'")
        print("-" * 60)
        
        reranked = reranker.rerank(query, SAMPLE_DOCUMENTS, top_k=2)
        
        for rank, (doc, score) in enumerate(reranked, 1):
            print(f"  Rank {rank}: [{score:.4f}] {doc.page_content[:55]}...")


def demo_3_threshold_filtering():
    """Demo 3: Re-ranking with threshold filtering"""
    print("\n" + "="*80)
    print("DEMO 3: Re-ranking with Threshold Filtering")
    print("="*80 + "\n")
    
    query = "Block UDP traffic"
    print(f"Query: '{query}'\n")
    
    reranker = create_reranker()
    
    print("Without threshold (all documents):")
    print("-" * 60)
    reranked_all = reranker.rerank(query, SAMPLE_DOCUMENTS)
    for i, (doc, score) in enumerate(reranked_all[:3], 1):
        print(f"  {i}. [{score:.4f}] {doc.page_content[:50]}...")
    
    print("\nWith threshold=0.5 (only high-relevance documents):")
    print("-" * 60)
    reranked_filtered = reranker.rerank(
        query, 
        SAMPLE_DOCUMENTS,
        threshold=0.5
    )
    for i, (doc, score) in enumerate(reranked_filtered[:3], 1):
        print(f"  {i}. [{score:.4f}] {doc.page_content[:50]}...")
    
    if len(reranked_filtered) < len(reranked_all):
        print(f"\n  Filtered out {len(reranked_all) - len(reranked_filtered)} low-relevance documents")


def demo_4_performance_comparison():
    """Demo 4: Show performance impact"""
    print("\n" + "="*80)
    print("DEMO 4: Re-ranking Performance Characteristics")
    print("="*80 + "\n")
    
    import time
    
    query = "Block UDP traffic"
    reranker = create_reranker()
    
    num_iterations = 10
    
    print(f"Re-ranking {num_iterations} queries...")
    
    start = time.time()
    for _ in range(num_iterations):
        reranker.rerank(query, SAMPLE_DOCUMENTS, top_k=3)
    end = time.time()
    
    total_time = end - start
    avg_time_ms = (total_time / num_iterations) * 1000
    
    print(f"\nPerformance Metrics:")
    print(f"  Total time: {total_time:.4f}s")
    print(f"  Average per query: {avg_time_ms:.2f}ms")
    print(f"  Throughput: {num_iterations/total_time:.0f} queries/sec")
    print(f"  Per document cost: {(total_time*1000)/(num_iterations*len(SAMPLE_DOCUMENTS)):.2f}ms")


def demo_5_api_usage():
    """Demo 5: Show how to use in RAG pipeline"""
    print("\n" + "="*80)
    print("DEMO 5: Integration in RAG Pipeline")
    print("="*80 + "\n")
    
    print("""
Example 1: Using re-ranking in retriever_agent()
─────────────────────────────────────────────────

from rag_v2 import retriever_agent

# Default (with re-ranking)
context = retriever_agent(
    query="Block UDP traffic",
    use_reranking=True,
    rerank_top_k=3
)

# Without re-ranking
context = retriever_agent(
    query="Block UDP traffic",
    use_reranking=False
)

# With threshold filtering
context = retriever_agent(
    query="Block UDP traffic",
    use_reranking=True,
    rerank_top_k=5,
    rerank_threshold=0.3
)


Example 2: Using re-ranking via REST API
─────────────────────────────────────────

curl -X POST http://localhost:8001/chat \\
  -H "Content-Type: application/json" \\
  -d '{
    "message": "Block UDP traffic",
    "use_reranking": true,
    "rerank_top_k": 3,
    "rerank_threshold": 0.3
  }'


Example 3: Direct re-ranker usage
──────────────────────────────────

from document_reranker import create_reranker
from langchain.schema import Document

reranker = create_reranker()

docs = [
    Document(page_content="..."),
    Document(page_content="..."),
]

reranked = reranker.rerank(
    query="Your search query",
    docs=docs,
    top_k=3,
    threshold=0.3
)

for doc, score in reranked:
    print(f"Score: {score:.4f}")
    print(f"Content: {doc.page_content}")
    """)


def demo_6_why_reranking_matters():
    """Demo 6: Explain benefits of re-ranking"""
    print("\n" + "="*80)
    print("DEMO 6: Why Re-ranking Matters")
    print("="*80 + "\n")
    
    print("""
Benefits of Cross-Encoder Re-ranking:
════════════════════════════════════════

1. IMPROVED RELEVANCE
   ──────────────────
   • Semantic search finds similar documents
   • Cross-encoder evaluates actual relevance
   • "Block UDP" query matches both:
     - "Block all UDP traffic from 192.168.1.1" (highly relevant)
     - "Allow HTTP traffic to port 80" (contains keyword "traffic")
   • Re-ranker identifies the truly relevant one

2. SEMANTIC UNDERSTANDING
   ───────────────────────
   • Understands query-document pairs
   • Contextual matching beyond keywords
   • Example:
     Query: "DNS filtering"
     - Semantic: matches "Domain Name System" docs
     - Cross-encoder: understands "DNS" = blocking/filtering context

3. HANDLING EDGE CASES
   ───────────────────
   • Handles synonyms better
   • Understands negation
   • Contextual filtering
   
4. TRADE-OFF: SPEED vs QUALITY
   ──────────────────────────
   • Semantic search: O(log n) - fast
   • Re-ranking: O(k*m) - slower but better quality
   • Solution: Retrieve many (k=10-20), re-rank to few (3-5)

5. CONFIGURATION OPTIONS
   ──────────────────────
   • use_reranking: Enable/disable re-ranking
   • rerank_top_k: How many results to return
   • rerank_threshold: Minimum relevance score
   
   Example trade-offs:
   ┌──────────────┬─────────────┬────────────┬────────────┐
   │ Setting      │ Speed       │ Relevance  │ Best For   │
   ├──────────────┼─────────────┼────────────┼────────────┤
   │ No ranking   │ Fastest     │ Lower      │ High vol   │
   │ k=10         │ Medium      │ Good       │ Balanced   │
   │ k=3,0.5      │ Medium      │ High       │ Precision  │
   │ k=20         │ Slower      │ Highest    │ Exhaustive │
   └──────────────┴─────────────┴────────────┴────────────┘

6. WHEN TO USE RE-RANKING
   ──────────────────────
   ✓ Quality critical (network policies)
   ✓ Complex queries
   ✓ Ambiguous intents
   ✗ Real-time requirements (< 50ms)
   ✗ High throughput (> 1000 q/s)
   ✗ Resource constrained
    """)


if __name__ == "__main__":
    print("\n" + "="*80)
    print("DOCUMENT RE-RANKING - COMPREHENSIVE DEMONSTRATION")
    print("="*80)
    
    try:
        demo_1_basic_reranking()
        demo_2_multiple_queries()
        demo_3_threshold_filtering()
        demo_4_performance_comparison()
        demo_5_api_usage()
        demo_6_why_reranking_matters()
        
        print("\n" + "="*80)
        print("✓ ALL DEMONSTRATIONS COMPLETE")
        print("="*80)
        print("\nNext Steps:")
        print("  1. Run: pip install -r requirements.txt")
        print("  2. Try: python demo_reranking.py")
        print("  3. Use: retriever_agent(query, use_reranking=True)")
        print("  4. Test: curl -X POST http://localhost:8001/chat ...")
        print("\n")
        
    except Exception as e:
        print(f"\n✗ Error running demos: {e}")
        import traceback
        traceback.print_exc()
