FROM python:3.9-slim

WORKDIR /opt
RUN apt update && apt install -y \
    git \
    build-essential \
    procps \
    && rm -rf /var/lib/apt/lists/*
RUN git clone https://github.com/KalinduWijerathna/ryu.git

WORKDIR /opt/ryu
RUN pip uninstall -y pip && \
    python -m ensurepip && \
    python -m pip install "pip<23" && \
    pip install "setuptools<59" wheel==0.37.1
RUN pip install --no-build-isolation .

EXPOSE 6653
EXPOSE 8080

CMD ["ryu-manager", "--verbose", "--ofp-tcp-listen-port", "6653", "--wsapi-port", "8080", "ryu.app.ibn_controller.ibn_app"]
