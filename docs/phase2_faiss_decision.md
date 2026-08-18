# Phase 2: FAISS vs ChromaDB Dependency Decision

## Decision

**Use FAISS as the V1 vector retrieval backend.**

ChromaDB has been removed from dependencies and replaced with `faiss-cpu`.

## Rationale

### Current State Analysis

1. **ChromaDB**: Declared in `requirements.txt` but never imported or used anywhere in the codebase
2. **FAISS**: Actually used in `ai_core/memory/vector_store.py` with optional import, but not declared in requirements
3. **Documentation**: Consistently references FAISS as the V1 choice across:
   - `docs/v1_scope.md`
   - `config.yaml` (`vector_store: "faiss"`)
   - `docs/memory_system.md`
   - README.md

### Why FAISS Over ChromaDB

1. **Simplicity**: FAISS is a focused similarity search library, not a full database
2. **Performance**: FAISS is optimized for fast vector similarity search with CPU and GPU support
3. **Footprint**: Smaller dependency footprint than ChromaDB
4. **Control**: We already use SQLite for metadata; FAISS only handles similarity computation
5. **Existing Implementation**: `VectorStore` is already designed around FAISS patterns

### Implementation Details

**Dependencies Updated:**
- `requirements.txt`: Replaced `chromadb>=0.5,<1.0` with `faiss-cpu>=1.7,<2.0`
- `archlive/airootfs/opt/ai-os/requirements.txt`: Same replacement for ISO build

**Why `faiss-cpu`:**
- V1 targets broad hardware support including low-end machines
- GPU acceleration (via `faiss-gpu`) can be added in future releases for users with CUDA
- `faiss-cpu` covers the essential V1 use case: semantic code retrieval on small/medium Python repositories

**Fallback Behavior:**
- If FAISS is not available, `VectorStore` falls back to pure Python cosine similarity
- This ensures the system remains functional even if FAISS installation fails
- Tests cover both FAISS and fallback paths

## Migration Notes

**For Existing Installations:**

If you previously had ChromaDB installed:

```bash
pip uninstall chromadb
pip install -r requirements.txt
```

**For New Installations:**

FAISS will be installed automatically via `requirements.txt`.

## Testing

All vector store tests pass with FAISS:
- Chunked indexing (bounded 50-line chunks)
- Metadata tracking (file_path, chunk_id, start_line, end_line, indexed_at)
- Freshness checks and incremental re-indexing
- Both FAISS-accelerated and pure Python fallback paths

## V1 Acceptance Criteria Met

✅ Explicit dependency decision documented  
✅ Unused ChromaDB removed  
✅ FAISS declared and required in requirements.txt  
✅ Documentation and config align with implementation  
✅ Fallback path ensures graceful degradation  

## Future Considerations

**Post-V1 Enhancements:**
- Add `faiss-gpu` as an optional extra for users with CUDA
- Consider HNSW indexing for larger repositories (post-V1 scope)
- Explore quantization for memory-constrained systems
- Add benchmark suite comparing FAISS vs fallback performance

## References

- [FAISS GitHub](https://github.com/facebookresearch/faiss)
- [FAISS Documentation](https://faiss.ai/)
- V1 Delivery Plan: `docs/v1_delivery_plan.md`
- V1 Scope: `docs/v1_scope.md`
