# Container Registry (ACR)
resource "azurerm_container_registry" "acr" {
  name                = var.container_registry_name
  resource_group_name = var.resource_group_name
  location            = var.location
  sku                 = var.acr_sku
  admin_enabled       = true # Permet auth avec username/password

  tags = {
    Environment = var.environment
    ManagedBy   = "Terraform"
    CreatedBy   = var.created_by
  }
}

# Container App Environment
resource "azurerm_container_app_environment" "env" {
  name                       = var.container_app_env_name
  resource_group_name        = var.resource_group_name
  location                   = var.location
  log_analytics_workspace_id = var.log_analytics_workspace_id

  # Intégration VNet (optionnel, commenté pour dev)
  # infrastructure_subnet_id = var.subnet_id

  tags = {
    Environment = var.environment
    ManagedBy   = "Terraform"
    CreatedBy   = var.created_by
  }
}
# Lien Azure File Share optionnel desactive
# (PostgreSQL dans Nominatim ne supporte pas SMB/Azure Files, Operation not permitted sur initdb)

# Container App - Backend API (optionnel)
resource "azurerm_container_app" "backend" {
  count                        = var.deploy_backend_app ? 1 : 0
  name                         = "backend-api"
  container_app_environment_id = azurerm_container_app_environment.env.id
  resource_group_name          = var.resource_group_name
  revision_mode                = "Single"

  identity {
    type         = "UserAssigned"
    identity_ids = [var.managed_identity_id]
  }

  registry {
    server               = azurerm_container_registry.acr.login_server
    username             = azurerm_container_registry.acr.admin_username
    password_secret_name = "acr-password"
  }

  secret {
    name  = "acr-password"
    value = azurerm_container_registry.acr.admin_password
  }

  secret {
    name  = "database-connection-string"
    value = "postgresql+asyncpg://pgadmin:${var.database_password}@${var.database_fqdn}:5432/${var.database_name}?ssl=require"
  }

  secret {
    name  = "jwt-secret-key"
    value = var.jwt_secret_key
  }

  template {
    container {
      name   = "backend"
      image  = var.backend_image != "" ? var.backend_image : "${azurerm_container_registry.acr.login_server}/backend:latest"
      cpu    = 0.25
      memory = "0.5Gi"

      env {
        name        = "DATABASE_URL"
        secret_name = "database-connection-string"
      }

      env {
        name        = "SECRET_KEY"
        secret_name = "jwt-secret-key"
      }

      env {
        name  = "KEY_VAULT_URI"
        value = var.key_vault_uri
      }

      env {
        name  = "ENVIRONMENT"
        value = var.environment
      }

      env {
        name  = "AZURE_CLIENT_ID"
        value = var.managed_identity_id
      }
    }

    min_replicas = 0 # Scale to zero pour dev
    max_replicas = 3
  }

  ingress {
    external_enabled = true
    target_port      = 8000
    traffic_weight {
      latest_revision = true
      percentage      = 100
    }
  }

  tags = {
    Environment = var.environment
    ManagedBy   = "Terraform"
    CreatedBy   = var.created_by
  }
}

# Diagnostic Settings pour Container Registry
resource "azurerm_monitor_diagnostic_setting" "acr" {
  name                       = "${var.container_registry_name}-diagnostics"
  target_resource_id         = azurerm_container_registry.acr.id
  log_analytics_workspace_id = var.log_analytics_workspace_id

  enabled_log {
    category_group = "allLogs"
  }

  metric {
    category = "AllMetrics"
    enabled  = true
  }
}

# Container App - Frontend Streamlit
resource "azurerm_container_app" "frontend" {
  count                        = var.deploy_streamlit ? 1 : 0
  name                         = "frontend-streamlit"
  container_app_environment_id = azurerm_container_app_environment.env.id
  resource_group_name          = var.resource_group_name
  revision_mode                = "Single"

  identity {
    type         = "UserAssigned"
    identity_ids = [var.managed_identity_id]
  }

  registry {
    server               = azurerm_container_registry.acr.login_server
    username             = azurerm_container_registry.acr.admin_username
    password_secret_name = "acr-password"
  }

  secret {
    name  = "acr-password"
    value = azurerm_container_registry.acr.admin_password
  }

  template {
    container {
      name   = "frontend"
      image  = "${azurerm_container_registry.acr.login_server}/frontend:latest"
      cpu    = 0.25
      memory = "0.5Gi"

      env {
        name = "BACKEND_URL"
        # IMPORTANT : utiliser fqdn (URL stable) et NON latest_revision_fqdn (URL de révision)
        # latest_revision_fqdn change à chaque nouvelle révision → casse le frontend si le backend est mis à jour
        # fqdn est l'URL stable du Container App, indépendante des révisions
        value = var.deploy_backend_app ? "https://${azurerm_container_app.backend[0].ingress[0].fqdn}" : var.backend_url
      }

      env {
        name  = "NOMINATIM_URL"
        value = var.nominatim_url
      }

      env {
        name  = "ENVIRONMENT"
        value = var.environment
      }
    }

    min_replicas = 0
    max_replicas = 3
  }

  ingress {
    external_enabled = true
    target_port      = 8501
    traffic_weight {
      latest_revision = true
      percentage      = 100
    }
  }

  tags = {
    Environment = var.environment
    ManagedBy   = "Terraform"
    CreatedBy   = var.created_by
  }
}
