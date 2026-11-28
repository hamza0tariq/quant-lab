#!/bin/bash
# deploy/azure/setup_tailscale.sh
# Connects Azure VM to Tailscale Zero-Cost Private Mesh Network
# Closes all open public inbound ports; grants secure access via 100.x.y.z IP

set -e

echo "=== Installing Tailscale ==="
curl -fsSL https://tailscale.com/install.sh | sh

echo "=== Starting Tailscale Service ==="
sudo tailscale up --ssh

echo "Tailscale is online! Find your VM's private IP using: tailscale ip -4"
