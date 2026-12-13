# Document Splitting Service

A scan batch can contain several documents. This Python service identifies where one document ends and the next
begins, then groups the pages so they don’t have to be separated by hand.

For example, if two letters are scanned into the same batch, the service returns the page filenames grouped by
document. It can also detect divider sheets. The output is a page grouping, not a transcription or an extraction of
invoice fields.

## Installation: try the API locally

You need Git and Docker with the Compose plugin. From a terminal:

```bash
git clone https://github.com/TYBies/document-splitting-service.git
cd document-splitting-service
docker compose build document-splitting-service
docker compose run --rm --no-deps -p 127.0.0.1:8001:8000 -e LLM_PROVIDER=ollama document-splitting-service
```

Leave the service running. In another terminal, check its health:

```bash
curl --fail http://127.0.0.1:8001/health
```

Open <http://127.0.0.1:8001/docs> to inspect the requests and responses. This local check needs no model or API
key. It checks that the web service is running, not that a model can split a batch. Press Ctrl+C in the first
terminal to stop it.

## Usage: split a batch

For model-assisted splitting, configure a reachable Ollama vision model or the Mistral provider. See [the
configuration example](.env.example). With the default local mounts, place **synthetic test scans** in
`input/demo/`. The API reads from the mounted input directory; the request contains a relative path, not an
uploaded file.

```bash
curl --fail http://127.0.0.1:8001/api/v1/split \
  -H 'Content-Type: application/json' \
  -d '{"batch_id":"demo","input_path":"demo","pattern":"*.tif"}'
```

The response lists the documents and the page filenames assigned to each. Cloud vision can send page content to the
configured provider. Don’t use customer scans for a demo or commit `.env`, input files, logs or output documents.

## Explore the implementation

- [Splitting agents](src/document_splitting_service/agents/): detect boundaries, identify divider sheets and assemble page groups.
- [Pipeline tests](tests/agents/test_micro_agent_pipeline.py): see how those steps work together.
- [FastAPI routes](src/document_splitting_service/api/app.py): inspect the split and register-detection endpoints.
- [CI guide](docs/ci.md): testing, code quality and security workflows.
