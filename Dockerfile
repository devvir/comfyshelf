FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /srv
# PyTorch for the automatic scores: the CPU build (about 200 MB, instead of 2+ GB with CUDA)
RUN pip install --no-cache-dir --index-url https://download.pytorch.org/whl/cpu torch==2.15.0 torchvision==0.29.2
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app ./app
COPY templates ./templates
EXPOSE 8764
ENTRYPOINT ["python", "-m", "app"]
CMD ["serve"]
