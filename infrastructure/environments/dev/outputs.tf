output "resource_group_id" {
  description = "ID du Resource Group"
  value       = module.resource_group.id
}

output "resource_group_name" {
  description = "Nom du Resource Group"
  value       = module.resource_group.name
}

output "resource_group_location" {
  description = "Localisation du Resource Group"
  value       = module.resource_group.location
}

# Networking outputs
output "vnet_id" {
  description = "ID du Virtual Network"
  value       = module.networking.vnet_id
}

output "vnet_name" {
  description = "Nom du Virtual Network"
  value       = module.networking.vnet_name
}

output "subnet_ids" {
  description = "IDs des subnets"
  value       = module.networking.subnet_ids
}

output "nominatim_public_ip" {
  description = "Adresse IP publique de Nominatim"
  value       = module.networking.nominatim_public_ip_address
}

output "nominatim_vm_name" {
  description = "Nom de la VM Nominatim (pour az vm run-command depuis Airflow)"
  value       = module.vm_nominatim.vm_name
}

# Monitoring outputs
output "log_analytics_workspace_id" {
  description = "ID du Log Analytics Workspace"
  value       = module.monitoring.log_analytics_workspace_id
}

output "log_analytics_workspace_name" {
  description = "Nom du Log Analytics Workspace"
  value       = module.monitoring.log_analytics_workspace_name
}

# Key Vault outputs
output "key_vault_name" {
  description = "Nom du Key Vault"
  value       = module.key_vault.key_vault_name
}

output "key_vault_uri" {
  description = "URI du Key Vault"
  value       = module.key_vault.key_vault_uri
}

output "managed_identity_client_id" {
  description = "Client ID de la Managed Identity"
  value       = module.key_vault.managed_identity_client_id
}

# Database outputs
output "database_server_fqdn" {
  description = "FQDN du serveur PostgreSQL"
  value       = module.database.server_fqdn
}

output "database_name" {
  description = "Nom de la base de données"
  value       = module.database.database_name
}

# Data Lake outputs
output "data_lake_name" {
  description = "Nom du Storage Account Data Lake"
  value       = module.data_lake.storage_account_name
}

output "data_lake_dfs_endpoint" {
  description = "Endpoint DFS du Data Lake (ADLS Gen2)"
  value       = module.data_lake.primary_dfs_endpoint
}

output "data_lake_containers" {
  description = "Liste des conteneurs Data Lake"
  value       = module.data_lake.container_names
}

# Compute outputs
output "container_registry_login_server" {
  description = "Login server du Container Registry"
  value       = module.compute.container_registry_login_server
}

output "container_app_environment_name" {
  description = "Nom du Container App Environment"
  value       = module.compute.container_app_environment_name
}

output "backend_url" {
  description = "URL publique du backend FastAPI"
  value       = module.compute.backend_app_url
}

output "nominatim_url" {
  description = "URL publique du service Nominatim"
  value       = "http://${module.networking.nominatim_public_ip_address}:8080"
}

output "frontend_url" {
  description = "URL publique du frontend Streamlit"
  value       = module.compute.frontend_url
}
