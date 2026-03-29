FROM python:3.11-slim

WORKDIR /app

# Install dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application files
COPY main.py .
COPY env.py .
COPY models.py .
COPY tasks.py .
COPY grader.py .
COPY inference.py .
COPY dataset.json .
COPY openenv.yaml .

# Expose port for Hugging Face Spaces and local Docker usage
EXPOSE 7860

# Environment variables (override at runtime)
ENV OPENAI_API_KEY=""
ENV CYBERGUARD_API_URL="http://localhost:7860"

# Start FastAPI with uvicorn
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "7860", "--workers", "1"]
