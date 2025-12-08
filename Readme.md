# AI Voice Agent - Logistics Dispatch System

An AI-powered voice agent for logistics dispatch operations built with FastAPI, React, and Retell AI. The system enables automated voice calls to drivers with real-time conversation handling, status updates, and call analytics.

## Architecture

```
┌─────────────────────────────────────────────────────────────────────────────────┐
│                              PRODUCTION DEPLOYMENT                               │
│                                (DigitalOcean)                                    │
├─────────────────────────────────────────────────────────────────────────────────┤
│                                                                                  │
│  ┌─────────────────────────────┐       ┌─────────────────────────────────────┐  │
│  │     FRONTEND DROPLET        │       │        BACKEND DROPLET              │  │
│  │   (s-1vcpu-1gb ~$6/mo)      │       │      (s-1vcpu-2gb ~$12/mo)          │  │
│  │                             │       │                                     │  │
│  │  ┌───────────────────────┐  │       │  ┌─────────────────────────────┐   │  │
│  │  │    Caddy (SSL/TLS)    │  │       │  │      Caddy (SSL/TLS)        │   │  │
│  │  │   Auto Let's Encrypt  │  │       │  │     Auto Let's Encrypt      │   │  │
│  │  │   :80, :443 (HTTPS)   │  │       │  │     :80, :443 (HTTPS)       │   │  │
│  │  └───────────┬───────────┘  │       │  └──────────────┬──────────────┘   │  │
│  │              │              │       │                 │                   │  │
│  │  ┌───────────▼───────────┐  │       │  ┌──────────────▼──────────────┐   │  │
│  │  │   React SPA (Vite)    │  │ HTTPS │  │   FastAPI + Uvicorn         │   │  │
│  │  │   - Call Dashboard    │──┼───────┼──│   - REST API (/api/*)       │   │  │
│  │  │   - Agent Config      │  │       │  │   - WebSocket (/llm-ws/*)   │   │  │
│  │  │   - Call History      │  │       │  │   - Retell Integration      │   │  │
│  │  │   - Real-time Status  │  │       │  └──────────────┬──────────────┘   │  │
│  │  └───────────────────────┘  │       │                 │                   │  │
│  │                             │       │                 │                   │  │
│  └─────────────────────────────┘       └─────────────────┼───────────────────┘  │
│                                                          │                       │
└──────────────────────────────────────────────────────────┼───────────────────────┘
                                                           │
                    ┌──────────────────────────────────────┼──────────────────────┐
                    │              EXTERNAL SERVICES       │                      │
                    │                                      │                      │
                    │  ┌───────────────────┐    ┌──────────▼─────────┐           │
                    │  │    Retell AI      │    │     Supabase       │           │
                    │  │  - Voice SDK      │    │   - PostgreSQL     │           │
                    │  │  - TTS/STT        │◄───│   - Call Logs      │           │
                    │  │  - WebSocket      │    │   - Agent Configs  │           │
                    │  └─────────┬─────────┘    └────────────────────┘           │
                    │            │                                                │
                    │  ┌─────────▼─────────┐                                     │
                    │  │     OpenAI        │                                     │
                    │  │  - GPT-4 / GPT-4o │                                     │
                    │  │  - Streaming      │                                     │
                    │  │  - Tool Calling   │                                     │
                    │  └───────────────────┘                                     │
                    └─────────────────────────────────────────────────────────────┘
```

## Tech Stack

### Backend
- **FastAPI** - High-performance async Python web framework
- **Uvicorn** - ASGI server with WebSocket support
- **SQLAlchemy** - Async ORM for database operations
- **OpenAI SDK** - GPT-4 streaming with function calling
- **Retell SDK** - Voice AI integration
- **Pydantic** - Data validation and settings management

### Frontend
- **React 18** - UI framework with hooks
- **TypeScript** - Type-safe development
- **Vite** - Fast build tool and dev server
- **TailwindCSS** - Utility-first CSS
- **Lucide React** - Icon library
- **Retell Client SDK** - Browser-based voice calls

### Infrastructure
- **DigitalOcean Droplets** - Cloud VMs
- **Docker** - Containerization
- **Caddy** - Reverse proxy with automatic HTTPS
- **Terraform** - Infrastructure as Code
- **sslip.io** - Free wildcard DNS for SSL without custom domain

### External Services
- **Supabase** - PostgreSQL database (managed)
- **Retell AI** - Voice agent platform
- **OpenAI** - LLM for conversation handling

## Project Structure

```
.
├── backend/
│   ├── app/
│   │   ├── main.py              # FastAPI app entry point
│   │   ├── config.py            # Environment configuration
│   │   ├── database.py          # SQLAlchemy async setup
│   │   ├── models.py            # Database models
│   │   ├── retell_handler.py    # WebSocket & OpenAI streaming
│   │   └── routers/
│   │       ├── calls.py         # Call management endpoints
│   │       ├── config.py        # Agent config CRUD
│   │       └── webhook.py       # Retell webhooks
│   ├── Dockerfile
│   └── pyproject.toml
│
├── frontend/
│   ├── src/
│   │   ├── App.tsx              # Main app component
│   │   ├── api/
│   │   │   └── client.ts        # API client with types
│   │   └── components/
│   │       ├── CallDashboard.tsx    # Voice call interface
│   │       ├── AgentConfig.tsx      # Agent settings
│   │       └── CallHistory.tsx      # Call logs & analytics
│   ├── Dockerfile
│   ├── nginx.conf
│   └── package.json
│
├── terraform/
│   ├── main.tf                  # Infrastructure definition
│   ├── variables.tf             # Input variables
│   ├── outputs.tf               # Output values
│   └── terraform.tfvars         # Variable values (gitignored)
│
├── nginx/
│   └── nginx.conf               # Reverse proxy config
│
└── docker-compose.yml           # Local development setup
```

## Features

- **Web-based Voice Calls** - Make AI voice calls directly from the browser
- **Custom LLM Integration** - Uses your own OpenAI-powered conversation logic
- **Dynamic Variables** - Inject driver name, load ID, location into prompts
- **Real-time Transcription** - Live transcript during calls
- **Call Analytics** - Structured analysis of call outcomes
- **Agent Configuration** - Customize system prompts and voice
- **Call History** - Browse and review past calls
- **Tool Calling** - AI can update delivery status during calls

## Deployment

### Prerequisites
- DigitalOcean account with API token
- SSH key pair (`~/.ssh/id_ed25519`)
- Supabase project with database
- Retell AI account with agent
- OpenAI API key

### Deploy with Terraform

```bash
cd terraform

# Create terraform.tfvars
cat > terraform.tfvars << EOF
do_token         = "your-digitalocean-token"
supabase_db_url  = "postgresql://..."
retell_api_key   = "key_..."
retell_agent_id  = "agent_..."
openai_api_key   = "sk-..."
EOF

# Deploy
terraform init
terraform apply
```

### Configure Retell Agent

After deployment, update your Retell agent to use Custom LLM:

1. Go to **Retell Dashboard** → **Agents** → Select your agent
2. Change LLM type to **"Custom LLM"**
3. Set WebSocket URL: `wss://<backend-ip>.sslip.io/llm-websocket/{call_id}`
4. Save

### Access URLs

After deployment, Terraform outputs:
- **Frontend**: `https://<frontend-ip>.sslip.io`
- **Backend API**: `https://<backend-ip>.sslip.io`

## Local Development

```bash
# Backend
cd backend
python -m venv .venv
source .venv/bin/activate
pip install -e .
uvicorn app.main:app --reload

# Frontend
cd frontend
npm install
npm run dev
```

## Environment Variables

### Backend (.env)
```
SUPABASE_DB_URL=postgresql://...
RETELL_API_KEY=key_...
RETELL_AGENT_ID=agent_...
OPENAI_API_KEY=sk-...
```

### Frontend (.env)
```
VITE_API_URL=http://localhost:8000  # Empty in production (uses proxy)
```

---

## Challenges Faced

### 1. Docker Build Issues

**Problem**: `npm ci` failed because `package-lock.json` was missing from the repository.

**Solution**: Changed to `npm install` in the Dockerfile which generates the lock file during build.

---

### 2. PostgreSQL Driver Compilation

**Problem**: `psycopg2` failed to build in Docker due to missing `pg_config` and libpq development headers.

**Solution**: Switched to `psycopg2-binary` which includes pre-compiled binaries and doesn't require system dependencies.

---

### 3. Terraform SSH Key Path Expansion

**Problem**: Terraform's `file()` function doesn't expand `~` in paths, causing "file not found" errors for `~/.ssh/id_ed25519`.

**Solution**: Used `pathexpand()` function to expand the tilde to the full home directory path:
```hcl
file(pathexpand(var.ssh_private_key_path))
```

---

### 4. Terraform File Provisioner Failures

**Problem**: The `file` provisioner failed with "Not a directory" errors when copying directories, and SCP was unreliable over slow connections.

**Solution**: Replaced file provisioner with `null_resource` + `local-exec` using `rsync`:
```hcl
provisioner "local-exec" {
  command = "rsync -avz -e 'ssh -i key' ./src/ host:/dest/"
}
```

---

### 5. SSH Connection Refused During Provisioning

**Problem**: Terraform tried to SSH before the droplet's SSH daemon was ready, causing "Connection refused" errors.

**Solution**: Added retry loop with 30 attempts and 10-second delays:
```bash
for i in $(seq 1 30); do
  if ssh $OPTS $HOST "echo ready" 2>/dev/null; then
    break
  fi
  sleep 10
done
```

---

### 6. Docker Compose Not Installed

**Problem**: DigitalOcean's Docker image doesn't include `docker-compose` (v1), only Docker.

**Solution**: Install `docker-compose-plugin` and use `docker compose` (v2 syntax):
```bash
apt-get install -y docker-compose-plugin
docker compose up -d
```

---

### 7. Frontend API URL Not Set at Build Time

**Problem**: Setting `ENV VITE_API_URL=""` in Dockerfile didn't work - Vite requires environment variables at build time, not runtime.

**Solution**: Set the variable inline with the build command:
```dockerfile
RUN VITE_API_URL="" npm run build
```

---

### 8. Nginx 502 Bad Gateway After Redeployment

**Problem**: After rebuilding frontend container, nginx returned 502 because the old nginx container had stale DNS cache for the upstream.

**Solution**: Restart nginx after container rebuilds:
```bash
docker compose restart nginx
```

---

### 9. WebSocket Requires WSS (Secure Connection)

**Problem**: Voice calls started but immediately ended - Retell SDK requires secure WebSocket (WSS), and browsers block mixed content (HTTP page → WS connection).

**Solution**: Added Caddy as reverse proxy with automatic Let's Encrypt SSL:
```
domain.sslip.io {
    reverse_proxy backend:8000
}
```

---

### 10. sslip.io for SSL Without Custom Domain

**Problem**: Let's Encrypt requires a domain name, but we didn't have one configured.

**Solution**: Used `sslip.io` - a free service that provides wildcard DNS based on IP:
- `137.184.28.181.sslip.io` → resolves to `137.184.28.181`
- Caddy auto-provisions SSL for this domain

---

### 11. Retell Custom LLM Configuration

**Problem**: Calls were registered but ended immediately without conversation - the Retell agent was using Retell's default LLM instead of our custom backend.

**Solution**: Updated Retell agent configuration in dashboard:
1. Changed LLM type from "Retell LLM" to "Custom LLM"
2. Set WebSocket URL to `wss://<backend-ip>.sslip.io/llm-websocket/{call_id}`

---

### 12. TypeScript Strict Typing

**Problem**: Frontend had `any`, `unknown`, and implicit types causing type errors and poor developer experience.

**Solution**: Defined explicit interfaces for all API responses:
```typescript
interface StructuredAnalysis {
  summary: string;
  outcome: string;
  driver_mood: string;
  // ... all fields explicitly typed
}
```

---

## Cost Estimate

| Resource | Specification | Monthly Cost |
|----------|---------------|--------------|
| Backend Droplet | s-1vcpu-2gb | $12 |
| Frontend Droplet | s-1vcpu-1gb | $6 |
| **Total** | | **~$18/month** |

*External services (Supabase, Retell, OpenAI) billed separately based on usage.*

## License

MIT