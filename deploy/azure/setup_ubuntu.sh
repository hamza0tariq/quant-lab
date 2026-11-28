#!/bin/bash
# deploy/azure/setup_ubuntu.sh
# Automated 1-Click Setup for Ubuntu 24.04 LTS ($0 Azure Free Tier VM)
# Configures 6GB Swap, Python 3.11+, Wine 9.x + Xvfb for Headless MT5

set -e

echo "=== [1/6] Updating System Packages ==="
sudo apt-get update && sudo apt-get upgrade -y
sudo apt-get install -y software-properties-common curl wget git build-essential ffmpeg python3 python3-pip python3-venv xvfb

echo "=== [2/6] Configuring 6 GB High-Speed Linux Swapfile ==="
if [ ! -f /swapfile ]; then
    sudo fallocate -l 6G /swapfile
    sudo chmod 600 /swapfile
    sudo mkswap /swapfile
    sudo swapon /swapfile
    echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab
    echo "vm.swappiness=20" | sudo tee -a /etc/sysctl.conf
    sudo sysctl -p
    echo "6GB Swapfile configured successfully!"
else
    echo "Swapfile already exists. Skipping."
fi

echo "=== [3/6] Installing Wine 9.x for Headless MT5 ==="
sudo dpkg --add-architecture i386
sudo mkdir -pm755 /etc/apt/keyrings
sudo wget -O /etc/apt/keyrings/winehq-archive.key https://dl.winehq.org/wine-builds/winehq.key
sudo wget -NP /etc/apt/sources.list.d/ https://dl.winehq.org/wine-builds/ubuntu/dists/noble/winehq-noble.sources
sudo apt-get update
sudo apt-get install --install-recommends -y winehq-stable || sudo apt-get install -y wine

echo "=== [4/6] Setting Up Python Virtual Environment ==="
cd /opt
if [ ! -d "/opt/quant-lab" ]; then
    sudo mkdir -p /opt/quant-lab
    sudo chown -R $USER:$USER /opt/quant-lab
fi

cd /opt/quant-lab
python3 -m venv venv
source venv/bin/activate
pip install --upgrade pip
pip install fastapi uvicorn pydantic pandas numpy scipy yt-dlp youtube_transcript_api markitdown pdfplumber requests

echo "=== [5/6] Creating Headless Xvfb Virtual Display Configuration ==="
echo 'export DISPLAY=:99' >> ~/.bashrc

echo "=== [6/6] Setup Complete! ==="
echo "Azure VM is configured and ready for Quant Lab deployment."
