variable "resource_group_name" {
  description = "Nom du Resource Group"
  type        = string
}

variable "location" {
  description = "Localisation Azure"
  type        = string
}

variable "vnet_name" {
  description = "Nom du Virtual Network"
  type        = string
}

variable "vnet_address_space" {
  description = "Espace d'adressage du VNet"
  type        = list(string)
  default     = ["10.0.0.0/16"]
}

variable "subnets" {
  description = "Configuration des subnets"
  type = map(object({
    address_prefixes = list(string)
  }))
  default = {
    apps = {
      address_prefixes = ["10.0.1.0/24"]
    }
    nominatim = {
      address_prefixes = ["10.0.2.0/24"]
    }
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
