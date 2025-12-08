output "frontend_ip" {
  description = "Public IP address of the frontend droplet"
  value       = digitalocean_droplet.frontend.ipv4_address
}

output "backend_ip" {
  description = "Public IP address of the backend droplet"
  value       = digitalocean_droplet.backend.ipv4_address
}

output "frontend_url" {
  description = "HTTPS URL to access the frontend"
  value       = "https://${digitalocean_droplet.frontend.ipv4_address}.sslip.io"
}

output "backend_url" {
  description = "HTTPS URL to access the backend API"
  value       = "https://${digitalocean_droplet.backend.ipv4_address}.sslip.io"
}

output "ssh_frontend" {
  description = "SSH command to connect to frontend"
  value       = "ssh root@${digitalocean_droplet.frontend.ipv4_address}"
}

output "ssh_backend" {
  description = "SSH command to connect to backend"
  value       = "ssh root@${digitalocean_droplet.backend.ipv4_address}"
}
