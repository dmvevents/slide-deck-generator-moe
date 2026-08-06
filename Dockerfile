# Slide-deck generation engine -- portable container.
#
# The PowerPoint composition engine runs on CPU; no GPU is needed in this
# image. Point it at a model backend (Anthropic / Bedrock / an OpenAI-
# compatible GPU endpoint) via env vars at run time -- see providers.py.
#
# Build:
#   docker build -t moe-deck-engine .
#
# Run (Bedrock, S3 in/out -- the AWS-native path):
#   docker run --rm \
#     -e DECK_MODEL_BACKEND=bedrock \
#     -e DECK_MODEL=anthropic.claude-3-5-sonnet-20241022-v2:0 \
#     -e AWS_REGION=us-east-1 \
#     moe-deck-engine \
#     python run_batch.py --input s3://moe-lessons/it/ \
#                         --subject it --unit 2 \
#                         --output s3://moe-decks/it/
#
# Run (self-hosted GPU model behind an OpenAI-compatible endpoint):
#   docker run --rm \
#     -e DECK_MODEL_BACKEND=openai \
#     -e DECK_OPENAI_BASE_URL=http://gpu-host:8000/v1 \
#     -e DECK_MODEL=llama-3.3-70b \
#     -v $PWD/lessons:/data/in -v $PWD/decks:/data/out \
#     moe-deck-engine \
#     python run_batch.py --input /data/in --subject it --unit 2 --output /data/out
#
# Run the interactive web UI instead of the batch CLI:
#   docker run --rm -p 5000:5000 -e DECK_MODEL_BACKEND=bedrock ... \
#     moe-deck-engine python app.py

FROM python:3.11-slim

# System deps: LibreOffice (headless render/QA), fonts, poppler (pdf), the
# build bits python-pptx/lxml/pillow need. Kept lean.
RUN apt-get update && apt-get install -y --no-install-recommends \
        libreoffice-impress \
        poppler-utils \
        fonts-dejavu \
        libjpeg62-turbo \
        zlib1g \
    && rm -rf /var/lib/apt/lists/*

WORKDIR /app

# Python deps. The three AI backends are OPTIONAL extras so an image can be
# built with only the one the team uses; by default we install all three
# for convenience. Trim requirements-ai.txt to slim the image.
COPY requirements.txt requirements-ai.txt ./
RUN pip install --no-cache-dir -r requirements.txt \
    && pip install --no-cache-dir -r requirements-ai.txt

COPY . .

# Non-root for safety in orchestrators that require it.
RUN useradd -m runner && chown -R runner:runner /app
USER runner

# Default: show the batch runner's help. Override the command at run time.
CMD ["python", "run_batch.py", "--help"]
