output "log_analytics_workspace_id" {
  description = "ID du Log Analytics Workspace"
  value       = azurerm_log_analytics_workspace.logs.id
}

output "log_analytics_workspace_name" {
  description = "Nom du Log Analytics Workspace"
  value       = azurerm_log_analytics_workspace.logs.name
}

output "log_analytics_primary_key" {
  description = "Clé primaire du workspace (sensible)"
  value       = azurerm_log_analytics_workspace.logs.primary_shared_key
  sensitive   = true
}

output "action_group_id" {
  description = "ID de l'Action Group"
  value       = length(azurerm_monitor_action_group.main) > 0 ? azurerm_monitor_action_group.main[0].id : null
}