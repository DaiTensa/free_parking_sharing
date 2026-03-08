output "vnet_id" {
  description = "ID du Virtual Network"
  value       = azurerm_virtual_network.vnet.id
}

output "vnet_name" {
  description = "Nom du Virtual Network"
  value       = azurerm_virtual_network.vnet.name
}

output "subnet_ids" {
  description = "IDs des subnets (map)"
  value       = { for k, v in azurerm_subnet.subnets : k => v.id }
}

output "nominatim_public_ip_id" {
  description = "ID de l'IP publique Nominatim"
  value       = azurerm_public_ip.nominatim_ip.id
}

output "nominatim_public_ip_address" {
  description = "Adresse IP publique de Nominatim"
  value       = azurerm_public_ip.nominatim_ip.ip_address
}

output "nominatim_nsg_id" {
  description = "ID du Network Security Group Nominatim"
  value       = azurerm_network_security_group.nominatim_nsg.id
}
