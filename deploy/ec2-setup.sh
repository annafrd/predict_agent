#!/bin/bash
# EC2 Instance Setup Script for Solana DeFi Price Prediction Agent
# Run this script on a fresh Amazon Linux 2023 or Ubuntu 22.04 EC2 instance
#
# Usage: curl -sSL https://raw.githubusercontent.com/YOUR_REPO/main/deploy/ec2-setup.sh | bash

set -e

echo "=============================================="
echo "  Solana DeFi Price Prediction Agent Setup"
echo "=============================================="

# Detect OS
if [ -f /etc/os-release ]; then
    . /etc/os-release
    OS=$ID
else
    echo "Cannot detect OS"
    exit 1
fi

echo "Detected OS: $OS"

# Update system
echo "[1/6] Updating system packages..."
if [ "$OS" = "ubuntu" ] || [ "$OS" = "debian" ]; then
    sudo apt-get update
    sudo apt-get upgrade -y
elif [ "$OS" = "amzn" ] || [ "$OS" = "rhel" ] || [ "$OS" = "centos" ]; then
    sudo yum update -y
fi

# Install Docker
echo "[2/6] Installing Docker..."
if [ "$OS" = "ubuntu" ] || [ "$OS" = "debian" ]; then
    # Remove old versions
    sudo apt-get remove -y docker docker-engine docker.io containerd runc 2>/dev/null || true

    # Install dependencies
    sudo apt-get install -y \
        ca-certificates \
        curl \
        gnupg \
        lsb-release

    # Add Docker GPG key
    sudo mkdir -p /etc/apt/keyrings
    curl -fsSL https://download.docker.com/linux/$OS/gpg | sudo gpg --dearmor -o /etc/apt/keyrings/docker.gpg

    # Add Docker repository
    echo \
        "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.gpg] https://download.docker.com/linux/$OS \
        $(lsb_release -cs) stable" | sudo tee /etc/apt/sources.list.d/docker.list > /dev/null

    # Install Docker
    sudo apt-get update
    sudo apt-get install -y docker-ce docker-ce-cli containerd.io docker-compose-plugin

elif [ "$OS" = "amzn" ]; then
    # Amazon Linux 2023
    sudo yum install -y docker
    sudo systemctl start docker
    sudo systemctl enable docker

    # Install Docker Compose
    sudo curl -L "https://github.com/docker/compose/releases/latest/download/docker-compose-$(uname -s)-$(uname -m)" -o /usr/local/bin/docker-compose
    sudo chmod +x /usr/local/bin/docker-compose
fi

# Start Docker and enable on boot
sudo systemctl start docker
sudo systemctl enable docker

# Add current user to docker group
sudo usermod -aG docker $USER

echo "[3/6] Installing Git..."
if [ "$OS" = "ubuntu" ] || [ "$OS" = "debian" ]; then
    sudo apt-get install -y git
elif [ "$OS" = "amzn" ]; then
    sudo yum install -y git
fi

# Create application directory
echo "[4/6] Creating application directory..."
sudo mkdir -p /opt/predict-agent
sudo chown $USER:$USER /opt/predict-agent

# Setup firewall (if UFW is available)
echo "[5/6] Configuring firewall..."
if command -v ufw &> /dev/null; then
    sudo ufw allow 22/tcp    # SSH
    sudo ufw allow 80/tcp    # HTTP
    sudo ufw allow 443/tcp   # HTTPS
    sudo ufw allow 8000/tcp  # API (optional, remove in production)
    sudo ufw --force enable
elif command -v firewall-cmd &> /dev/null; then
    sudo firewall-cmd --permanent --add-port=22/tcp
    sudo firewall-cmd --permanent --add-port=80/tcp
    sudo firewall-cmd --permanent --add-port=443/tcp
    sudo firewall-cmd --permanent --add-port=8000/tcp
    sudo firewall-cmd --reload
fi

# Create swap file (useful for t2.micro instances)
echo "[6/6] Creating swap file (2GB)..."
if [ ! -f /swapfile ]; then
    sudo fallocate -l 2G /swapfile
    sudo chmod 600 /swapfile
    sudo mkswap /swapfile
    sudo swapon /swapfile
    echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab
fi

echo ""
echo "=============================================="
echo "  Setup Complete!"
echo "=============================================="
echo ""
echo "Next steps:"
echo ""
echo "1. Log out and log back in (for docker group to take effect):"
echo "   exit"
echo ""
echo "2. Clone your repository:"
echo "   cd /opt/predict-agent"
echo "   git clone https://github.com/YOUR_USERNAME/predict_agent.git ."
echo ""
echo "3. Create .env file with your API keys:"
echo "   cp .env.example .env"
echo "   nano .env"
echo ""
echo "4. Start the application:"
echo "   docker compose up -d"
echo ""
echo "5. Check logs:"
echo "   docker compose logs -f"
echo ""
echo "Application will be available at:"
echo "  - API: http://YOUR_EC2_PUBLIC_IP:8000"
echo "  - Docs: http://YOUR_EC2_PUBLIC_IP:8000/docs"
echo ""
