FROM python:3.13-slim
RUN pip install --no-cache-dir azure-cosmos==4.17.2
COPY load.py /load.py
ENTRYPOINT ["python", "/load.py"]
