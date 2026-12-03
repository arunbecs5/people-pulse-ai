FROM python:3.12-slim
WORKDIR /srv
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY requirements-runtime.txt /tmp/requirements-runtime.txt
RUN pip install --no-cache-dir -r /tmp/requirements-runtime.txt
COPY packages /packages
ENV PYTHONPATH=/packages/common:/packages/database:/packages/authentication:/packages/authorization:/packages/observability:/packages/messaging:/packages/api-contracts:/packages/ai-common:/packages/agent-sdk:/srv
COPY services/identity-service/app /services/identity
COPY services/organization-service/app /services/organization
COPY services/notification-service/app /services/notification
COPY services/audit-service/app /services/audit
COPY services/platform-service/main.py /srv/main.py
ENV DOMAINS_ROOT=/services
EXPOSE 8000
CMD ["python", "main.py"]
