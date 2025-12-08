# Terraform Deployment for AI Voice Agent

Deploy the full-stack AI Voice Agent application to DigitalOcean.

## Prerequisites

1. [Terraform](https://terraform.io/downloads) installed (v1.0+)
2. [DigitalOcean account](https://cloud.digitalocean.com/)
3. DigitalOcean API token
4. SSH key pair (`~/.ssh/id_rsa` and `~/.ssh/id_rsa.pub`)

## Quick Start

```bash
cd terraform

# 1. Copy and edit the variables file
cp terraform.tfvars.example terraform.tfvars
# Edit terraform.tfvars with your values

# 2. Initialize Terraform
terraform init

# 3. Preview changes
terraform plan

# 4. Deploy
terraform apply

# 5. Get the app URL
terraform output app_url
```

## Resources Created

- **Droplet**: Ubuntu 20.04 with Docker ($12/month default)
- **Firewall**: Allows HTTP (80), HTTPS (443), SSH (22)
- **SSH Key**: Your public key added to the droplet

## Accessing the Application

After deployment:
```bash
# Get the IP address
terraform output droplet_ip

# Access the app
open $(terraform output -raw app_url)

# SSH into the server
$(terraform output -raw ssh_command)
```

## Managing the Deployment

```bash
# View logs on the server
ssh root@<IP> "cd /root/app && docker-compose logs -f"

# Restart containers
ssh root@<IP> "cd /root/app && docker-compose restart"

# Update deployment
terraform apply

# Destroy everything
terraform destroy
```

## Cost Estimate

| Resource | Size | Monthly Cost |
|----------|------|--------------|
| Droplet | s-1vcpu-2gb | $12 |
| Firewall | - | Free |
| **Total** | | **~$12/month** |

## Adding a Domain (Optional)

1. Uncomment the domain resources in `main.tf`
2. Set `domain_name` in `terraform.tfvars`
3. Run `terraform apply`
4. Point your domain's nameservers to DigitalOcean

## Troubleshooting

**SSH connection refused:**
```bash
# Wait a few minutes for droplet to fully boot
# Check firewall rules in DigitalOcean console
```

**Containers not starting:**
```bash
ssh root@<IP>
cd /root/app
docker-compose logs
```

**API errors:**
```bash
# Check environment variables
ssh root@<IP> "cat /root/app/.env"
```
