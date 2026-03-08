# Storage Account ADLS Gen2
resource "azurerm_storage_account" "datalake" {
  name                     = var.storage_account_name
  resource_group_name      = var.resource_group_name
  location                 = var.location
  account_tier             = var.account_tier
  account_replication_type = var.replication_type
  account_kind             = "StorageV2"
  is_hns_enabled           = true # Hierarchical Namespace pour ADLS Gen2

  # Securite
  allow_nested_items_to_be_public = false
  min_tls_version                 = "TLS1_2"

  # Soft delete reduit pour ne pas bloquer terraform destroy
  blob_properties {
    delete_retention_policy {
      days = 1
    }
    container_delete_retention_policy {
      days = 1
    }
  }

  tags = {
    Environment = var.environment
    ManagedBy   = "Terraform"
    CreatedBy   = var.created_by
  }
}

# Conteneurs pour architecture Medallion
resource "azurerm_storage_data_lake_gen2_filesystem" "containers" {
  for_each           = toset(var.containers)
  name               = each.value
  storage_account_id = azurerm_storage_account.datalake.id
}

# Structure de dossiers pour fichiers PBF dans Bronze
resource "azurerm_storage_data_lake_gen2_path" "pbf_structure" {
  for_each = toset([
    "pbf",
    "pbf/current",
    "pbf/archive",
    "pbf/metadatas"
  ])

  path               = each.value
  filesystem_name    = "bronze"
  storage_account_id = azurerm_storage_account.datalake.id
  resource           = "directory"

  depends_on = [azurerm_storage_data_lake_gen2_filesystem.containers]
}


# RBAC: Storage Blob Data Contributor pour Managed Identity
resource "azurerm_role_assignment" "datalake_contributor" {
  count                = var.enable_rbac ? 1 : 0
  scope                = azurerm_storage_account.datalake.id
  role_definition_name = "Storage Blob Data Contributor"
  principal_id         = var.managed_identity_principal_id
}

# Diagnostic Settings pour Log Analytics (Blob Service)
resource "azurerm_monitor_diagnostic_setting" "datalake_blob" {
  name                       = "${var.storage_account_name}-blob-diagnostics"
  target_resource_id         = "${azurerm_storage_account.datalake.id}/blobServices/default/"
  log_analytics_workspace_id = var.log_analytics_workspace_id

  enabled_log {
    category_group = "allLogs"
  }

  metric {
    category = "Transaction"
    enabled  = true
  }
}
