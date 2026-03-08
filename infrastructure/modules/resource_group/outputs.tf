output "id" {
  description = "ID du Resource Group"
  value       = azurerm_resource_group.rg.id
}

output "name" {
  description = "Nom du Resource Group"
  value       = azurerm_resource_group.rg.name
}

output "location" {
  description = "Localisation du Resource Group"
  value       = azurerm_resource_group.rg.location
}