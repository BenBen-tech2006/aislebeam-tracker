# Build từ gốc repo:  docker build -f system/sim-agv/Dockerfile -t aislesim .
FROM python:3.12-slim
WORKDIR /app
COPY system/sim-agv/requirements.txt system/sim-agv/requirements.txt
RUN pip install --no-cache-dir -r system/sim-agv/requirements.txt
COPY ref/sim/rt.py ref/sim/rt.py
COPY system/contracts system/contracts
COPY system/sim-agv system/sim-agv
WORKDIR /app/system/sim-agv
# dò tia lúc build để container khởi động ngay
RUN python -m aislesim build-channel
ENTRYPOINT ["python", "-m", "aislesim"]
CMD ["run"]
