# SMF Works lip-sync music video kit
PY ?= .venv/bin/python
.PHONY: setup setup-test model fonts test help
help:
	@echo "make setup      - create .venv and install everything (CPU)"
	@echo "make setup-test - minimal venv for the synthetic self-test"
	@echo "make model      - download the MediaPipe FaceLandmarker model to models/"
	@echo "make fonts      - fetch the open-licence fonts used by the lyric layer (Anton, Oswald)"
	@echo "make test       - run the synthetic self-test (needs ffmpeg)"

# Debian/Ubuntu ships python3 without the venv module. A failed `python3 -m venv`
# also leaves a broken .venv, which would make a later retry fail, so remove it
# before trying the uv fallback (only when uv is already on PATH).
.venv/bin/python:
	rm -rf .venv
	python3 -m venv .venv || { rm -rf .venv; command -v uv >/dev/null 2>&1 && uv venv --python 3.12 .venv; } || { \
	  echo "python3 venv failed and uv is not on PATH." >&2; \
	  echo "Debian/Ubuntu: sudo apt-get install -y python3-venv   then re-run." >&2; \
	  exit 1; }

setup: .venv/bin/python
	$(PY) -m pip install --upgrade pip
	$(PY) -m pip install torch torchaudio --index-url https://download.pytorch.org/whl/cpu
	$(PY) -m pip install -r requirements.txt pytest
setup-test: .venv/bin/python
	$(PY) -m pip install -r requirements-test.txt
model:
	$(PY) scripts/mouth_curve.py --download-model models/face_landmarker.task
fonts:
	mkdir -p ~/.local/share/fonts
	curl -fsSL -o ~/.local/share/fonts/Anton-Regular.ttf https://github.com/google/fonts/raw/main/ofl/anton/Anton-Regular.ttf
	curl -fsSL -o ~/.local/share/fonts/Oswald.ttf "https://github.com/google/fonts/raw/main/ofl/oswald/Oswald%5Bwght%5D.ttf"
	fc-cache -f >/dev/null || true
test:
	$(PY) -m pytest -q tests
