.PHONY: serve web web-build sample docs

serve:
	uvicorn docsearch.server:app --reload --host 0.0.0.0 --port 8000

web:
	cd frontend && npm run dev

web-build:
	cd frontend && npm install && npm run build

sample:
	python scripts/make_sample_docs.py

docs:
	python -m docsearch.cli ingest ./sample_docs
	python -m docsearch.cli search "what is vector quantization"
