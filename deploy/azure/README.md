# Quant Lab 24/7 Cloud Cluster: Azure Free VM Deployment Guide ($0 Spend)

This guide documents the complete end-to-end procedure for deploying the **Quant Lab Upgraded** cluster on an **Azure Free Tier Linux VM** (`Standard_B1s` 1 vCPU, 1 GB RAM) with **zero cloud bill ($0.00)**.

---

## 1. Cloud Architecture & Zero-Cost Guarantees

| Component | Cloud Tier / Resource | Monthly Cost | Zero-Cost Mechanism |
| :--- | :--- | :--- | :--- |
| **Compute VM** | Azure `Standard_B1s` (Ubuntu 24.04 LTS) | **$0.00** | Covered 100% by Azure 12-Month Free Services (750 hrs/mo) |
| **Memory Buffer** | 6.0 GB Linux NVMe Swapfile | **$0.00** | Expands physical 1 GB RAM to 7 GB virtual headroom for WFO & ML |
| **Network & Mesh** | Tailscale Encrypted WireGuard Mesh | **$0.00** | Free plan covers up to 100 devices; zero public IP address cost |
| **AI LLM Inference** | Multi-Account Pool (`gemini` / `agy` CLI) | **$0.00** | Google AI Pro tier rotated across 4 accounts with 429 quota failover |
| **Process Daemon** | Linux `systemd` (3 isolated units) | **$0.00** | Headless background processes running 24/7 with auto-restart |

---

## 2. Azure VM Creation Steps

1. Log into the **Azure Portal** (`portal.azure.com`).
2. Navigate to **Virtual Machines** $\rightarrow$ **Create** $\rightarrow$ **Azure Virtual Machine**.
3. Configure the VM specifications:
   - **Subscription / Resource Group:** Azure Free / `QuantLab-RG`
   - **Virtual Machine Name:** `quantlab-cloud-node`
   - **Region:** Any region eligible for Free Tier (e.g. `East US`, `West Europe`)
   - **Image:** `Ubuntu Server 24.04 LTS - x64 Gen2`
   - **Size:** `Standard_B1s` (1 vCPU, 1 GiB memory - Free service eligible)
   - **Authentication Type:** SSH Public Key
   - **OS Disk:** 30 GiB Standard SSD (Eligible for Free Tier)
   - **Public Inbound Ports:** None required if using Tailscale, or allow SSH (Port 22) for initial setup.
4. Click **Review + create** $\rightarrow$ **Create**.

---

## 3. Server Initialization & Environment Setup

### Step 3.1: Connect via SSH
```bash
ssh -i /path/to/your/key.pem azureuser@<VM_PUBLIC_IP>
```

### Step 3.2: Transfer Quant Lab Codebase
From your local Windows machine:
```powershell
# Copy Quant Lab Upgraded folder to remote Azure VM
scp -i /path/to/key.pem -r "C:\Users\<user>\Desktop\Quant Lab Upgraded" azureuser@<VM_PUBLIC_IP>:/home/azureuser/quant-lab
```

### Step 3.3: Execute 1-Click Automated Setup Script
On the Azure VM:
```bash
cd /home/azureuser/quant-lab/deploy/azure
chmod +x setup_ubuntu.sh setup_tailscale.sh
./setup_ubuntu.sh
```
*This automatically creates the 6GB swapfile, tunes `vm.swappiness=20`, installs Python 3.11+, Wine 9.x, and all quantitative dependencies.*

---

## 4. Zero-Port Mesh Security (Tailscale Setup)

To access your Web Terminal without exposing open ports to the public internet:
```bash
sudo ./setup_tailscale.sh
sudo tailscale up
```
Authenticate via the generated URL in your browser. Note the assigned Tailscale IP (e.g., `100.x.y.z`).
Now, your Web Terminal is accessible from your phone or PC securely at:
`http://100.x.y.z:8000`

---

## 5. Google AI Pro Pool Authentication (CLI Rotation)

Install the Gemini CLI and Antigravity CLI globally on the VM:
```bash
npm install -g @google/gemini-cli
# Authenticate your 4 Google AI Pro accounts:
gemini auth login --account account_1
gemini auth login --account account_2
gemini auth login --account account_3
gemini auth login --account account_4
```
Verify the pool status:
```bash
python3 -c "from ai_engine.account_manager import MultiAccountAIManager; print(MultiAccountAIManager().get_status_report())"
```

---

## 6. Telegram Bot Configuration

Edit `config/telegram.json` on the VM:
```json
{
  "bot_token": "REPLACE_ME",
  "allowed_chat_ids": [],
  "poll_interval_seconds": 2
}
```
*Send `/start` to your bot on Telegram; it will greet you and record your Chat ID for real-time Tier-1 qualification alerts.*

---

## 7. Starting the 24/7 Autonomous Background Daemons

Copy the systemd service files into system directory:
```bash
sudo cp deploy/azure/*.service /etc/systemd/system/
sudo systemctl daemon-reload

# Enable and start all three 24/7 services:
sudo systemctl enable --now quantlab.service      # Master FIFO Queue Daemon
sudo systemctl enable --now quantlab_web.service  # FastAPI Web Terminal (port 8000)
sudo systemctl enable --now quantlab_tg.service   # Telegram Conversational Bot
```

### Check Service Status & Logs:
```bash
# Check status
sudo systemctl status quantlab quantlab_web quantlab_tg

# Stream live master logs
journalctl -u quantlab -f
journalctl -u quantlab_web -f
```

---

## 8. Web Terminal Operations

Open your browser to `http://<Tailscale_IP>:8000` (or `http://localhost:8000` if port-forwarded).
1. **Visual Pipeline Inspector:** Paste an SSRN paper link, YouTube video URL, or trading hypothesis. Click **Execute Mechanical Pipeline** to watch Phase 1 to Phase 4 execute step-by-step with complete input/output inspection.
2. **Conversational Quant Agent:** Chat with the Lead Quantitative Architect AI directly from the web interface or Telegram.
3. **Graphify Knowledge Brain:** Explore the 3,113-node institutional knowledge graph interactively.
4. **Strategy Vault & Autopsies:** Review certified Tier-1 strategies and autopsy records of rejected hypotheses.
