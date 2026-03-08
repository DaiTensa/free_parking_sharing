variable "name" {
  description = "Nom du Resource Group"
  type        = string
}

variable "location" {
  description = "Localisation Azure (ex: francecentral)"
  type        = string
}

variable "environment" {
  description = "Environnement (dev, staging, prod)"
  type        = string
  validation {
    condition     = contains(["dev", "staging", "prod"], var.environment)
    error_message = "Environment doit être dev, staging ou prod"
  }
}

variable "additional_tags" {
  description = "Tags additionnels pour le Resource Group"
  type        = map(string)
  default     = {}
}

variable "created_by" {
  description = "Nom du créateur des ressources"
  type        = string
  default     = ""
}
