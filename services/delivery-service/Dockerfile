FROM python:3.12-slim
WORKDIR /srv
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY requirements-runtime.txt /tmp/requirements-runtime.txt
RUN pip install --no-cache-dir -r /tmp/requirements-runtime.txt
COPY packages /packages
ENV PYTHONPATH=/packages/common:/packages/database:/packages/authentication:/packages/authorization:/packages/observability:/packages/messaging:/packages/api-contracts:/packages/ai-common:/packages/agent-sdk:/srv
COPY services/client-project-service/app /services/client
COPY services/resource-management-service/app /services/resource
COPY services/delivery-service/main.py /srv/main.py
ENV DOMAINS_ROOT=/services
EXPOSE 8000
CMD ["python", "main.py"]
