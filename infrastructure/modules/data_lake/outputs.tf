output "storage_account_id" {
  description = "ID du Storage Account"
  value       = azurerm_storage_account.datalake.id
}

output "storage_account_name" {
  description = "Nom du Storage Account"
  value       = azurerm_storage_account.datalake.name
}

output "primary_blob_endpoint" {
  description = "Endpoint blob primaire"
  value       = azurerm_storage_account.datalake.primary_blob_endpoint
}

output "primary_dfs_endpoint" {
  description = "Endpoint DFS primaire (ADLS Gen2)"
  value       = azurerm_storage_account.datalake.primary_dfs_endpoint
}

output "container_names" {
  description = "Noms des conteneurs créés"
  value       = [for c in azurerm_storage_data_lake_gen2_filesystem.containers : c.name]
}

output "storage_account_key" {
  description = "Clé du Storage Account (sensible)"
  value       = azurerm_storage_account.datalake.primary_access_key
  sensitive   = true
}
