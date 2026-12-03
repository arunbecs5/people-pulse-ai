# Training and evaluation pipelines

Pipeline types:

| Type | Meaning | Execution |
|---|---|---|
| `knowledge_index` | Chunk + embed approved documents | knowledge-service worker |
| `summarization_eval` | Generate/store summaries and record latency | knowledge summarize API |
| `embedding_eval` | Probe embedding dimension/reachability | provider_status + embed |
| `prompt_eval` | Run a labeled prompt fixture | mock or Ollama JSON |
| `dataset_prep` | Validate and version a dataset | metadata only |
| `fine_tune` | Weight update | **unsupported** unless an adapter is configured |

Jobs are asynchronous rows in `ai.training_jobs`. Fine-tune never reports success without a real trainer. RAG publish is `knowledge_index`, not training.
