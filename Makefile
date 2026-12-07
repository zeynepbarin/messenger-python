# Makefile - HW2 Team Project: Socket Chat (Python, TCP, IRC / RFC 2812 subset)
# Team information and who-did-what: see README.md
#
# Usage:
#   make check                     -> compile all .py files (syntax check)
#   make server                    -> start the chat server on port 12000
#   make client                    -> start a client, connect to localhost
#   make client HOST=192.168.0.12  -> connect to a server on another computer
#   make zip                       -> build the submission zip file
#   make clean                     -> remove build artifacts

PYTHON ?= python3
HOST   ?= localhost
SRC     = server.py client.py
ZIPNAME = hw2_socket_chat.zip

.PHONY: help check server client zip clean

help:
	@echo "Targets:"
	@echo "  make check                     compile (syntax check) all sources"
	@echo "  make server                    run the server (port 12000)"
	@echo "  make client [HOST=<server-ip>] run a client (default HOST=localhost)"
	@echo "  make zip                       create $(ZIPNAME) for submission"
	@echo "  make clean                     remove build artifacts"

check:
	$(PYTHON) -m py_compile $(SRC)
	@echo "OK: all sources compiled without errors"

server: check
	$(PYTHON) server.py

client: check
	$(PYTHON) client.py $(HOST)

zip: clean
	rm -f $(ZIPNAME)
	zip $(ZIPNAME) $(SRC) Makefile README.md

clean:
	rm -rf __pycache__
