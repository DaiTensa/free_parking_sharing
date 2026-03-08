output "vm_id" {
  description = "ID de la Machine Virtuelle Nominatim"
  value       = azurerm_linux_virtual_machine.vm.id
}

output "vm_name" {
  description = "Nom de la Machine Virtuelle Nominatim"
  value       = azurerm_linux_virtual_machine.vm.name
}
