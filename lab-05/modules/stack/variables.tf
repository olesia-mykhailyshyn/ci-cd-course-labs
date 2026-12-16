variable "env" {
  type = string
}

variable "image" {
  type = string
  validation {
    condition     = can(regex("@sha256:[0-9a-f]{64}$", var.image))
    error_message = "Pass the image by digest (name@sha256:...). A tag can be moved after integration tested it."
  }
}

variable "replicas" {
  type    = number
  default = 2
  validation {
    condition     = var.replicas >= 2
    error_message = "Two copies at least, or /whoami has nothing to show."
  }
}

variable "edge_network" {
  type    = string
  default = "catshop-edge"
}

variable "db_password" {
  type      = string
  sensitive = true
  validation {
    condition     = can(regex("^[A-Za-z0-9]{16,}$", var.db_password))
    error_message = "DB_PASSWORD must be 16+ letters and digits: it goes into a postgresql:// URL as is."
  }
}

variable "app_secret" {
  type      = string
  sensitive = true
  validation {
    condition     = length(var.app_secret) >= 16
    error_message = "APP_SECRET is empty or short: is the environment secret set?"
  }
}

variable "cat_greeting" {
  type = string
  validation {
    condition     = length(var.cat_greeting) > 0
    error_message = "CAT_GREETING is empty: is the environment variable set?"
  }
}

variable "log_level" {
  type    = string
  default = "info"
}

variable "cats_per_page" {
  type    = number
  default = 3
}
