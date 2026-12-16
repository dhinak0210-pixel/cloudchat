output "instance_id" {
  description = "EC2 instance ID (populated only if provisioned in a future authorized deployment)."
  value       = aws_instance.cloudchat.id
}

output "security_group_id" {
  description = "Security group ID protecting the CloudChat host."
  value       = aws_security_group.cloudchat_ec2.id
}

output "iam_role_arn" {
  description = "IAM role ARN attached to the EC2 instance for SSM Session Manager."
  value       = aws_iam_role.ec2_role.arn
}

output "redis_ebs_volume_id" {
  description = "Encrypted EBS volume ID reserved for persistent Redis AOF data."
  value       = aws_ebs_volume.redis_data.id
}

output "public_ip" {
  description = "EC2 public IPv4 address (note: AWS bills public IPv4 hourly outside Free Tier)."
  value       = aws_instance.cloudchat.public_ip
}
