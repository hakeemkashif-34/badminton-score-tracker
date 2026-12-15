# The Python rules service: rules questions and match reports over gRPC.
# Built from the project folder, with only what it needs (see rules.Dockerfile.dockerignore).
FROM python:3.12-slim
WORKDIR /app
COPY docker/rules-requirements.txt .
RUN pip install --no-cache-dir -r rules-requirements.txt
COPY badminton_tracker/__init__.py badminton_tracker/claude_api.py badminton_tracker/
COPY badminton_tracker/court badminton_tracker/court
COPY badminton_tracker/rules badminton_tracker/rules
COPY badminton_tracker/history badminton_tracker/history
COPY badminton_tracker/report badminton_tracker/report
COPY badminton_tracker/rulebook badminton_tracker/rulebook
COPY badminton_tracker/protos badminton_tracker/protos
COPY badminton_tracker/services/__init__.py badminton_tracker/services/output.py badminton_tracker/services/rules_service.py badminton_tracker/services/
COPY run_rules_service.py .
# rules/ (the PDF, its index and the embedding model) is mounted from the Mac.
EXPOSE 50052
ENTRYPOINT ["python", "-u", "run_rules_service.py"]
