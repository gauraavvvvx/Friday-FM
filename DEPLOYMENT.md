# Friday FM - Production Deployment Guide

This guide covers deploying Friday FM to a production server.

## Prerequisites

- Ubuntu 22.04 LTS server (4GB RAM, 2 vCPUs, 80GB SSD recommended)
- Domain name pointing to your server
- SSH access with sudo privileges
- Plivo account with phone number
- Google Cloud account with Gemini API access

## Server Setup

### 1. Initial Server Configuration

```bash
# Update system
sudo apt update && sudo apt upgrade -y

# Install required system packages
sudo apt install -y python3.11 python3.11-venv python3-pip \
    ffmpeg nginx certbot python3-certbot-nginx git curl

# Create application user
sudo useradd -m -s /bin/bash fridayfm
sudo usermod -aG sudo fridayfm

# Switch to application user
sudo su - fridayfm
```

### 2. Application Deployment

```bash
# Clone repository
cd /home/fridayfm
git clone https://github.com/your-org/friday-shoutout-radio.git
cd friday-shoutout-radio

# Create virtual environment
python3.11 -m venv venv
source venv/bin/activate

# Install dependencies
pip install --upgrade pip
pip install -r requirements.txt

# Create .env file
cp .env.example .env
nano .env  # Edit with production values
```

### 3. Environment Configuration

Edit `/home/fridayfm/friday-shoutout-radio/.env`:

```env
# Flask Configuration
SECRET_KEY=<generate-random-key-here>
DEBUG=False
FLASK_ENV=production

# Plivo Configuration
PLIVO_AUTH_ID=<your-plivo-auth-id>
PLIVO_AUTH_TOKEN=<your-plivo-auth-token>
PLIVO_PHONE_NUMBER=<your-plivo-number>

# Gemini AI Configuration
GEMINI_API_KEY=<your-gemini-api-key>
GEMINI_MODEL=gemini-1.5-flash

# Google Cloud TTS
GOOGLE_CLOUD_TTS_KEY=<your-google-cloud-key>
TTS_VOICE_NAME=en-US-Neural2-J
TTS_LANGUAGE_CODE=en-US

# Recording Settings
MAX_RECORDING_DURATION=60
MAX_FILE_SIZE_MB=10

# Logging
LOG_LEVEL=INFO
```

**Generate SECRET_KEY**:
```bash
python3 -c "import secrets; print(secrets.token_hex(32))"
```

### 4. Validate Configuration

```bash
source venv/bin/activate
python -c "from config import Config; Config.validate()"
```

## Web Server Setup

### 1. Gunicorn Configuration

Create `/home/fridayfm/friday-shoutout-radio/gunicorn_config.py`:

```python
import multiprocessing

# Server socket
bind = "127.0.0.1:8000"
backlog = 2048

# Worker processes
workers = multiprocessing.cpu_count() * 2 + 1
worker_class = "sync"
worker_connections = 1000
timeout = 30
keepalive = 2

# Logging
accesslog = "/home/fridayfm/friday-shoutout-radio/logs/access.log"
errorlog = "/home/fridayfm/friday-shoutout-radio/logs/error.log"
loglevel = "info"
access_log_format = '%(h)s %(l)s %(u)s %(t)s "%(r)s" %(s)s %(b)s "%(f)s" "%(a)s"'

# Process naming
proc_name = "friday-fm"

# Server mechanics
daemon = False
pidfile = "/home/fridayfm/friday-shoutout-radio/gunicorn.pid"
user = "fridayfm"
group = "fridayfm"
tmp_upload_dir = None
```

Create logs directory:
```bash
mkdir -p /home/fridayfm/friday-shoutout-radio/logs
```

### 2. Systemd Service

Create `/etc/systemd/system/fridayfm.service`:

```ini
[Unit]
Description=Friday FM Radio Platform
After=network.target

[Service]
Type=notify
User=fridayfm
Group=fridayfm
WorkingDirectory=/home/fridayfm/friday-shoutout-radio
Environment="PATH=/home/fridayfm/friday-shoutout-radio/venv/bin"

ExecStart=/home/fridayfm/friday-shoutout-radio/venv/bin/gunicorn \
    --config /home/fridayfm/friday-shoutout-radio/gunicorn_config.py \
    app:app

ExecReload=/bin/kill -s HUP $MAINPID
KillMode=mixed
TimeoutStopSec=5
PrivateTmp=true

Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
```

Enable and start service:
```bash
sudo systemctl daemon-reload
sudo systemctl enable fridayfm
sudo systemctl start fridayfm
sudo systemctl status fridayfm
```

### 3. Nginx Configuration

Create `/etc/nginx/sites-available/fridayfm`:

```nginx
upstream fridayfm {
    server 127.0.0.1:8000 fail_timeout=0;
}

server {
    listen 80;
    server_name fridayfm.yourcompany.com;

    # Security headers
    add_header X-Frame-Options "SAMEORIGIN" always;
    add_header X-Content-Type-Options "nosniff" always;
    add_header X-XSS-Protection "1; mode=block" always;

    # Logging
    access_log /var/log/nginx/fridayfm_access.log;
    error_log /var/log/nginx/fridayfm_error.log;

    # Static files
    location /static/ {
        alias /home/fridayfm/friday-shoutout-radio/static/;
        expires 1y;
        add_header Cache-Control "public, immutable";
    }

    # Proxy to Gunicorn
    location / {
        proxy_set_header Host $http_host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_redirect off;
        proxy_buffering off;
        proxy_pass http://fridayfm;
    }

    # Increase max upload size for recordings
    client_max_body_size 15M;
}
```

Enable site:
```bash
sudo ln -s /etc/nginx/sites-available/fridayfm /etc/nginx/sites-enabled/
sudo nginx -t
sudo systemctl restart nginx
```

### 4. SSL Configuration

```bash
# Install SSL certificate
sudo certbot --nginx -d fridayfm.yourcompany.com

# Test auto-renewal
sudo certbot renew --dry-run
```

## Plivo Configuration

1. Log in to Plivo dashboard
2. Go to your phone number settings
3. Configure Answer URL:
   - URL: `https://fridayfm.yourcompany.com/record_shoutout`
   - Method: POST
4. Enable webhook signature verification

## Automated Episode Production

### 1. Create Production Script

Create `/home/fridayfm/friday-shoutout-radio/scripts/produce_weekly_episode.sh`:

```bash
#!/bin/bash
set -e

# Change to app directory
cd /home/fridayfm/friday-shoutout-radio

# Activate virtual environment
source venv/bin/activate

# Run episode production
python produce_episode.py

# Send notification (optional)
if [ $? -eq 0 ]; then
    echo "Episode produced successfully at $(date)" >> logs/production.log
else
    echo "Episode production failed at $(date)" >> logs/production.log
    # Add alert notification here (email, Slack, etc.)
fi
```

Make executable:
```bash
chmod +x /home/fridayfm/friday-shoutout-radio/scripts/produce_weekly_episode.sh
```

### 2. Configure Cron Job

```bash
# Edit crontab
crontab -e

# Add weekly episode production (every Friday at 9 AM)
0 9 * * 5 /home/fridayfm/friday-shoutout-radio/scripts/produce_weekly_episode.sh
```

## Monitoring & Maintenance

### 1. Log Monitoring

```bash
# Application logs
tail -f /home/fridayfm/friday-shoutout-radio/friday-fm.log

# Gunicorn logs
tail -f /home/fridayfm/friday-shoutout-radio/logs/error.log

# Nginx logs
sudo tail -f /var/log/nginx/fridayfm_error.log
```

### 2. Disk Space Monitoring

Create `/home/fridayfm/friday-shoutout-radio/scripts/cleanup_old_files.sh`:

```bash
#!/bin/bash

# Remove recordings older than 90 days
find /home/fridayfm/friday-shoutout-radio/recordings -type f -mtime +90 -delete

# Remove temp files older than 7 days
find /home/fridayfm/friday-shoutout-radio/temp -type f -mtime +7 -delete

# Archive old episodes (optional)
# Move episodes older than 1 year to archive
```

Add to crontab (daily at 2 AM):
```bash
0 2 * * * /home/fridayfm/friday-shoutout-radio/scripts/cleanup_old_files.sh
```

### 3. Backup Strategy

Create `/home/fridayfm/friday-shoutout-radio/scripts/backup.sh`:

```bash
#!/bin/bash
BACKUP_DIR="/home/fridayfm/backups"
DATE=$(date +%Y-%m-%d)

# Create backup directory
mkdir -p $BACKUP_DIR

# Backup data directory
tar -czf $BACKUP_DIR/data_$DATE.tar.gz \
    /home/fridayfm/friday-shoutout-radio/data/

# Backup episodes
tar -czf $BACKUP_DIR/episodes_$DATE.tar.gz \
    /home/fridayfm/friday-shoutout-radio/static/audio/

# Remove backups older than 30 days
find $BACKUP_DIR -type f -mtime +30 -delete
```

Add to crontab (daily at 3 AM):
```bash
0 3 * * * /home/fridayfm/friday-shoutout-radio/scripts/backup.sh
```

## Security Checklist

- [ ] Firewall configured (allow 80, 443, 22)
- [ ] SSH key-based authentication only
- [ ] Fail2ban installed and configured
- [ ] SSL certificate installed and auto-renewal enabled
- [ ] Environment variables properly secured (.env permissions: 600)
- [ ] Plivo webhook signature verification enabled
- [ ] Rate limiting configured
- [ ] Regular security updates applied
- [ ] Logs regularly reviewed
- [ ] Backups tested and verified

## Performance Optimization

### 1. Database Optimization

If scaling beyond 500 episodes, migrate to PostgreSQL:

```bash
# Install PostgreSQL
sudo apt install postgresql postgresql-contrib

# Create database
sudo -u postgres psql
CREATE DATABASE fridayfm;
CREATE USER fridayfm WITH PASSWORD 'secure_password';
GRANT ALL PRIVILEGES ON DATABASE fridayfm TO fridayfm;
```

### 2. Caching

Add Redis for session caching:

```bash
sudo apt install redis-server
pip install redis flask-caching
```

### 3. CDN Integration

Consider using a CDN for episode audio files:
- CloudFront (AWS)
- Cloud CDN (Google Cloud)
- Cloudflare

## Troubleshooting

### Service won't start

```bash
# Check service status
sudo systemctl status fridayfm

# Check logs
sudo journalctl -u fridayfm -n 50

# Validate configuration
cd /home/fridayfm/friday-shoutout-radio
source venv/bin/activate
python -c "from config import Config; Config.validate()"
```

### Webhook not receiving calls

1. Check Plivo configuration
2. Verify webhook URL is accessible: `curl https://fridayfm.yourcompany.com/health`
3. Check Nginx logs: `sudo tail -f /var/log/nginx/fridayfm_access.log`
4. Verify firewall allows inbound HTTPS

### Episode production fails

```bash
# Run manually to see errors
cd /home/fridayfm/friday-shoutout-radio
source venv/bin/activate
python produce_episode.py --dry-run

# Check API keys are valid
# Check disk space: df -h
# Check FFmpeg: ffmpeg -version
```

## Rollback Procedure

If deployment fails:

```bash
# Stop service
sudo systemctl stop fridayfm

# Restore from backup
cd /home/fridayfm
tar -xzf backups/data_YYYY-MM-DD.tar.gz

# Checkout previous version
cd friday-shoutout-radio
git checkout <previous-commit-hash>

# Restart service
sudo systemctl start fridayfm
```

## Scaling Considerations

For high traffic (>1000 concurrent users):

1. **Horizontal Scaling**: Multiple application servers behind load balancer
2. **Database**: Migrate to PostgreSQL with connection pooling
3. **Storage**: Move recordings/episodes to S3 or Google Cloud Storage
4. **Caching**: Add Redis for session and data caching
5. **Queue**: Use Celery for async episode production
6. **Monitoring**: Add New Relic, DataDog, or similar APM

## Support & Maintenance

- Regular updates: `git pull && pip install -r requirements.txt`
- Monitor disk usage, especially recordings and episodes directories
- Review logs weekly for errors or anomalies
- Test episode production monthly
- Update SSL certificates (automated with certbot)
- Security patches: `sudo apt update && sudo apt upgrade`

---

For questions or issues, refer to the main [README.md](README.md) or create an issue on GitHub.
