output "server_id" {
  description = "ID du serveur PostgreSQL"
  value       = azurerm_postgresql_flexible_server.db.id
}

output "server_name" {
  description = "Nom du serveur PostgreSQL"
  value       = azurerm_postgresql_flexible_server.db.name
}

output "server_fqdn" {
  description = "FQDN du serveur PostgreSQL"
  value       = azurerm_postgresql_flexible_server.db.fqdn
}

output "database_name" {
  description = "Nom de la base de données"
  value       = azurerm_postgresql_flexible_server_database.parking.name
}

output "administrator_login" {
  description = "Login administrateur"
  value       = azurerm_postgresql_flexible_server.db.administrator_login
}

output "connection_string" {
  description = "Chaîne de connexion PostgreSQL (sans password)"
  value       = "postgresql://${var.administrator_login}@${azurerm_postgresql_flexible_server.db.fqdn}:5432/${var.database_name}?sslmode=require"
  sensitive   = true
}