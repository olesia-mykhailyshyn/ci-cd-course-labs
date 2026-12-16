variable "docker_host" {
  type    = string
  default = "unix:///var/run/docker.sock"
}

variable "image" {
  type = string
}

variable "db_password" {
  type      = string
  sensitive = true
}

variable "app_secret" {
  type      = string
  sensitive = true
}

variable "cat_greeting" {
  type = string
}
