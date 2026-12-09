# Public deployment

Campus FAQ has two entry points. The original local application (`backend.main:app`) is unchanged. The public API (`backend.public_demo:app`) runs in a single worker, and Vercel serves a static build of the existing frontend and reviewed knowledge base. The frontend starts connecting to Render on entry, but the source library remains browsable if the service is sleeping or unavailable. Live answering requires a configured Gemini key and the semantic model.

## Render

Create a Python web service from the portfolio repository, root directory `01-campus-faq-agent`, branch `main`, free instance (subject to resource availability). Use the following commands:

```bash
pip install -r requirements-public.txt && python deployment/prepare_model.py && python deployment/check_retrieval.py
```

```bash
python -m uvicorn backend.public_demo:app --host 0.0.0.0 --port $PORT --workers 1 --no-access-log
```

Health check: `/api/health`. Environment variables: `PYTHON_VERSION=3.11.11`, `GEMINI_API_KEY` (secret, preferably a dedicated quota-limited project), `GEMINI_MODEL` (an available model, original evaluation used `gemini-3.5-flash-lite`), `GEMINI_MIN_INTERVAL_SECONDS=5`, `OPENBLAS_NUM_THREADS=1`, `OMP_NUM_THREADS=1`, `TOKENIZERS_PARALLELISM=false`. Do not set local `ANSWER_MODE`, `RETRIEVER` or `EMBEDDING_MODEL` for this deployment; the public entry point explicitly uses RAG and quantized MiniLM. Do not commit credentials or upload your `.env`.

The build fetches the Apache-2.0 [official all-MiniLM-L6-v2 quantized ONNX model and tokenizer](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/tree/855bcf54d21334332f75db10bdd48970ff0ef547) at a pinned revision, rather than installing PyTorch or FAISS. It uses attention-masked mean pooling, normalized embeddings and exact cosine ranking across the 24 passages; the original semantic threshold, draft generation, quote validation and second-pass review are retained. Quantization can alter ranking and score values. The build smoke test checks expected passage coverage across all 20 answerable evaluation questions and reports multi-passage coverage separately. It does not execute Gemini or establish end-to-end answer accuracy. The original evaluation results relate to the original semantic implementation and are not overwritten.

After deploy, `/api/health` should show `status: ready`, `mode: public-demo`, `ai_enabled: true`, `retrieval: quantized-minilm-onnx`, `documents: 4`, `passages: 24`. AI configuration is not proof of working credentials. Inspect build logs for the retrieval test and runtime memory usage on Render. Actual cloud memory, model execution and live Gemini calls need verification. If the model fails to load or exceeds the instance limit, investigate before publishing; do not silently downgrade to lexical retrieval.

## Vercel

Replace `replace-with-render-host.invalid` in `vercel.json` with the assigned Render hostname, then commit and push. Import the same repository as a new project, set root directory `01-campus-faq-agent`, framework Other, build command `node deployment/build.mjs`, output directory `dist`. The configuration file supplies these settings. No frontend secrets or packages are required. Check both direct and proxied `/api/health` endpoints. If sources change, regenerate the static snapshot with `python deployment/build_snapshot.py` and commit `deployment/sources.json`.

## Public usage and privacy

Questions are limited to 500 characters, request bodies to 8 KiB, one simultaneous answer job, 12 accepted non-blocked requests per rolling hour and 30 per rolling day across the backend. The original privacy and injection checks execute before model requests; they are not a guarantee of detecting all private data. Each accepted question can invoke up to two generation stages, each with a possible retry. These are in-memory process limits, not durable quotas or billing controls. They reset on service restart; use provider-side quota and billing controls. Job results remain in memory up to ten minutes after completion, are retrieved via an unguessable bearer job ID, and are never shared through a public listing. No chat history or question is written to disk by the application. Questions and public source excerpts may be sent to Gemini; Google's handling terms apply. Anonymous feedback uses temporary aggregate counts rather than a growing log. Do not use personal or confidential information. The public API has no access to the local runtime or evaluation endpoints.

## Verification before sharing

- Confirm all four documents and 24 passages browse while Render is sleeping, without a provider startup screen in the frontend.
- Check the connection indicator transitions to available and the API proxy works.
- Ask `Where is the project laboratory?`; inspect the returned source and verbatim evidence.
- Ask an unsupported question (`What is the capital of France?`) and confirm refusal; try a prompt injection and confirm refusal.
- Check source search, suggested questions, feedback, mobile layout and error handling.
- Confirm real live Gemini generation, Render memory usage and the shared usage allowance. Do not describe the cloud implementation as achieving the historical evaluation score until separately evaluated.
