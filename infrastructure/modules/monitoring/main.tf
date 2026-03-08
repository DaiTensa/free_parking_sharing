# Log Analytics Workspace
resource "azurerm_log_analytics_workspace" "logs" {
  name                = var.log_analytics_name
  location            = var.location
  resource_group_name = var.resource_group_name
  sku                 = "PerGB2018"
  retention_in_days   = var.retention_in_days
  tags = {
    Environment = var.environment
    ManagedBy   = "Terraform"
    CreatedBy   = var.created_by
  }
}

# Action Group pour les notifications
resource "azurerm_monitor_action_group" "main" {
  count               = var.alert_email != "" ? 1 : 0
  name                = "${var.environment}-alert-action-group"
  resource_group_name = var.resource_group_name
  short_name          = "${substr(var.environment, 0, 12)}-alert"
  email_receiver {
    name          = "Admin Email"
    email_address = var.alert_email
  }
  tags = {
    Environment = var.environment
    ManagedBy   = "Terraform"
    CreatedBy   = var.created_by
  }
}

# Alerte 1 : CPU VM Nominatim > 85% pendant 10 min
# Utile pour suivre les imports PBF et detecter une surcharge
resource "azurerm_monitor_metric_alert" "nominatim_cpu" {
  count               = var.alert_email != "" ? 1 : 0
  name                = "${var.environment}-nominatim-cpu-alert"
  resource_group_name = var.resource_group_name
  scopes              = [var.nominatim_vm_id]
  description         = "CPU VM Nominatim > 85% : import PBF en cours ou VM en surcharge."
  severity            = 2
  frequency           = "PT5M"
  window_size         = "PT15M"

  criteria {
    metric_namespace = "Microsoft.Compute/virtualMachines"
    metric_name      = "Percentage CPU"
    aggregation      = "Average"
    operator         = "GreaterThan"
    threshold        = 85
  }

  action {
    action_group_id = azurerm_monitor_action_group.main[0].id
  }

  tags = {
    Environment = var.environment
    ManagedBy   = "Terraform"
  }
}

# Alerte 2 : VM Nominatim indisponible (crash ou deallocation involontaire)
resource "azurerm_monitor_metric_alert" "nominatim_down" {
  count               = var.alert_email != "" ? 1 : 0
  name                = "${var.environment}-nominatim-down-alert"
  resource_group_name = var.resource_group_name
  scopes              = [var.nominatim_vm_id]
  description         = "VM Nominatim indisponible : VM arretee, crash ou deallocation."
  severity            = 1
  frequency           = "PT1M"
  window_size         = "PT5M"

  criteria {
    metric_namespace = "Microsoft.Compute/virtualMachines"
    metric_name      = "VmAvailabilityMetric"
    aggregation      = "Average"
    operator         = "LessThan"
    threshold        = 1
  }

  action {
    action_group_id = azurerm_monitor_action_group.main[0].id
  }

  tags = {
    Environment = var.environment
    ManagedBy   = "Terraform"
  }
}

# Alerte 3 : Budget Azure > 80% du credit Student
# Protection contre le depassement involontaire du credit
resource "azurerm_consumption_budget_subscription" "student_budget" {
  count           = var.alert_email != "" && var.subscription_id != "" ? 1 : 0
  name            = "${var.environment}-student-budget"
  subscription_id = "/subscriptions/${var.subscription_id}"

  amount     = 100 # Credit Azure for Students en USD
  time_grain = "Monthly"

  time_period {
    start_date = "2026-03-01T00:00:00Z"
    end_date   = "2026-12-31T00:00:00Z"
  }

  notification {
    enabled        = true
    threshold      = 80
    operator       = "GreaterThan"
    threshold_type = "Actual"
    contact_emails = [var.alert_email]
  }

  notification {
    enabled        = true
    threshold      = 95
    operator       = "GreaterThan"
    threshold_type = "Actual"
    contact_emails = [var.alert_email]
  }
}