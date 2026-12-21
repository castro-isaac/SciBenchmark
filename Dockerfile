FROM python:3.13-slim
RUN pip install --no-cache-dir numpy==2.4.4
COPY runner.py /runner.py
USER 65534:65534
ENTRYPOINT ["python", "-I", "-B", "/runner.py"]
