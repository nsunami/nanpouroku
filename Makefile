SHELL := /bin/bash

VOL   ?= vol01
START ?= 1
LIMIT ?= 0

# GitHub Pages serves this repository at https://<owner>.github.io/<repo>/
PAGES_BASE ?= /$(notdir $(CURDIR))

IMAGE      := nanpo-tools
DOCKER     := docker
DOCKER_RUN := $(DOCKER) run --rm --user $(shell id -u):$(shell id -g) -e HOME=/tmp -v "$$PWD":/work

.PHONY: setup fetch ocr build smoke edit serve check deploy clean

setup:
	$(DOCKER) build -t $(IMAGE) .
	@if [ ! -f vendor/ndlkotenocr-lite/src/ocr.py ]; then \
		mkdir -p vendor; \
		git clone --depth 1 https://github.com/ndl-lab/ndlkotenocr-lite.git vendor/ndlkotenocr-lite; \
		commit=$$(git -C vendor/ndlkotenocr-lite rev-parse HEAD); \
		printf '{\n  "name": "NDL古典籍OCR-Lite",\n  "repository": "https://github.com/ndl-lab/ndlkotenocr-lite",\n  "commit": "%s",\n  "license": "CC BY 4.0"\n}\n' "$$commit" > meta/ocr-engine.json; \
		rm -rf vendor/ndlkotenocr-lite/.git; \
	fi

fetch:
	$(DOCKER_RUN) -w /work $(IMAGE) \
		python tools/fetch_iiif.py --volume $(VOL) --start $(START) --limit $(LIMIT)

ocr:
	$(DOCKER_RUN) -v "$$PWD/vendor/ndlkotenocr-lite/src":/app -w /work $(IMAGE) \
		python tools/run_ocr.py --volume $(VOL)

build:
	$(DOCKER_RUN) -e SITE_BASE -w /work $(IMAGE) \
		python tools/build_site.py --volume $(VOL)

smoke:
	$(DOCKER_RUN) -w /work $(IMAGE) \
		python tools/build_smoke.py --volume $(VOL)

edit:
	$(DOCKER) run --rm --user $(shell id -u):$(shell id -g) -e HOME=/tmp \
		-p 127.0.0.1:8000:8000 -v "$$PWD":/work -w /work $(IMAGE) \
		python tools/edit_server.py

serve:
	@cd dist && python3 -m http.server 8001

check:
	$(DOCKER_RUN) -e SITE_BASE -w /work $(IMAGE) \
		python tools/validate.py

report:
	$(DOCKER_RUN) -w /work $(IMAGE) \
		python tools/cer.py --volume $(VOL)

deploy:
	SITE_BASE=$(PAGES_BASE) $(MAKE) build
	./tools/deploy_pages.sh

font:
	$(DOCKER) run --rm -v "$$PWD":/work -w /work python:3.11-slim sh -c \
		"apt-get update -qq && apt-get install -y -qq ca-certificates >/dev/null && pip install -q fonttools brotli && python tools/build_font.py"

clean:
	rm -rf dist
