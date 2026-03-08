# PostgreSQL Flexible Server
resource "azurerm_postgresql_flexible_server" "db" {
  name                = var.server_name
  resource_group_name = var.resource_group_name
  location            = var.location
  version             = "14"

  administrator_login    = var.administrator_login
  administrator_password = var.administrator_password

  sku_name   = var.sku_name
  storage_mb = var.storage_mb

  backup_retention_days        = var.backup_retention_days
  geo_redundant_backup_enabled = false

  # High availability désactivée pour dev (coût)
  # high_availability {
  #   mode = "ZoneRedundant"
  # }

  # Ignorer les changements de zone (Azure assigne automatiquement)
  lifecycle {
    ignore_changes = [zone]
  }

  tags = {
    Environment = var.environment
    ManagedBy   = "Terraform"
    CreatedBy   = var.created_by
  }
}

# Database PostgreSQL
resource "azurerm_postgresql_flexible_server_database" "parking" {
  name      = var.database_name
  server_id = azurerm_postgresql_flexible_server.db.id
  collation = "en_US.utf8"
  charset   = "UTF8"
}

# Firewall: Autoriser les services Azure
resource "azurerm_postgresql_flexible_server_firewall_rule" "allow_azure_services" {
  name             = "AllowAzureServices"
  server_id        = azurerm_postgresql_flexible_server.db.id
  start_ip_address = "0.0.0.0"
  end_ip_address   = "0.0.0.0"
}

# Firewall: Autoriser IP de développement (optionnel, seulement si spécifié)
resource "azurerm_postgresql_flexible_server_firewall_rule" "allow_dev_ip" {
  count            = var.allow_dev_ip != "" ? 1 : 0
  name             = "AllowDevIP"
  server_id        = azurerm_postgresql_flexible_server.db.id
  start_ip_address = var.allow_dev_ip
  end_ip_address   = var.allow_dev_ip
}

# Configuration PostgreSQL
resource "azurerm_postgresql_flexible_server_configuration" "log_checkpoints" {
  name      = "log_checkpoints"
  server_id = azurerm_postgresql_flexible_server.db.id
  value     = "on"
}

resource "azurerm_postgresql_flexible_server_configuration" "log_connections" {
  name      = "log_connections"
  server_id = azurerm_postgresql_flexible_server.db.id
  value     = "on"
}

resource "azurerm_postgresql_flexible_server_configuration" "log_disconnections" {
  name      = "log_disconnections"
  server_id = azurerm_postgresql_flexible_server.db.id
  value     = "on"
}

# Diagnostic Settings pour Log Analytics
resource "azurerm_monitor_diagnostic_setting" "db" {
  name                       = "${var.server_name}-diagnostics"
  target_resource_id         = azurerm_postgresql_flexible_server.db.id
  log_analytics_workspace_id = var.log_analytics_workspace_id

  enabled_log {
    category = "PostgreSQLLogs"
  }

  metric {
    category = "AllMetrics"
    enabled  = true
  }
}
