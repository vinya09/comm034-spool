terraform {
  required_version = ">= 1.9, < 2.0"
  required_providers {
    azurerm = {
      source  = "hashicorp/azurerm"
      version = "~> 4.45"
    }
    random = {
      source  = "hashicorp/random"
      version = "~> 3.7"
    }
  }
}
provider "azurerm" {
  features {}
  subscription_id                 = var.subscription
  tenant_id                       = var.tenant
  resource_provider_registrations = "none"
}
