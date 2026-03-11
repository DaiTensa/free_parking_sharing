variable "project_prefix" {
  description = "Préfixe pour nommer les ressources"
  type        = string
}

variable "location" {
  description = "Localisation Azure"
  type        = string
  default     = "northeurope"
}

variable "environment" {
  description = "Environnement (dev, staging, prod)"
  type        = string
  default     = "dev"
}

variable "created_by" {
  description = "Nom du créateur des ressources"
  type        = string
  default     = "Dai"
}

variable "alert_email" {
  description = "Email pour les alertes (laisser vide pour désactiver)"
  type        = string
  default     = ""
}

variable "dev_ip_address" {
  description = "Votre IP publique pour acces PostgreSQL en dev (obtenir via: curl ifconfig.me)"
  type        = string
  default     = ""
}

variable "storage_account_name" {
  description = "Nom unique du compte de stockage ADLS Gen2 (3-24 caractères, alphanumérique)"
  type        = string
}

variable "deploy_apps" {
  description = "Booleen pour deployer ou non les Container Apps (Phase 3)"
  type        = bool
  default     = false
}

