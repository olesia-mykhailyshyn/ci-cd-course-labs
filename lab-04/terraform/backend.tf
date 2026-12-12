terraform {
  backend "http" {
    address        = "https://grizik.tech/tfstate/olesia-mykhailyshyn/lab-04"
    lock_address   = "https://grizik.tech/tfstate/olesia-mykhailyshyn/lab-04/lock"
    unlock_address = "https://grizik.tech/tfstate/olesia-mykhailyshyn/lab-04/lock"
    lock_method    = "POST"
    unlock_method  = "DELETE"
    retry_wait_min = 5
  }
}
