.PHONY: run
run:
	docker build -t voice-auditor .
	mkdir -p out
	docker run --rm -v "$(CURDIR)/out:/app/out" voice-auditor
