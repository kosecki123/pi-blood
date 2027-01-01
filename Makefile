BLOOD ?= .local/blood
PREFIX ?= $(HOME)/.local
.PHONY: all bootstrap build dev check test live install
all: build

bootstrap:
	sh scripts/bootstrap.sh

.local/blood:
	sh scripts/bootstrap.sh

build: $(BLOOD)
	mkdir -p bin
	$(BLOOD) build -o bin/pi-blood

dev: $(BLOOD)
	mkdir -p bin
	$(BLOOD) build --dev -o bin/pi-blood

check: $(BLOOD)
	$(BLOOD) check

test: dev
	$(BLOOD) test
	python3 -m unittest discover -v -s tests

live: build
	python3 tests/live.py

install: build
	install -d "$(PREFIX)/bin"
	install -m 755 bin/pi-blood "$(PREFIX)/bin/pi-blood"
