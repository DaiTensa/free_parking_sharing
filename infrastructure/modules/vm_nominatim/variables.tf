variable "resource_group_name" {
  description = "Nom du Resource Group"
  type        = string
}

variable "location" {
  description = "Localisation Azure"
  type        = string
}

variable "env_prefix" {
  description = "Préfixe de l'environnement"
  type        = string
}

variable "subnet_id" {
  description = "ID du subnet Nominatim"
  type        = string
}

variable "public_ip_id" {
  description = "ID de l'IP publique"
  type        = string
}

variable "admin_username" {
  description = "Nom d'utilisateur administrateur"
  type        = string
  default     = "adminuser"
}

variable "admin_ssh_public_key" {
  description = "Clé publique SSH pour l'accès administrateur"
  type        = string
}

variable "nominatim_password" {
  description = "Mot de passe PostgreSQL pour Nominatim"
  type        = string
  sensitive   = true
}

variable "storage_account_name" {
  description = "Nom du Storage Account (Data Lake Bronze)"
  type        = string
}

variable "storage_account_key" {
  description = "Clé d'accès au Storage Account"
  type        = string
  sensitive   = true
}
