# FAISS-based Semantic Retrieval Module

> **Repository context:** This guide describes the retrieval implementation used by the backend, including the configured TF-IDF fallback. The React + FastAPI application is canonical; any Streamlit examples refer to the legacy local demo.

> **Current product path:** candidate analysis calls `backend.services.retrieval_service.RetrievalService`, which returns up to the configured five sample-job recommendations by default and records whether FAISS or TF-IDF ran. The index is the 2,277-job, 384-dimensional sample corpus. Do not treat the old Streamlit call below as the authenticated product integration. See [retrieval flow and benchmark limitations](../docs/ARCHITECTURE.md#semantic-retrieval-and-ats-scoring).

## Overview

This module provides exact vector-based semantic retrieval using FAISS (Facebook AI Similarity Search). The shipped evaluation index contains 2,277 normalized job-description vectors. The index is exact; it does not use approximate nearest-neighbor search.

## Architecture

### Components

- **`faiss_retriever.py`**: Core retrieval logic
  - `build_faiss_index()`: Builds FAISS index from job descriptions
  - `save_faiss_index()`: Persists index and metadata to disk
  - `load_faiss_index()`: Loads pre-built index from disk
  - `search_faiss_index()`: Performs similarity search
  - `retrieve_top_jobs()`: Complete retrieval pipeline

### Key Design Decisions

1. **Index Type**: `IndexFlatIP` (Inner Product)
   - Uses normalized embeddings for cosine similarity
   - Exact search (no approximation)
   - Used for the shipped sample-job corpus; suitability for another corpus must be measured on its size and target hardware

2. **Embedding Reuse**: Leverages existing `semantic_matcher.py` functions
   - No duplication of embedding logic
   - Consistent with current pipeline
   - Uses `all-MiniLM-L6-v2` model

3. **Persistence**: Index saved to `faiss_index/` directory
   - `job_index.faiss`: FAISS index file
   - `job_metadata.pkl`: Job metadata (title, description, etc.)
   - Enables fast startup without rebuilding

## Usage

### Building the Index

Run the index building script once to create the FAISS index:

```bash
python build_index.py
```

This will:
1. Load `datasets/jobs.csv`
2. Clean job descriptions using existing pipeline
3. Generate embeddings using Sentence Transformers
4. Build and save FAISS index to `faiss_index/`

### Legacy Streamlit example (not the current product path)

The Streamlit app (`app/streamlit_app.py`) now uses FAISS retrieval:

```python
from retrieval.faiss_retriever import retrieve_top_jobs

# Low-level helper example; the React product calls RetrievalService instead.
top_jobs = retrieve_top_jobs(
    cleaned_resume,
    k=5
)
```

## Complexity and measured observations

`IndexFlatIP` computes an exact inner-product score against the stored vectors. For `N` vectors of dimension `d`, query work scales as O(Nd), or O(N) when the dimension is fixed; it is not O(log N). Storing the vectors takes O(Nd) space. No million-job capacity or production-scale throughput test has been performed.

The Phase 2B frozen benchmark used 2,277 jobs and 384-dimensional vectors. On the recorded local Windows 11 / CPython 3.12 microbenchmark, FAISS warm P50/P95 retrieval was 21.298/32.997 ms (300 timed calls after five warmups per profile). These are retrieval-only observations, not end-to-end request latency or a service-level guarantee. The benchmark's production TF-IDF fallback measured 670.958/796.127 ms P50/P95; that implementation fits a TF-IDF vectorizer during retrieval, so an optimized precomputed TF-IDF implementation may have different timings.

FAISS and exact cosine agreed on the top-five result set and order for all 15 synthetic profiles. This is an index consistency check, not evidence of relevance accuracy. On the synthetic owner-reviewed relevance benchmark, FAISS P@5 was 62.67%, versus 46.67% for production TF-IDF; shared-clean-input TF-IDF reached 58.67% P@5 and slightly exceeded FAISS on NDCG@5 (62.64% vs 62.08%). The 15-profile pooled benchmark does not establish real-world accuracy. See the [full results](../evaluation_results/phase2b/PHASE2B_FULL_RESULTS.md) and [methodology](../docs/PHASE2B_RETRIEVAL_EVALUATION.md).

## API Reference

### `build_faiss_index(job_descriptions, job_metadata)`

Builds FAISS index from job descriptions.

**Parameters:**
- `job_descriptions` (List[str]): Cleaned job description texts
- `job_metadata` (List[Dict]): Metadata for each job

**Returns:**
- `Tuple[faiss.Index, np.ndarray]`: Index and normalized embeddings

### `save_faiss_index(index, job_metadata, index_dir)`

Saves index and metadata to disk.

**Parameters:**
- `index` (faiss.Index): FAISS index object
- `job_metadata` (List[Dict]): Job metadata
- `index_dir` (Path): Directory to save files (default: `faiss_index/`)

### `load_faiss_index(index_dir)`

Loads pre-built index from disk.

**Parameters:**
- `index_dir` (Path): Directory containing index files

**Returns:**
- `Tuple[faiss.Index, List[Dict]]`: Index and job metadata

### `search_faiss_index(index, query_embedding, k)`

Searches index for top-k similar jobs.

**Parameters:**
- `index` (faiss.Index): FAISS index object
- `query_embedding` (np.ndarray): Query embedding
- `k` (int): Number of results to return

**Returns:**
- `Tuple[np.ndarray, np.ndarray]`: (distances, indices)

### `retrieve_top_jobs(resume_text, k, index_dir)`

Complete retrieval pipeline.

**Parameters:**
- `resume_text` (str): Cleaned resume text
- `k` (int): Number of top jobs to retrieve
- `index_dir` (Path): Directory containing index files

**Returns:**
- `List[Dict]`: Job metadata with similarity scores

## File Structure

```
retrieval/
├── __init__.py          # Module exports
├── faiss_retriever.py   # Core implementation
└── README.md            # This file

faiss_index/             # Created after running build_index.py
├── job_index.faiss      # FAISS index file
└── job_metadata.pkl     # Job metadata

build_index.py           # Script to build the index
```

## Dependencies

Added to `requirements.txt`:
- `faiss-cpu`: CPU-optimized FAISS library

## Notes

- The index must be built before running the Streamlit app
- Rebuild the index if the jobs dataset changes
- For larger corpora, benchmark memory and latency with representative data before choosing an approximate index such as `IndexIVFFlat` or `IndexHNSW`.
- GPU acceleration is available with `faiss-gpu` if needed

## Future Enhancements

- Add incremental index updates
- Support for approximate search with `IndexIVFFlat`
- GPU acceleration option
- Multi-index support for different job categories
