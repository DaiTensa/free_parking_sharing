output "key_vault_id" {
  description = "ID du Key Vault"
  value       = azurerm_key_vault.kv.id
}

output "key_vault_name" {
  description = "Nom du Key Vault"
  value       = azurerm_key_vault.kv.name
}

output "key_vault_uri" {
  description = "URI du Key Vault"
  value       = azurerm_key_vault.kv.vault_uri
}

output "managed_identity_id" {
  description = "ID de la Managed Identity"
  value       = azurerm_user_assigned_identity.app_identity.id
}

output "managed_identity_client_id" {
  description = "Client ID de la Managed Identity"
  value       = azurerm_user_assigned_identity.app_identity.client_id
}

output "managed_identity_principal_id" {
  description = "Principal ID de la Managed Identity"
  value       = azurerm_user_assigned_identity.app_identity.principal_id
}

output "db_password_secret_name" {
  description = "Nom du secret pour le password DB"
  value       = azurerm_key_vault_secret.db_password.name
}

output "nominatim_password_secret_name" {
  description = "Nom du secret pour le password Nominatim"
  value       = azurerm_key_vault_secret.nominatim_password.name
}

output "db_password" {
  description = "Password de la base de données (généré aléatoirement)"
  value       = random_password.db_password.result
  sensitive   = true
}

output "nominatim_password" {
  description = "Password PostgreSQL interne de Nominatim"
  value       = random_password.nominatim_password.result
  sensitive   = true
}

