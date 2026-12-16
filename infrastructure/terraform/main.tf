data "aws_ami" "ubuntu_2404" {
  most_recent = true
  owners      = ["099720109477"] # Canonical

  filter {
    name   = "name"
    values = ["ubuntu/images/hvm-ssd-gp3/ubuntu-noble-24.04-amd64-server-*"]
  }

  filter {
    name   = "virtualization-type"
    values = ["hvm"]
  }
}

resource "aws_instance" "cloudchat" {
  ami                         = var.ami_id != "" ? var.ami_id : data.aws_ami.ubuntu_2404.id
  instance_type               = var.instance_type
  subnet_id                   = var.subnet_id != "" ? var.subnet_id : null
  vpc_security_group_ids      = [aws_security_group.cloudchat_ec2.id]
  iam_instance_profile        = aws_iam_instance_profile.ec2_profile.name
  key_name                    = var.ssh_key_name != "" ? var.ssh_key_name : null
  associate_public_ip_address = true

  metadata_options {
    http_endpoint               = "enabled"
    http_tokens                 = "required" # Enforce IMDSv2
    http_put_response_hop_limit = 1
  }

  root_block_device {
    volume_type           = "gp3"
    volume_size           = var.root_volume_size_gb
    encrypted             = true
    delete_on_termination = true
  }

  user_data = <<-EOF
    #!/usr/bin/env bash
    set -euo pipefail
    apt-get update -y
    apt-get install -y docker.io docker-compose-v2 nginx certbot python3-certbot-nginx
    systemctl enable --now docker
    systemctl enable --now nginx
    mkdir -p /opt/cloudchat /mnt/cloudchat-redis

    # Idempotent format and mount of dedicated Redis EBS volume (/dev/xvdf)
    if [ -b /dev/xvdf ]; then
      if ! blkid /dev/xvdf >/dev/null 2>&1; then
        mkfs.ext4 -F /dev/xvdf
      fi
      if ! mountpoint -q /mnt/cloudchat-redis; then
        mount /dev/xvdf /mnt/cloudchat-redis
      fi
      if ! grep -q "/mnt/cloudchat-redis" /etc/fstab; then
        echo "/dev/xvdf /mnt/cloudchat-redis ext4 defaults,nofail 0 2" >> /etc/fstab
      fi
    fi
  EOF

  tags = {
    Name = "${var.project_name}-${var.environment}-host"
  }
}

resource "aws_ebs_volume" "redis_data" {
  availability_zone = aws_instance.cloudchat.availability_zone
  size              = var.data_volume_size_gb
  type              = "gp3"
  encrypted         = true

  tags = {
    Name = "${var.project_name}-${var.environment}-redis-ebs"
  }
}

resource "aws_volume_attachment" "redis_data_attach" {
  device_name = "/dev/xvdf"
  volume_id   = aws_ebs_volume.redis_data.id
  instance_id = aws_instance.cloudchat.id
}
