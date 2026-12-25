FROM python:3.14.3

WORKDIR /Backend

COPY manage.py .

CMD ["python", "manage.py"]

