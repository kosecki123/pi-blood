BLOOD ?= .local/blood
PREFIX ?= $(HOME)/.local
.PHONY: all bootstrap build dev check test live install terminal-deps terminal-test dist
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
	$(BLOOD) lint
	$(CC) -Wall -Wextra -Wpedantic -fsyntax-only native/host.c native/thumbnail.c

test: dev
	$(BLOOD) test
	python3 -m unittest discover -v -s tests

terminal-deps:
	mkdir -p .local/emulators
	cp tests/terminal/package.json tests/terminal/package-lock.json .local/emulators/
	npm ci --prefix .local/emulators --ignore-scripts --no-audit --no-fund

# When testing an installed package, use that executable in both emulators.
terminal-test: $(if $(PI_BLOOD_TEST_BINARY),,build)
	python3 scripts/screens.py
	python3 scripts/tmux_check.py

live: build
	python3 tests/live.py

install: build
	install -d "$(PREFIX)/bin"
	install -m 755 bin/pi-blood "$(PREFIX)/bin/pi-blood"

dist:
	python3 scripts/release.py
