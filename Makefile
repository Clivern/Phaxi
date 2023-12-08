PYTHON ?= python
PIP ?= $(PYTHON) -m pip
TOX ?= tox


help: Makefile
	@echo
	@echo " Choose a command run in phaxi:"
	@echo
	@sed -n 's/^##//p' $< | column -t -s ':' |  sed -e 's/^/ /'
	@echo


## config: Install the tools needed to test, build and release.
.PHONY: config
config:
	$(PIP) install --upgrade pip
	$(PIP) install twine wheel tox


## lint: Check code style.
.PHONY: lint
lint:
	@echo "\n==> Lint:"
	$(TOX) -e lint


## test: Run test cases.
.PHONY: test
test:
	@echo "\n==> Run Test Cases:"
	$(TOX) -e py


## ci: Run all CI checks.
.PHONY: ci
ci: lint test
	@echo "\n==> All quality checks passed"


## build: Build the sdist and wheel into dist/.
.PHONY: build
build:
	$(TOX) -e clean
	$(TOX) -e build
	$(PYTHON) -m twine check dist/*


## version: Print the package version.
.PHONY: version
version:
	@sed -n 's/^__version__ = "\(.*\)"/\1/p' src/phaxi/__init__.py


## release: Upload dist/ to PyPI.
.PHONY: release
release:
	$(PYTHON) -m twine upload --repository-url https://upload.pypi.org/legacy/ dist/* --verbose


## install: Install the package into the active environment.
.PHONY: install
install:
	$(PIP) install .
