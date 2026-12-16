# CloudChat AWS EC2 Deployment Preparation Guide

> **Strict Zero-Cost Status:** Under CloudChat's ₹0 budget policy, **no AWS infrastructure has been provisioned**. All Terraform code in `infrastructure/terraform/` has been statically formatted and validated only.

---

## 1. Target AWS Architecture

```
Internet (HTTPS 443 / WSS)
   |
   v
EC2 Security Group (Ports 80, 443 only; Flask 5000 & Redis 6379 private)
   |
   v
Nginx Reverse Proxy (TLS 1.2/1.3 termination + WebSocket Upgrade + /metrics blocked)
   |
   v
Docker Compose: CloudChat Flask-SocketIO (127.0.0.1:5000, non-root user)
   |
   v
Docker Compose: Redis 7 (internal bridge network, AOF enabled)
   |
   v
Encrypted EBS gp3 Volume (10 GiB persistent data volume + 20 GiB root)
```

---

## 2. IAM & Authentication Design

- **Zero Long-Lived Keys:** No IAM Access Keys (`AWS_ACCESS_KEY_ID` / `AWS_SECRET_ACCESS_KEY`) are used.
- **GitHub Actions OIDC:** `.github/workflows/deploy.yml` uses `aws-actions/configure-aws-credentials@v4` with `id-token: write` to assume a short-lived IAM role.
- **EC2 Session Manager (SSM):** `security.tf` attaches `AmazonSSMManagedInstanceCore` to the EC2 instance role so operators can manage the instance without opening SSH port 22.
- **IMDSv2 Enforced:** `http_tokens = "required"` prevents SSRF attacks from reading instance metadata tokens.

---

## 3. Expected AWS Resources & Estimated Cost (If Provisioned Later)

| Resource | Terraform Block | Estimated Cost (Outside Free Tier) | Notes |
| :--- | :--- | :--- | :--- |
| EC2 Instance (`t3.micro`) | `aws_instance.cloudchat` | ~$7.50–$9.50 / month | 750 hrs/month Free Tier only for eligible new accounts (12 mos) |
| Public IPv4 Address | `associate_public_ip_address = true` | ~$3.60 / month ($0.005/hr) | AWS charges for public IPv4 addresses |
| Root EBS (`gp3`, 20 GiB) | `root_block_device` | ~$1.60 / month | Encrypted GP3 |
| Redis Data EBS (`gp3`, 10 GiB) | `aws_ebs_volume.redis_data` | ~$0.80 / month | Encrypted GP3 for Redis AOF persistence |
| Security Group & IAM Role | `aws_security_group`, `aws_iam_role` | $0.00 | No direct charge |
| ALB / NAT Gateway / RDS / ElastiCache | **Omitted** | $0.00 | Intentionally excluded to avoid $16–$50+/month fixed costs |

---

## 4. Future Deployment Steps (Only When Budget Is Explicitly Authorized)

1. Configure an AWS Zero-Spend Budget alert in AWS Billing Console.
2. Create an IAM OIDC Identity Provider for `token.actions.githubusercontent.com` and scope trust policy to your repository/environment.
3. Run `terraform init` and `terraform plan` (review every resource before approving `terraform apply`).
4. Attach and mount the `/dev/xvdf` EBS volume to `/var/lib/docker/volumes/cloudchat_redis_data/_data` (or configure Docker volume driver).
5. Copy `infrastructure/nginx/cloudchat.conf` to `/etc/nginx/sites-available/cloudchat.conf`, enable it, and run `certbot --nginx -d <your-domain>`.
6. Create `/opt/cloudchat/.env` with a strong `SECRET_KEY` and `CORS_ALLOWED_ORIGINS=https://<your-domain>`, then run `bash scripts/deploy-ec2.sh`.
7. Tear down immediately after demonstration with `terraform destroy` and verify zero running instances or unattached EBS volumes remain.
