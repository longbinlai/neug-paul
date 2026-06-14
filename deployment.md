# Deployment Guide

Production deployment guide for World Cup 2026 Graph Dashboard with HTTPS support.

## 📋 Table of Contents

- [Prerequisites](#prerequisites)
- [Server Setup](#server-setup)
- [Application Deployment](#application-deployment)
- [Nginx Configuration](#nginx-configuration)
- [SSL Certificate Setup](#ssl-certificate-setup)
- [Environment Configuration](#environment-configuration)
- [Security Hardening](#security-hardening)
- [Monitoring & Maintenance](#monitoring--maintenance)
- [Backup Strategy](#backup-strategy)
- [Troubleshooting](#troubleshooting)

## 🔧 Prerequisites

### System Requirements
- **OS**: Ubuntu 20.04+ / Debian 11+ / CentOS 8+
- **RAM**: 2GB minimum (4GB recommended)
- **Disk**: 10GB minimum
- **Python**: 3.10 or higher
- **Domain**: Registered domain name pointing to your server

### Required Software
- Python 3.10+
- Nginx
- Certbot (Let's Encrypt)
- systemd

## 🖥️ Server Setup

### 1. Initial Server Configuration

```bash
# Update system
sudo apt update && sudo apt upgrade -y

# Install essential packages
sudo apt install -y python3 python3-pip python3-venv nginx certbot python3-certbot-nginx

# Create application user
sudo useradd -m -s /bin/bash wc2026
sudo usermod -aG www-data wc2026
```

### 2. Firewall Configuration

```bash
# Enable UFW
sudo ufw allow OpenSSH
sudo ufw allow 'Nginx Full'
sudo ufw enable

# Verify
sudo ufw status
```

### 3. Directory Structure

```bash
# Create application directory
sudo mkdir -p /opt/wc2026
sudo chown wc2026:wc2026 /opt/wc2026

# Create log directory
sudo mkdir -p /var/log/wc2026
sudo chown wc2026:wc2026 /var/log/wc2026
```

## 🚀 Application Deployment

### 1. Clone Repository

```bash
sudo -u wc2026 bash
cd /opt/wc2026
git clone https://github.com/alibaba/neug-worldcup-2026 .
```

### 2. Create Virtual Environment

```bash
python3 -m venv venv
source venv/bin/activate
```

### 3. Install Dependencies

```bash
pip install --upgrade pip
pip install neug
```

### 4. Load Graph Data and Match Schedule

```bash
# Load graph data (players, teams, clubs, relationships)
python3 scripts/load_data.py

# Load match schedule and scores
python3 scripts/load_matches.py
```

### 5. Test Application

```bash
# Start in foreground to test
python3 -m wc2026.api

# Press Ctrl+C to stop
```

### 6. Initialize Admin Password

```bash
# Generate secure password
python3 scripts/reset_admin_password.py

# Save the output securely!
# Example output:
# ============================================================
#   Admin Password Reset Successfully
# ============================================================
#   Username: admin
#   Password: xY9#mK2$pL5@nQ8&
# ============================================================
```

**⚠️ IMPORTANT**: Save this password in a secure password manager. It will NOT be shown again.

## 🔐 Nginx Configuration

### 1. Create Nginx Config

```bash
sudo nano /etc/nginx/sites-available/wc2026
```

Add the following configuration:

```nginx
# Redirect HTTP to HTTPS
server {
    listen 80;
    listen [::]:80;
    server_name your-domain.com www.your-domain.com;
    
    # For certificate renewal
    location /.well-known/acme-challenge/ {
        root /var/www/certbot;
    }
    
    # Redirect all other requests to HTTPS
    location / {
        return 301 https://$server_name$request_uri;
    }
}

# HTTPS server
server {
    listen 443 ssl http2;
    listen [::]:443 ssl http2;
    server_name your-domain.com www.your-domain.com;

    # SSL certificates (will be filled by certbot)
    ssl_certificate /etc/letsencrypt/live/your-domain.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/your-domain.com/privkey.pem;

    # SSL configuration
    ssl_protocols TLSv1.2 TLSv1.3;
    ssl_ciphers ECDHE-ECDSA-AES128-GCM-SHA256:ECDHE-RSA-AES128-GCM-SHA256:ECDHE-ECDSA-AES256-GCM-SHA384:ECDHE-RSA-AES256-GCM-SHA384;
    ssl_prefer_server_ciphers off;
    ssl_session_cache shared:SSL:10m;
    ssl_session_timeout 1d;
    
    # HSTS
    add_header Strict-Transport-Security "max-age=63072000" always;

    # Security headers
    add_header X-Frame-Options "SAMEORIGIN" always;
    add_header X-Content-Type-Options "nosniff" always;
    add_header X-XSS-Protection "1; mode=block" always;
    add_header Referrer-Policy "no-referrer-when-downgrade" always;

    # Logging
    access_log /var/log/wc2026/access.log;
    error_log /var/log/wc2026/error.log;

    # Proxy to Python application
    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection 'upgrade';
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_cache_bypass $http_upgrade;
        
        # Timeouts
        proxy_connect_timeout 60s;
        proxy_send_timeout 60s;
        proxy_read_timeout 60s;
    }

    # Static files caching
    location ~* \.(js|css|png|jpg|jpeg|gif|ico|svg|woff|woff2)$ {
        proxy_pass http://127.0.0.1:8000;
        expires 1y;
        add_header Cache-Control "public, immutable";
    }
}
```

### 2. Enable Site

```bash
# Replace 'your-domain.com' with your actual domain
sudo sed -i 's/your-domain.com/your-actual-domain.com/g' /etc/nginx/sites-available/wc2026

# Enable the site
sudo ln -s /etc/nginx/sites-available/wc2026 /etc/nginx/sites-enabled/

# Remove default site
sudo rm /etc/nginx/sites-enabled/default

# Test configuration
sudo nginx -t

# Reload nginx
sudo systemctl reload nginx
```

## 🔒 SSL Certificate Setup

### 1. Obtain Certificate

```bash
# Stop nginx temporarily
sudo systemctl stop nginx

# Obtain certificate
sudo certbot certonly --standalone -d your-domain.com -d www.your-domain.com

# Start nginx
sudo systemctl start nginx
```

### 2. Alternative: Webroot Method

If port 80 is already in use:

```bash
# Create webroot directory
sudo mkdir -p /var/www/certbot

# Update nginx config to serve .well-known from webroot
# (already included in the config above)

# Obtain certificate
sudo certbot certonly --webroot -w /var/www/certbot -d your-domain.com -d www.your-domain.com
```

### 3. Auto-renewal

```bash
# Test renewal
sudo certbot renew --dry-run

# Certbot automatically sets up a cron job or systemd timer
# Verify:
sudo systemctl list-timers | grep certbot
```

## ⚙️ Environment Configuration

### 1. Create Environment File

```bash
sudo -u wc2026 nano /opt/wc2026/.env
```

Add your configuration:

```bash
# AI Model Configuration (Optional - for AI analysis features)
DASHSCOPE_API_KEY=your-dashscope-api-key-here
DASHSCOPE_BASE_URL=https://dashscope.aliyuncs.com/compatible-mode/v1
DASHSCOPE_MODEL=qwen-plus

# Server Configuration
WC2026_HOST=127.0.0.1
WC2026_PORT=8000

# Timezone (default: UTC+8 China, adjust for your region)
SCHEDULE_TZ_OFFSET=8
```

**⚠️ Security**: 
- Never commit `.env` to git
- File permissions should be 600: `chmod 600 .env`
- Only the wc2026 user should have access

### 2. Set Permissions

```bash
sudo chown wc2026:wc2026 /opt/wc2026/.env
sudo chmod 600 /opt/wc2026/.env
```

## 🛡️ Systemd Service

### 1. Create Service File

```bash
sudo nano /etc/systemd/system/wc2026.service
```

Add the following:

```ini
[Unit]
Description=World Cup 2026 Graph Dashboard
After=network.target

[Service]
Type=simple
User=wc2026
Group=wc2026
WorkingDirectory=/opt/wc2026
Environment="PATH=/opt/wc2026/venv/bin"
EnvironmentFile=/opt/wc2026/.env
ExecStart=/opt/wc2026/venv/bin/python -m wc2026.api
Restart=always
RestartSec=10

# Security hardening
NoNewPrivileges=true
PrivateTmp=true
ProtectSystem=strict
ProtectHome=true
ReadWritePaths=/opt/wc2026/data /var/log/wc2026

# Logging
StandardOutput=append:/var/log/wc2026/app.log
StandardError=append:/var/log/wc2026/error.log

[Install]
WantedBy=multi-user.target
```

### 2. Enable and Start Service

```bash
# Reload systemd
sudo systemctl daemon-reload

# Enable service (start on boot)
sudo systemctl enable wc2026

# Start service
sudo systemctl start wc2026

# Check status
sudo systemctl status wc2026

# View logs
sudo journalctl -u wc2026 -f
```

## 🔐 Security Hardening

### 1. File Permissions

```bash
# Application directory
sudo chown -R wc2026:wc2026 /opt/wc2026
sudo chmod -R 755 /opt/wc2026

# Data directory (contains admin credentials)
sudo chmod 700 /opt/wc2026/data
sudo chmod 600 /opt/wc2026/data/.admin.json

# Logs
sudo chown -R wc2026:wc2026 /var/log/wc2026
sudo chmod 755 /var/log/wc2026
```

### 2. Nginx Security

Add to nginx config in the HTTPS server block:

```nginx
# Rate limiting
limit_req_zone $binary_remote_addr zone=api:10m rate=10r/s;
limit_req zone=api burst=20 nodelay;

# Block common attacks
location ~* \.(env|git|gitignore)$ {
    deny all;
    return 404;
}

# Block access to sensitive paths
location ~* /(data|scripts|wc2026|venv)/ {
    deny all;
    return 404;
}
```

### 3. Fail2Ban (Optional)

```bash
sudo apt install fail2ban

sudo nano /etc/fail2ban/jail.local
```

```ini
[wc2026]
enabled = true
port = http,https
filter = wc2026
logpath = /var/log/wc2026/access.log
maxretry = 5
bantime = 3600
findtime = 600
```

```bash
sudo nano /etc/fail2ban/filter.d/wc2026.conf
```

```ini
[Definition]
failregex = ^<HOST> .* "(POST|GET) /api/auth/login.*" 401
ignoreregex =
```

```bash
sudo systemctl restart fail2ban
```

### 4. Disable Direct Port Access

Since nginx handles all traffic, block direct access to port 8000:

```bash
# The application already binds to 127.0.0.1, so it's not accessible externally
# Verify:
sudo netstat -tlnp | grep 8000
# Should show: 127.0.0.1:8000 (not 0.0.0.0:8000)
```

## 📊 Monitoring & Maintenance

### 1. Log Rotation

```bash
sudo nano /etc/logrotate.d/wc2026
```

```
/var/log/wc2026/*.log {
    daily
    rotate 14
    compress
    delaycompress
    missingok
    notifempty
    create 0640 wc2026 wc2026
    sharedscripts
    postrotate
        systemctl reload wc2026 > /dev/null 2>&1 || true
    endscript
}
```

### 2. Health Check Script

```bash
sudo -u wc2026 nano /opt/wc2026/scripts/healthcheck.sh
```

```bash
#!/bin/bash
# Health check for wc2026 service

URL="https://your-domain.com/api/auth/status"
TIMEOUT=5

response=$(curl -s -o /dev/null -w "%{http_code}" --max-time $TIMEOUT $URL)

if [ "$response" != "200" ]; then
    echo "Health check failed: HTTP $response"
    systemctl restart wc2026
    echo "Service restarted at $(date)" >> /var/log/wc2026/healthcheck.log
fi
```

```bash
chmod +x /opt/wc2026/scripts/healthcheck.sh

# Add to crontab
(crontab -l 2>/dev/null; echo "*/5 * * * * /opt/wc2026/scripts/healthcheck.sh") | crontab -
```

### 3. Monitoring Commands

```bash
# Service status
sudo systemctl status wc2026

# View logs
sudo journalctl -u wc2026 -n 50

# Application logs
tail -f /var/log/wc2026/app.log

# Error logs
tail -f /var/log/wc2026/error.log

# Nginx logs
tail -f /var/log/wc2026/access.log

# Resource usage
ps aux | grep wc2026
```

### 4. Update Procedure

```bash
# Stop service
sudo systemctl stop wc2026

# Switch to app user
sudo -u wc2026 bash
cd /opt/wc2026
source venv/bin/activate

# Pull updates
git pull origin main

# Update dependencies
pip install -r requirements.txt

# Reload graph data and schedule if needed
python3 scripts/load_data.py
python3 scripts/load_matches.py

# Exit and restart
exit
sudo systemctl start wc2026

# Verify
sudo systemctl status wc2026
curl https://your-domain.com/api/auth/status
```

## 💾 Backup Strategy

### 1. Automated Backup Script

```bash
sudo -u wc2026 nano /opt/wc2026/scripts/backup.sh
```

```bash
#!/bin/bash
# Backup script for wc2026

BACKUP_DIR="/opt/wc2026/backups"
DATE=$(date +%Y%m%d_%H%M%S)
BACKUP_FILE="$BACKUP_DIR/wc2026_backup_$DATE.tar.gz"

# Create backup directory
mkdir -p $BACKUP_DIR

# Backup important files
tar -czf $BACKUP_FILE \
    -C /opt/wc2026 \
    data/schedule.json \
    data/.admin.json \
    .env \
    2>/dev/null

# Keep only last 7 days
find $BACKUP_DIR -name "wc2026_backup_*.tar.gz" -mtime +7 -delete

echo "Backup created: $BACKUP_FILE"
```

```bash
chmod +x /opt/wc2026/scripts/backup.sh

# Add to crontab (daily at 2 AM)
(crontab -l 2>/dev/null; echo "0 2 * * * /opt/wc2026/scripts/backup.sh") | crontab -
```

### 2. Remote Backup (Optional)

```bash
# Add to backup.sh
REMOTE_BACKUP="user@backup-server:/backups/wc2026"
scp $BACKUP_FILE $REMOTE_BACKUP/
```

### 3. Restore Procedure

```bash
# Stop service
sudo systemctl stop wc2026

# Extract backup
cd /opt/wc2026
tar -xzf /opt/wc2026/backups/wc2026_backup_YYYYMMDD_HHMMSS.tar.gz

# Restart service
sudo systemctl start wc2026
```

## 🔍 Troubleshooting

### Service Won't Start

```bash
# Check logs
sudo journalctl -u wc2026 -n 50 --no-pager

# Check permissions
ls -la /opt/wc2026/data/.admin.json

# Test manually
sudo -u wc2026 bash
cd /opt/wc2026
source venv/bin/activate
python -m wc2026.api
```

### 502 Bad Gateway

```bash
# Check if app is running
sudo systemctl status wc2026

# Check if port is listening
sudo netstat -tlnp | grep 8000

# Check nginx logs
sudo tail -f /var/log/wc2026/error.log

# Restart services
sudo systemctl restart wc2026
sudo systemctl restart nginx
```

### SSL Certificate Issues

```bash
# Test renewal
sudo certbot renew --dry-run

# Force renewal
sudo certbot renew --force-renewal

# Check certificate
sudo certbot certificates
```

### High Memory Usage

```bash
# Check memory
ps aux | grep wc2026

# Restart service to free memory
sudo systemctl restart wc2026

# Consider adding swap space
sudo fallocate -l 2G /swapfile
sudo chmod 600 /swapfile
sudo mkswap /swapfile
sudo swapon /swapfile
echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab
```

### Database Errors

```bash
# Reload graph data
sudo -u wc2026 bash
cd /opt/wc2026
source venv/bin/activate
python3 scripts/load_data.py
exit

# Restart service
sudo systemctl restart wc2026
```

## 📈 Performance Tuning

### 1. Python Optimization

```bash
# Add to systemd service file
Environment="PYTHONOPTIMIZE=1"
Environment="PYTHONUNBUFFERED=1"
```

### 2. Nginx Tuning

Add to nginx config:

```nginx
# Worker processes
worker_processes auto;

# Keepalive
keepalive_timeout 65;
keepalive_requests 100;

# Gzip compression
gzip on;
gzip_types text/plain text/css application/json application/javascript;
gzip_min_length 1000;
```

### 3. System Tuning

```bash
# Increase file descriptors
sudo nano /etc/security/limits.conf
```

```
wc2026 soft nofile 65536
wc2026 hard nofile 65536
```

## ✅ Post-Deployment Checklist

- [ ] Domain DNS points to server IP
- [ ] SSL certificate obtained and valid
- [ ] HTTP redirects to HTTPS
- [ ] Admin password changed from default
- [ ] .env file created with proper permissions
- [ ] Firewall configured (UFW)
- [ ] Service starts on boot
- [ ] Logs are rotating
- [ ] Backups are running
- [ ] Health check is active
- [ ] Security headers present (check with curl -I)
- [ ] Rate limiting configured
- [ ] Tested login/logout functionality
- [ ] Tested AI features (if configured)

## 🆘 Support

- Documentation: https://github.com/alibaba/neug-worldcup-2026
- Issues: https://github.com/alibaba/neug-worldcup-2026/issues
- NeuG: https://github.com/alibaba/neug

---

**Last Updated**: 2026-06-12
**Version**: 1.0
