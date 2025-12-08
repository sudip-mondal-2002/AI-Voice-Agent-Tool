terraform {
  required_version = ">= 1.0"
  
  required_providers {
    digitalocean = {
      source  = "digitalocean/digitalocean"
      version = "~> 2.0"
    }
    null = {
      source  = "hashicorp/null"
      version = "~> 3.0"
    }
  }
}

provider "digitalocean" {
  token = var.do_token
}

# SSH Key for accessing the droplets
resource "digitalocean_ssh_key" "default" {
  name       = "ai-voice-agent-key"
  public_key = file(pathexpand(var.ssh_public_key_path))
}

# ===================
# BACKEND DROPLET
# ===================
resource "digitalocean_droplet" "backend" {
  name     = "ai-voice-backend"
  region   = var.region
  size     = var.droplet_size
  image    = "docker-20-04"
  ssh_keys = [digitalocean_ssh_key.default.fingerprint]
  tags     = ["ai-voice-agent", "backend"]
}

# ===================
# FRONTEND DROPLET
# ===================
resource "digitalocean_droplet" "frontend" {
  name     = "ai-voice-frontend"
  region   = var.region
  size     = "s-1vcpu-1gb"  # Smaller size for frontend
  image    = "docker-20-04"
  ssh_keys = [digitalocean_ssh_key.default.fingerprint]
  tags     = ["ai-voice-agent", "frontend"]
}

# ===================
# DEPLOY BACKEND (with SSL via Caddy)
# ===================
resource "null_resource" "deploy_backend" {
  depends_on = [digitalocean_droplet.backend]

  triggers = {
    always_run = timestamp()
  }

  provisioner "local-exec" {
    command = <<-EOT
      SSH_KEY="${pathexpand(var.ssh_private_key_path)}"
      HOST="root@${digitalocean_droplet.backend.ipv4_address}"
      SSH_OPTS="-o StrictHostKeyChecking=no -o ConnectTimeout=10 -i $SSH_KEY"
      BACKEND_DOMAIN="${digitalocean_droplet.backend.ipv4_address}.sslip.io"
      
      echo "Waiting for backend SSH..."
      for i in $(seq 1 30); do
        if ssh $SSH_OPTS $HOST "echo 'SSH ready'" 2>/dev/null; then
          break
        fi
        sleep 10
      done
      
      ssh $SSH_OPTS $HOST "mkdir -p /root/app/backend"
      
      rsync -avz --progress \
        --exclude '__pycache__' \
        --exclude '.venv' \
        --exclude 'venv' \
        --exclude '.git' \
        --exclude '*.pyc' \
        --exclude '.env' \
        -e "ssh $SSH_OPTS" \
        ${path.module}/../backend/ $HOST:/root/app/backend/
      
      sleep 3
      
      # Create .env
      ssh $SSH_OPTS $HOST "cat > /root/app/backend/.env << 'ENVEOF'
SUPABASE_DB_URL=${var.supabase_db_url}
RETELL_API_KEY=${var.retell_api_key}
RETELL_AGENT_ID=${var.retell_agent_id}
OPENAI_API_KEY=${var.openai_api_key}
ENVEOF"
      
      # Create Caddyfile for automatic HTTPS
      ssh $SSH_OPTS $HOST "cat > /root/app/Caddyfile << 'CADDYEOF'
$BACKEND_DOMAIN {
    reverse_proxy backend:8000
}
CADDYEOF"
      
      # Create docker-compose with Caddy for SSL
      ssh $SSH_OPTS $HOST "cat > /root/app/docker-compose.yml << 'DCEOF'
services:
  caddy:
    image: caddy:alpine
    container_name: caddy-proxy
    ports:
      - \"80:80\"
      - \"443:443\"
    volumes:
      - ./Caddyfile:/etc/caddy/Caddyfile
      - caddy_data:/data
      - caddy_config:/config
    depends_on:
      - backend
    restart: unless-stopped

  backend:
    build:
      context: ./backend
      dockerfile: Dockerfile
    container_name: ai-voice-backend
    expose:
      - \"8000\"
    env_file:
      - ./backend/.env
    restart: unless-stopped

volumes:
  caddy_data:
  caddy_config:
DCEOF"
      
      # Install docker compose and start
      ssh $SSH_OPTS $HOST "apt-get update && apt-get install -y docker-compose-plugin"
      ssh $SSH_OPTS $HOST "cd /root/app && docker compose up --build -d"
      
      echo "Backend deployed with SSL!"
    EOT
  }
}

# ===================
# DEPLOY FRONTEND (with SSL via Caddy)
# ===================
resource "null_resource" "deploy_frontend" {
  depends_on = [digitalocean_droplet.frontend, digitalocean_droplet.backend, null_resource.deploy_backend]

  triggers = {
    always_run = timestamp()
  }

  provisioner "local-exec" {
    command = <<-EOT
      SSH_KEY="${pathexpand(var.ssh_private_key_path)}"
      HOST="root@${digitalocean_droplet.frontend.ipv4_address}"
      SSH_OPTS="-o StrictHostKeyChecking=no -o ConnectTimeout=10 -i $SSH_KEY"
      BACKEND_URL="https://${digitalocean_droplet.backend.ipv4_address}.sslip.io"
      FRONTEND_DOMAIN="${digitalocean_droplet.frontend.ipv4_address}.sslip.io"
      
      echo "Waiting for frontend SSH..."
      for i in $(seq 1 30); do
        if ssh $SSH_OPTS $HOST "echo 'SSH ready'" 2>/dev/null; then
          break
        fi
        sleep 10
      done
      
      ssh $SSH_OPTS $HOST "mkdir -p /root/app/frontend"
      
      rsync -avz --progress \
        --exclude 'node_modules' \
        --exclude '.git' \
        --exclude 'dist' \
        -e "ssh $SSH_OPTS" \
        ${path.module}/../frontend/ $HOST:/root/app/frontend/
      
      sleep 3
      
      # Create Dockerfile that uses HTTPS backend URL
      ssh $SSH_OPTS $HOST "cat > /root/app/frontend/Dockerfile.prod << DFEOF
FROM node:20-alpine AS builder
WORKDIR /app
COPY package*.json ./
RUN npm install
COPY . .
RUN VITE_API_URL=$BACKEND_URL npm run build

FROM nginx:alpine
COPY --from=builder /app/dist /usr/share/nginx/html
COPY nginx.conf /etc/nginx/conf.d/default.conf
EXPOSE 80
CMD [\"nginx\", \"-g\", \"daemon off;\"]
DFEOF"
      
      # Create Caddyfile for frontend HTTPS
      ssh $SSH_OPTS $HOST "cat > /root/app/Caddyfile << CADDYEOF
$FRONTEND_DOMAIN {
    root * /srv
    file_server
    try_files {path} /index.html
}
CADDYEOF"
      
      # Create docker-compose with Caddy for frontend
      ssh $SSH_OPTS $HOST "cat > /root/app/docker-compose.yml << 'DCEOF'
services:
  caddy:
    image: caddy:alpine
    container_name: caddy-frontend
    ports:
      - \"80:80\"
      - \"443:443\"
    volumes:
      - ./Caddyfile:/etc/caddy/Caddyfile
      - ./frontend-dist:/srv
      - caddy_data:/data
      - caddy_config:/config
    restart: unless-stopped

  builder:
    build:
      context: ./frontend
      dockerfile: Dockerfile.prod
    container_name: frontend-builder
    volumes:
      - ./frontend-dist:/output
    command: sh -c \"cp -r /usr/share/nginx/html/* /output/\"

volumes:
  caddy_data:
  caddy_config:
DCEOF"
      
      # Install docker compose, build and start
      ssh $SSH_OPTS $HOST "apt-get update && apt-get install -y docker-compose-plugin"
      ssh $SSH_OPTS $HOST "cd /root/app && mkdir -p frontend-dist && docker compose up builder --build"
      ssh $SSH_OPTS $HOST "cd /root/app && docker compose up caddy -d"
      
      echo "Frontend deployed with SSL!"
    EOT
  }
}

# ===================
# FIREWALL - BACKEND
# ===================
resource "digitalocean_firewall" "backend" {
  name        = "ai-voice-backend-firewall"
  droplet_ids = [digitalocean_droplet.backend.id]

  inbound_rule {
    protocol         = "tcp"
    port_range       = "22"
    source_addresses = ["0.0.0.0/0", "::/0"]
  }

  inbound_rule {
    protocol         = "tcp"
    port_range       = "80"
    source_addresses = ["0.0.0.0/0", "::/0"]
  }

  inbound_rule {
    protocol         = "tcp"
    port_range       = "443"
    source_addresses = ["0.0.0.0/0", "::/0"]
  }

  outbound_rule {
    protocol              = "tcp"
    port_range            = "1-65535"
    destination_addresses = ["0.0.0.0/0", "::/0"]
  }

  outbound_rule {
    protocol              = "udp"
    port_range            = "1-65535"
    destination_addresses = ["0.0.0.0/0", "::/0"]
  }

  outbound_rule {
    protocol              = "icmp"
    destination_addresses = ["0.0.0.0/0", "::/0"]
  }
}

# ===================
# FIREWALL - FRONTEND
# ===================
resource "digitalocean_firewall" "frontend" {
  name        = "ai-voice-frontend-firewall"
  droplet_ids = [digitalocean_droplet.frontend.id]

  inbound_rule {
    protocol         = "tcp"
    port_range       = "22"
    source_addresses = ["0.0.0.0/0", "::/0"]
  }

  inbound_rule {
    protocol         = "tcp"
    port_range       = "80"
    source_addresses = ["0.0.0.0/0", "::/0"]
  }

  inbound_rule {
    protocol         = "tcp"
    port_range       = "443"
    source_addresses = ["0.0.0.0/0", "::/0"]
  }

  outbound_rule {
    protocol              = "tcp"
    port_range            = "1-65535"
    destination_addresses = ["0.0.0.0/0", "::/0"]
  }

  outbound_rule {
    protocol              = "udp"
    port_range            = "1-65535"
    destination_addresses = ["0.0.0.0/0", "::/0"]
  }

  outbound_rule {
    protocol              = "icmp"
    destination_addresses = ["0.0.0.0/0", "::/0"]
  }
}
