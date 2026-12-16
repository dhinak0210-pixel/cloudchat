variable "aws_region" {
  description = "AWS region for future deployment preparation."
  type        = string
  default     = "ap-south-1"
}

variable "project_name" {
  description = "Project identifier used in resource names and tags."
  type        = string
  default     = "cloudchat"
}

variable "environment" {
  description = "Deployment environment label (e.g., staging, prod)."
  type        = string
  default     = "staging"
}

variable "vpc_id" {
  description = "Target VPC ID where the EC2 security group will be created."
  type        = string
  default     = ""
}

variable "subnet_id" {
  description = "Target public subnet ID for EC2 placement."
  type        = string
  default     = ""
}

variable "instance_type" {
  description = "EC2 instance type (Free Tier eligible where applicable: t3.micro/t2.micro)."
  type        = string
  default     = "t3.micro"
}

variable "ami_id" {
  description = "Optional explicit AMI ID; defaults to latest Ubuntu 24.04 LTS AMI."
  type        = string
  default     = ""
}

variable "root_volume_size_gb" {
  description = "Encrypted root EBS volume size in GiB."
  type        = number
  default     = 20
}

variable "data_volume_size_gb" {
  description = "Encrypted EBS volume size in GiB dedicated to Redis AOF persistence."
  type        = number
  default     = 10
}

variable "enable_ssh" {
  description = "Whether to open port 22. False by default; AWS SSM Session Manager is preferred."
  type        = bool
  default     = false
}

variable "trusted_ssh_cidr" {
  description = "Single trusted IP/CIDR allowed for SSH when enable_ssh=true (never 0.0.0.0/0)."
  type        = string
  default     = ""

  validation {
    condition     = var.trusted_ssh_cidr == "" || (var.trusted_ssh_cidr != "0.0.0.0/0" && can(cidrhost(var.trusted_ssh_cidr, 0)))
    error_message = "trusted_ssh_cidr must be empty or a valid non-global CIDR (never 0.0.0.0/0)."
  }
}

variable "allowed_https_cidrs" {
  description = "CIDR blocks permitted to access HTTP/HTTPS endpoints on Nginx."
  type        = list(string)
  default     = ["0.0.0.0/0"]
}

variable "ssh_key_name" {
  description = "Optional EC2 key pair name (leave empty when using SSM Session Manager)."
  type        = string
  default     = ""
}
