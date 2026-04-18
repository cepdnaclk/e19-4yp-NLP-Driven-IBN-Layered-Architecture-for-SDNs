# Document Re-ranking Guide

## Overview

**Re-ranking** improves retrieval quality by using a **cross-encoder** model to evaluate the actual relevance of query-document pairs, rather than relying solely on semantic similarity embeddings.

## Why Re-ranking?

### Problem with Semantic Search Alone
```
Query: "Block UDP traffic"

Semantic Search Results (k=5):
1. [0.87] "Allow HTTP traffic to port 80" ← Contains "traffic" but wrong intent
2. [0.84] "Configure network policies" ← Generic match
3. [0.81] "Block all UDP traffic from 192.168.1.1" ← Most relevant!
4. [0.78] "Enable packet filtering"
5. [0.75] "Set QOS for TCP connections"
```

### With Re-ranking
```
Cross-Encoder Re-ranking (k=3):
1. [0.92] "Block all UDP traffic from 192.168.1.1" ← Correctly ranked first
2. [0.68] "Block UDP DNS amplification attacks"
3. [0.54] "Allow HTTP traffic to port 80"
```

## How It Works

### 1. Initial Retrieval
```
Dense vector search finds semantically similar documents
Returns: k_initial documents (e.g., 10-20)
```

### 2. Cross-Encoder Scoring
```
For each document:
  score = cross_encoder([query, document])
Returns: relevance score (0-1) for each pair
```

### 3. Re-ranking
```
Sort documents by cross-encoder score
Apply filtering (optional):
  - threshold: minimum score
  - top_k: return only top results
Returns: ranked documents by relevance
```

## Configuration

### Parameters

| Parameter | Default | Description |
|-----------|---------|-------------|
| `use_reranking` | `True` | Enable/disable re-ranking |
| `rerank_top_k` | `3` | Number of documents to return |
| `rerank_threshold` | `None` | Minimum relevance score (0-1) |

### Trade-offs

| Setting | Speed | Relevance | Use Case |
|---------|-------|-----------|----------|
| No re-ranking | ⚡⚡⚡ | ⭐⭐ | High throughput |
| `top_k=3` | ⚡⚡ | ⭐⭐⭐ | Balanced (default) |
| `top_k=5, threshold=0.5` | ⚡ | ⭐⭐⭐⭐ | High precision |
| `top_k=10` | ⚠️ | ⭐⭐⭐⭐⭐ | Exhaustive search |

## Usage

### Python API

#### Basic Usage
```python
from rag_v2 import retriever_agent

# With re-ranking (default)
context = retriever_agent(
    query="Block UDP traffic",
    use_reranking=True,
    rerank_top_k=3
)
```

#### Without Re-ranking
```python
context = retriever_agent(
    query="Block UDP traffic",
    use_reranking=False
)
```

#### With Threshold
```python
context = retriever_agent(
    query="Block UDP traffic",
    use_reranking=True,
    rerank_top_k=5,
    rerank_threshold=0.3  # Only high-relevance docs
)
```

### Direct Re-ranker Usage
```python
from document_reranker import create_reranker
from langchain.schema import Document

reranker = create_reranker()

docs = [
    Document(page_content="..."),
    Document(page_content="..."),
]

# Re-rank documents
reranked = reranker.rerank(
    query="Your query",
    docs=docs,
    top_k=3,
    threshold=0.3
)

for doc, score in reranked:
    print(f"Score: {score:.4f}")
    print(f"Content: {doc.page_content}")
```

### REST API

#### POST /chat with Re-ranking
```bash
curl -X POST http://localhost:8001/chat \
  -H "Content-Type: application/json" \
  -d '{
    "message": "Block UDP traffic",
    "use_reranking": true,
    "rerank_top_k": 3,
    "rerank_threshold": null
  }'
```

#### Disable Re-ranking
```bash
curl -X POST http://localhost:8001/chat \
  -H "Content-Type: application/json" \
  -d '{
    "message": "Block UDP traffic",
    "use_reranking": false
  }'
```

## Performance

### Benchmarks

| Operation | Time | Notes |
|-----------|------|-------|
| Semantic search (k=10) | 1-5ms | Very fast |
| Cross-encoder (10 docs) | 50-100ms | Slower |
| Total (retrieve + rerank) | 60-110ms | Acceptable |

### Optimization Tips

1. **Retrieve Many, Re-rank Few**
   ```python
   # Retrieve 10 documents, re-rank to 3
   k_initial = 10
   rerank_top_k = 3
   ```

2. **Use Threshold Filtering**
   ```python
   # Only include high-relevance documents
   rerank_threshold = 0.5
   ```

3. **Batch Processing**
   ```python
   # Re-rank multiple queries at once
   for query in queries:
       result = retriever_agent(query, use_reranking=True)
   ```

4. **Disable When Not Needed**
   ```python
   # Disable for quick prototyping
   context = retriever_agent(query, use_reranking=False)
   ```

## Models Available

### Default Model
- **cross-encoder/mmarco-mMiniLMv2-L12-H384-v1**
  - Fast and lightweight
  - Good general-purpose performance
  - 384 dimensions

### Alternative Models
```python
# More accurate but slower
"cross-encoder/ms-marco-MiniLM-L-12-v2"

# Very fast, lower accuracy
"cross-encoder/qnli-distilroberta-base"

# Multilingual
"cross-encoder/mmarco-multilingual-v1"
```

### Custom Model
```python
from document_reranker import DocumentReranker

reranker = DocumentReranker(
    model_name="cross-encoder/your-model-name"
)
```

## Integration in RAG Pipeline

### Complete Flow with Re-ranking

```
Query: "Block UDP traffic"
           ↓
    ┌──────────────────┐
    │ Semantic Search  │
    │ (k=10)           │
    └────────┬─────────┘
             ↓
      10 Documents
             ↓
    ┌──────────────────┐
    │ Cross-Encoder    │
    │ Re-ranking       │
    └────────┬─────────┘
             ↓
    ┌──────────────────┐
    │ Top-3 Documents  │
    │ (highest score)  │
    └────────┬─────────┘
             ↓
    ┌──────────────────┐
    │ Format Context   │
    └────────┬─────────┘
             ↓
    ┌──────────────────┐
    │ LLM Generation   │
    └────────┬─────────┘
             ↓
    Generated Configuration
```

## Examples

### Example 1: Basic Re-ranking
```python
from rag_v2 import retriever_agent

query = "Prioritize HTTP traffic"
context = retriever_agent(query, use_reranking=True)

# Returns top-3 most relevant documents
# formatted as context for LLM
```

### Example 2: Disable Re-ranking
```python
# For quick prototyping or high-throughput scenarios
context = retriever_agent(
    query="Block UDP traffic",
    use_reranking=False
)
```

### Example 3: Strict Filtering
```python
# Only include documents with score > 0.5
context = retriever_agent(
    query="Block UDP traffic",
    use_reranking=True,
    rerank_top_k=10,  # Retrieve many
    rerank_threshold=0.5  # Filter strictly
)
```

### Example 4: API Usage
```bash
# Default (with re-ranking)
curl -X POST http://localhost:8001/chat \
  -H "Content-Type: application/json" \
  -d '{
    "message": "Block UDP traffic"
  }'

# Customize re-ranking
curl -X POST http://localhost:8001/chat \
  -H "Content-Type: application/json" \
  -d '{
    "message": "Block UDP traffic",
    "use_reranking": true,
    "rerank_top_k": 5,
    "rerank_threshold": 0.3
  }'
```

## Troubleshooting

### Issue: Re-ranker not available
```
[WARNING] Re-ranker not available, using semantic search order
```

**Solution**: Install sentence-transformers
```bash
pip install sentence-transformers
```

### Issue: Slow performance
```
Re-ranking taking > 500ms
```

**Solution**:
- Reduce `k_initial` (retrieve fewer documents)
- Reduce `rerank_top_k` (re-rank fewer)
- Use faster model or disable re-ranking
- Run on GPU if available

### Issue: Low quality results after re-ranking
```
Re-ranked documents are irrelevant
```

**Solution**:
- Increase `rerank_top_k` to re-rank more documents
- Lower `rerank_threshold` to be less strict
- Check query formulation
- Verify knowledge base quality

## Best Practices

1. **Default to Re-ranking**
   ```python
   use_reranking=True  # Default
   ```

2. **Retrieve Many, Re-rank Few**
   ```python
   # Retrieve 10-20, re-rank to 3-5
   retriever_agent(query, rerank_top_k=3)
   ```

3. **Use Threshold Filtering for Precision**
   ```python
   # High-precision mode
   retriever_agent(query, rerank_threshold=0.5)
   ```

4. **Monitor Performance**
   ```python
   # Log re-ranking scores
   logger.info(f"Top document score: {score:.4f}")
   ```

5. **Test Both Ways**
   ```python
   # Compare with and without
   with_ranking = retriever_agent(query, use_reranking=True)
   without_ranking = retriever_agent(query, use_reranking=False)
   ```

## Running Demos

```bash
# Interactive demonstrations
python demo_reranking.py

# Shows:
# - Basic re-ranking
# - Multiple queries
# - Threshold filtering
# - Performance metrics
# - API usage examples
# - Why re-ranking matters
```

## Summary

| Aspect | Value |
|--------|-------|
| What | Cross-encoder based re-ranking |
| Why | Improve retrieval quality |
| How | Score query-document pairs |
| When | When quality matters |
| Cost | 50-100ms per query |
| Gain | 10-30% improvement |
| Default | Enabled |
| Optional | Yes |

**Re-ranking significantly improves retrieval quality with minimal overhead!**
