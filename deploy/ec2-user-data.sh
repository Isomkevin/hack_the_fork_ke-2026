#!/bin/bash
# Paste as "User data" when launching an Amazon Linux 2023 EC2 instance (t3.small or larger).
# Security group: allow inbound TCP 80 from anywhere.
# After about 3 minutes the app is live at http://<public-ip>/
set -euxo pipefail
dnf install -y git python3.11 python3.11-pip
cd /opt
git clone https://github.com/Isomkevin/hack_the_fork_ke-2026.git mseto
cd mseto
python3.11 -m venv .venv
.venv/bin/pip install -r requirements.txt
# Optional: Bedrock explanations (the instance role needs bedrock:InvokeModel)
# echo 'MSETO_BEDROCK_MODEL_ID=<a text model enabled in your account>' >> /etc/environment
cat > /etc/systemd/system/mseto.service <<'UNIT'
[Unit]
Description=Mseto Lab
After=network.target
[Service]
WorkingDirectory=/opt/mseto
EnvironmentFile=-/etc/environment
ExecStart=/opt/mseto/.venv/bin/uvicorn mseto.api:app --host 0.0.0.0 --port 80
Restart=always
[Install]
WantedBy=multi-user.target
UNIT
systemctl daemon-reload
systemctl enable --now mseto
