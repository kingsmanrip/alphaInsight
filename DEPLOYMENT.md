# Employee Clock-In System Deployment Guide

This document details the deployment configuration for the Employee Clock-In application currently running at [alphainsight.site](https://alphainsight.site).

## Deployment Summary

The application was successfully deployed on September 19, 2025, replacing a previous application running on the same domain.

## Server Environment

- **Operating System**: Ubuntu Linux (Hostinger VPS)
- **Web Server**: Nginx 
- **Application Server**: Gunicorn
- **Python Version**: Python 3
- **Domain**: alphainsight.site with SSL/TLS encryption

## Directory Structure

- **/srv/attendance/**
  - **/app/** - Application files
    - app.py - Main Flask application
    - database.py - Database operations
    - attendance.db - SQLite database
    - /static/ - Static assets (CSS, images)
    - /templates/ - HTML templates
    - Other application files
  - **/venv/** - Python virtual environment

## Service Configuration

The application runs as a systemd service for 24/7 availability:

```ini
# /etc/systemd/system/gunicorn.service
[Unit]
Description=Gunicorn instance to serve EmployeeClockIn application
After=network.target

[Service]
User=www-data
Group=www-data
WorkingDirectory=/srv/attendance/app
Environment="PATH=/srv/attendance/venv/bin"
ExecStart=/srv/attendance/venv/bin/gunicorn --workers 2 --bind 127.0.0.1:8000 app:app
Restart=always

[Install]
WantedBy=multi-user.target
```

## Web Server Configuration

Nginx is configured as a reverse proxy with SSL/TLS:

```nginx
# /etc/nginx/sites-available/attendance
# Redirect all HTTP to HTTPS
server {
    listen 80;
    listen [::]:80;
    server_name alphainsight.site www.alphainsight.site;
    return 301 https://$host$request_uri;
}

# HTTPS server
server {
    listen 443 ssl http2;
    listen [::]:443 ssl http2;
    server_name alphainsight.site www.alphainsight.site;

    ssl_certificate /etc/letsencrypt/live/alphainsight.site/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/alphainsight.site/privkey.pem;
    include /etc/letsencrypt/options-ssl-nginx.conf;
    ssl_dhparam /etc/letsencrypt/ssl-dhparams.pem;

    add_header Strict-Transport-Security "max-age=31536000; includeSubDomains; preload" always;
    add_header X-Content-Type-Options "nosniff" always;

    location /static/ {
        alias /srv/attendance/app/static/;
        access_log on;
        expires 30d;
    }

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_read_timeout 60;
    }
}
```

## Dependencies

The application's Python dependencies are:

```
Flask==2.2.2
Werkzeug==2.2.3
fpdf2==2.7.4
gunicorn
```

## Authentication

The application uses a PIN-based authentication system:
- **Admin PIN**: 125690 (defined in app.py)

## Continuous Operation

The application is configured for 24/7 availability with the following features:
- Automatic startup on server boot
- Automatic restart if the application crashes
- Systemd service monitoring

## Backup Information

A backup of the previous application deployment can be found at:
- **/srv/attendance_backup/**

## Maintenance

### Viewing Logs
- **Application Logs**: `sudo journalctl -u gunicorn`
- **Nginx Access Logs**: `sudo tail -f /var/log/nginx/access.log`
- **Nginx Error Logs**: `sudo tail -f /var/log/nginx/error.log`

### Service Management
- **Check Status**: `sudo systemctl status gunicorn`
- **Restart Service**: `sudo systemctl restart gunicorn`
- **Stop Service**: `sudo systemctl stop gunicorn`
- **Start Service**: `sudo systemctl start gunicorn`

### Web Server Management
- **Check Nginx Configuration**: `sudo nginx -t`
- **Reload Nginx**: `sudo systemctl reload nginx`
- **Restart Nginx**: `sudo systemctl restart nginx`

## Deployment History

- **September 19, 2025**: Initial deployment of the Employee Clock-In application
  - Previous application backed up
  - New application installed
  - Static file serving configured
  - Gunicorn service established
  - Nginx configuration updated
