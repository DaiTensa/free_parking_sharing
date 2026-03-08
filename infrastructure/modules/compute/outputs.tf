output "container_registry_id" {
  description = "ID du Container Registry"
  value       = azurerm_container_registry.acr.id
}

output "container_registry_name" {
  description = "Nom du Container Registry"
  value       = azurerm_container_registry.acr.name
}

output "container_registry_login_server" {
  description = "Login server du Container Registry"
  value       = azurerm_container_registry.acr.login_server
}

output "container_registry_admin_username" {
  description = "Username admin du Container Registry"
  value       = azurerm_container_registry.acr.admin_username
  sensitive   = true
}

output "container_registry_admin_password" {
  description = "Password admin du Container Registry"
  value       = azurerm_container_registry.acr.admin_password
  sensitive   = true
}

output "container_app_environment_id" {
  description = "ID du Container App Environment"
  value       = azurerm_container_app_environment.env.id
}

output "container_app_environment_name" {
  description = "Nom du Container App Environment"
  value       = azurerm_container_app_environment.env.name
}

output "backend_app_url" {
  description = "URL de l'application backend (si déployée)"
  value       = var.deploy_backend_app ? azurerm_container_app.backend[0].latest_revision_fqdn : null
}

output "frontend_url" {
  description = "URL du frontend Streamlit (si deploye)"
  value       = var.deploy_streamlit ? azurerm_container_app.frontend[0].latest_revision_fqdn : null
}
