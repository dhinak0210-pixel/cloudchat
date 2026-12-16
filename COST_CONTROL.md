# CloudChat Zero-Cost Control Policy & Safety Gate

## 1. Strict ₹0 Budget Policy

CloudChat is engineered as an enterprise-grade real-time chat application with a **strict ₹0 (zero rupee / $0.00) operational budget**:

- **No AWS Resource Provisioning:** No EC2 instances, Application Load Balancers, NAT Gateways, Elastic IPs, RDS databases, ElastiCache clusters, CloudWatch paid metrics/logs, or S3 storage buckets may be created.
- **No `terraform apply` or `terraform destroy`:** Terraform is restricted exclusively to static formatting (`terraform fmt -check`) and validation (`terraform validate`).
- **No Paid APIs or External SaaS:** Zero paid APIs, zero third-party commercial SaaS dependencies, and zero long-lived AWS credentials.
- **Local-First Runtime:** All execution, testing, Redis persistence, and containerization run locally on the workstation via Python `.venv`, Docker, and Docker Compose.

---

## 2. Deployment Safety Gate (Mandatory Checklist Before Any Cloud Action)

Before **any** future AWS action is ever authorized outside this ₹0 build, the operator or agent must execute this 5-step safety gate:

1. **Identify Exact AWS Resources:** List every resource type, count, instance size, and storage volume in the Terraform plan.
2. **Analyze Charge Risk:** Determine whether each resource is always-free, 12-month Free Tier eligible (and whether the account still has Free Tier eligibility), or immediately billable:
   - `aws_instance` (`t3.micro` / `t2.micro`): **Billable** outside Free Tier (~$8–$10/month + data transfer).
   - `aws_ebs_volume` (`gp3` 8–20 GB): **Billable** outside Free Tier (~$0.08/GB-month).
   - `aws_eip` (if attached/unattached): **Billable** under AWS public IPv4 pricing ($0.005/hour ≈ $3.60/month per public IPv4!).
   - `aws_lb` (ALB) / `aws_nat_gateway`: **Strictly prohibited** (~$16–$32+/month each plus LCU/GB fees).
   - `CloudWatch Logs / Custom Metrics`: **Billable** beyond free ingestion/metric quotas.
3. **Explain Billing Risk:** Remember that an **AWS Budget Alert is NOT a spending limit**—it only sends notifications after charges have already accrued.
4. **Halt on Non-Zero Risk:** Stop immediately if ₹0 cost cannot be guaranteed.
5. **Require Explicit Written Approval:** Never proceed with provisioning without explicit human authorization.

---

## 3. Local Zero-Cost Execution Commands

Run CloudChat completely free on your local machine:

```bash
# Start Redis + Flask-SocketIO locally via Docker Compose
docker compose up -d --build

# Check health & logs
docker compose ps
docker compose logs -f

# Stop containers WITHOUT deleting persistent Redis data volume
docker compose down
```

---

## 4. GitHub Actions Usage Monitoring

- Public GitHub repositories receive free standard Linux runner minutes.
- For private repositories, free accounts have a monthly minute quota (e.g., 2,000 minutes/month on GitHub Free).
- All workflows in `.github/workflows/` use lightweight `ubuntu-latest` runners, pin actions, avoid unnecessary scheduled cron triggers, and disable AWS deployment by default (`deploy.yml` is `workflow_dispatch` only with an explicit `confirm_aws_deployment` guard).

---

## 5. AWS Billing & Cleanup Guidance (If Ever Deployed Later)

1. Configure **AWS Budgets** with a Zero-Spend / $0.01 threshold alert and email/SNS notification before touching any cloud service.
2. Inspect **AWS Cost Explorer** daily while any sandbox resource exists.
3. Tear down all resources immediately after a demonstration:
   ```bash
   cd infrastructure/terraform
   terraform destroy
   ```
4. Verify in the AWS Console (EC2, VPC, EBS Volumes, Snapshots, IAM) that zero running instances, unattached EBS volumes, or public IPv4 addresses remain.
