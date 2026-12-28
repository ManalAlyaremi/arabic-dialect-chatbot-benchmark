# A container that runs the benchmark notebook with fixed Python and library versions.
# Build:  docker build -t arabic-benchmark .
# Run:    docker run --rm -p 8888:8888 --env-file .env -v "${PWD}/data:/app/data" arabic-benchmark
FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

# Libraries first: Docker reuses this layer until requirements.txt changes
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# The application: code, notebook, questions and policy sheets (no keys, no results)
COPY src/ src/
COPY benchmark.ipynb .
COPY data/questions.csv data/
COPY data/policies/ data/policies/

# Run as an ordinary user, not root
RUN useradd --create-home bench && chown -R bench /app
USER bench

EXPOSE 8888
CMD ["jupyter", "notebook", "--ip=0.0.0.0", "--port=8888", "--no-browser"]
