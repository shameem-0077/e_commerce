FROM python:3.12
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1

RUN apt-get update && apt upgrade -y && apt-get install -y netcat-openbsd python3-pip

RUN mkdir /code
WORKDIR /code
COPY . /code/

# Make .sh scripts executable
RUN find ./scripts/ -type f -iname "*.sh" -exec chmod +x {} \;

COPY requirements.txt /code/requirements.txt

# PIP INSTALL
RUN pip install --upgrade pip==23.2.1
RUN pip install -r requirements.txt
RUN pip cache purge


#ENTRYPOINT ["./scripts/wait-for-it.sh"]
