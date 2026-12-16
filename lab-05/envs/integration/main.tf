terraform {
  required_version = ">= 1.9.0"
  required_providers {
    docker = {
      source  = "kreuzwerker/docker"
      version = "~> 3.0"
    }
    random = {
      source  = "hashicorp/random"
      version = "~> 3.6"
    }
  }
  backend "http" {
    lock_method    = "POST"
    unlock_method  = "DELETE"
    retry_wait_min = 5
  }
}

provider "docker" {
  host = var.docker_host
}

module "stack" {
  source       = "../../modules/stack"
  env          = "integration"
  image        = var.image
  db_password  = var.db_password
  app_secret   = var.app_secret
  cat_greeting = var.cat_greeting
  log_level    = "debug"
}

output "config_fingerprint" {
  value = module.stack.config_fingerprint
}

output "copies" {
  value = module.stack.copies
}
