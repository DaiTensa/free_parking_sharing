output "data_engineers_group_id" {
  description = "Object ID du groupe data-engineers"
  value       = azuread_group.data_engineers.object_id
}

output "developers_group_id" {
  description = "Object ID du groupe developers"
  value       = azuread_group.developers.object_id
}

output "readers_group_id" {
  description = "Object ID du groupe readers"
  value       = azuread_group.readers.object_id
}
