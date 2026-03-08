variable "resource_group_name" {
  description = "Nom du Resource Group"
  type        = string
}

variable "location" {
  description = "Localisation Azure"
  type        = string
}

variable "log_analytics_name" {
  description = "Nom du Log Analytics Workspace"
  type        = string
}

variable "retention_in_days" {
  description = "Durée de rétention des logs (jours)"
  type        = number
  default     = 30
  validation {
    condition     = contains([30, 60, 90, 120, 180, 270, 365, 550, 730], var.retention_in_days)
    error_message = "Retention doit être 30, 60, 90, 120, 180, 270, 365, 550 ou 730 jours"
  }
}

variable "environment" {
  description = "Environnement (dev, staging, prod)"
  type        = string
}

variable "created_by" {
  description = "Nom du créateur des ressources"
  type        = string
  default     = ""
}

variable "alert_email" {
  description = "Email pour les alertes"
  type        = string
  default     = ""
}

variable "nominatim_vm_id" {
  description = "ID de la VM Nominatim (pour les alertes CPU et disponibilite)"
  type        = string
  default     = ""
}

variable "subscription_id" {
  description = "ID de la subscription Azure (pour l'alerte budget)"
  type        = string
  default     = ""
}
