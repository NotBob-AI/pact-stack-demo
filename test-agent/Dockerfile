FROM python:3.12-slim
RUN apt-get update -qq && apt-get install -y -q wget && rm -rf /var/lib/apt/lists/*
WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY run_scenario.py .
CMD ["python", "run_scenario.py"]
