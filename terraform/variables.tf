# DigitalOcean Configuration
variable "do_token" {
  description = "DigitalOcean API token"
  type        = string
  sensitive   = true
}

variable "region" {
  description = "DigitalOcean region"
  type        = string
  default     = "nyc1"
}

variable "droplet_size" {
  description = "Droplet size (see: https://slugs.do-api.dev/)"
  type        = string
  default     = "s-1vcpu-2gb"  # $12/month - good for testing
}

# SSH Configuration
variable "ssh_public_key_path" {
  description = "Path to SSH public key"
  type        = string
  default     = "~/.ssh/id_ed25519.pub"
}

variable "ssh_private_key_path" {
  description = "Path to SSH private key"
  type        = string
  default     = "~/.ssh/id_ed25519"
}

# Application Secrets
variable "supabase_db_url" {
  description = "Supabase PostgreSQL connection URL"
  type        = string
  sensitive   = true
}

variable "retell_api_key" {
  description = "Retell AI API key"
  type        = string
  sensitive   = true
}

variable "retell_agent_id" {
  description = "Retell Agent ID"
  type        = string
  sensitive   = true
}

variable "openai_api_key" {
  description = "OpenAI API key"
  type        = string
  sensitive   = true
}

# Optional: Domain
variable "domain_name" {
  description = "Domain name for the application (optional)"
  type        = string
  default     = ""
}
