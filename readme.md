# FastAPI on AWS ECS — Onboarding Project

A hands-on onboarding project demonstrating how to build, containerize, and deploy
a Python REST API to AWS using ECS Fargate, ECR, and an Application Load Balancer,
with all infrastructure managed as code via Pulumi.

---

## What We Built

A production-style REST API deployment on AWS with the following stack:

```
FastAPI (Python)  →  Docker  →  ECR  →  ECS Fargate  →  ALB  →  Internet
                                                   ↓
                                            CloudWatch Logs
```

---

## Project Structure

```
ecs-fastapi-app/
├── app/
│   ├── main.py            # FastAPI application (REST endpoints)
│   ├── requirements.txt   # App dependencies (fastapi, uvicorn)
│   └── Dockerfile         # Multi-stage Docker build
└── infra/
    ├── __main__.py        # Pulumi program — all AWS infrastructure
    ├── Pulumi.yaml        # Pulumi project definition
    ├── Pulumi.dev.yaml    # Dev stack config (cpu, memory, task count)
    └── requirements.txt   # Pulumi dependencies
```

---

## AWS Services Used

| Service | Purpose |
|---------|---------|
| **ECR** (Elastic Container Registry) | Private Docker image registry |
| **ECS** (Elastic Container Service) | Runs and manages containers |
| **Fargate** | Serverless compute for containers (no EC2 to manage) |
| **ALB** (Application Load Balancer) | Distributes traffic across tasks, runs health checks |
| **IAM** | Execution role (pull image, write logs) + Task role (app AWS calls) |
| **CloudWatch** | Container log storage and monitoring |
| **VPC + Security Groups** | Network isolation and firewall rules |

---

## API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| GET | `/` | Root — basic hello response |
| GET | `/health` | Health check — used by ALB every 30s |
| GET | `/info` | Runtime info — shows container ID and region |
| GET | `/items/{id}` | Get item by ID with optional name query param |
| POST | `/items` | Create item with JSON body |
| GET | `/docs` | Swagger UI — auto-generated API documentation |

---

## Infrastructure Overview

### Security Groups (Network Firewall)
Two security groups form a chain of trust:
- `alb-sg` — allows port 80 from the internet (`0.0.0.0/0`)
- `ecs-sg` — allows port 8000 **only from `alb-sg`** (containers not directly reachable)

### IAM Roles (Permissions)
Two separate roles following least-privilege principle:
- **Execution Role** — used by AWS to pull the Docker image from ECR and ship logs to CloudWatch
- **Task Role** — used by your application code for any AWS SDK calls (S3, Secrets Manager, etc.)

### ALB Components (Traffic Routing)
Three resources that work together:
- **Load Balancer** — public-facing, spans multiple AZs, has the DNS name
- **Target Group** — pool of ECS task IPs, runs `/health` checks every 30s
- **Listener** — rule that says "port 80 traffic → forward to target group"

### ECS Service (Container Orchestration)
- Runs 2 Fargate tasks at all times (desired count)
- Rolling deploys: starts new tasks before stopping old ones (zero downtime)
- Auto-replaces unhealthy tasks detected by ALB health checks

---

## Key Concepts Learned

### Infrastructure as Code with Pulumi
- Write AWS infrastructure in Python — same language as the app
- `pulumi preview` — dry run, shows what will change (like `terraform plan`)
- `pulumi up` — deploy changes, only touches what changed
- `pulumi destroy` — tear down all resources cleanly
- Stack configs (`Pulumi.dev.yaml`) — environment-specific values without hardcoding

### Docker & ECR
- Multi-stage Dockerfile keeps final image small and secure
- Non-root user inside container is a security baseline requirement
- Pulumi builds and pushes the image to ECR automatically as part of `pulumi up`
- ECR uses temporary tokens (12hr) derived from your IAM credentials — no separate Docker login needed

### ECS Fargate
- No EC2 instances to manage — AWS handles the underlying compute
- Task Definition = blueprint (image, CPU, memory, ports, env vars, logging)
- Service = keeps N tasks running, handles rolling deploys and self-healing
- `target_type="ip"` is required for Fargate (not `instance`)

### Networking
- ALB must span at least 2 subnets in 2 different Availability Zones
- Security groups reference each other (not just CIDRs) for tighter access control
- `assign_public_ip=True` needed in default VPC; use `False` with private subnets + NAT Gateway in production

### Debugging & Operations
- CloudTrail records every API action — use it to audit who changed/deleted resources
- CloudWatch log groups stream container stdout/stderr in real time
- `pulumi refresh` syncs state after partial failures
- Default VPC subnets can be deleted and recreated with `aws ec2 create-default-subnet`

---

## Deployment Commands

```bash
# Setup (first time)
cd infra
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
pulumi login --local
pulumi stack init dev

# Deploy
pulumi preview          # dry run
pulumi up               # deploy

# Test
curl $(pulumi stack output app_url)/health
curl $(pulumi stack output app_url)/info
aws logs tail $(pulumi stack output cloudwatch_log_group) --follow --region us-east-2

# Teardown
pulumi destroy
```

---# FastAPI on AWS ECS — Onboarding Project

A hands-on onboarding project demonstrating how to build, containerize, and deploy
a Python REST API to AWS using ECS Fargate, ECR, and an Application Load Balancer,
with all infrastructure managed as code via Pulumi.

---

## What We Built

A production-style REST API deployment on AWS with the following stack:

```
FastAPI (Python)  →  Docker  →  ECR  →  ECS Fargate  →  ALB  →  Internet
                                                   ↓
                                            CloudWatch Logs
```

---

## Project Structure

```
ecs-fastapi-app/
├── app/
│   ├── main.py            # FastAPI application (REST endpoints)
│   ├── requirements.txt   # App dependencies (fastapi, uvicorn)
│   └── Dockerfile         # Multi-stage Docker build
└── infra/
    ├── __main__.py        # Pulumi program — all AWS infrastructure
    ├── Pulumi.yaml        # Pulumi project definition
    ├── Pulumi.dev.yaml    # Dev stack config (cpu, memory, task count)
    └── requirements.txt   # Pulumi dependencies
     
```

---

## AWS Services Used

| Service | Purpose |
|---------|---------|
| **ECR** (Elastic Container Registry) | Private Docker image registry |
| **ECS** (Elastic Container Service) | Runs and manages containers |
| **Fargate** | Serverless compute for containers (no EC2 to manage) |
| **ALB** (Application Load Balancer) | Distributes traffic across tasks, runs health checks |
| **IAM** | Execution role (pull image, write logs) + Task role (app AWS calls) |
| **CloudWatch** | Container log storage and monitoring |
| **VPC + Security Groups** | Network isolation and firewall rules |

---

## API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| GET | `/` | Root — basic hello response |
| GET | `/health` | Health check — used by ALB every 30s |
| GET | `/info` | Runtime info — shows container ID and region |
| GET | `/items/{id}` | Get item by ID with optional name query param |
| POST | `/items` | Create item with JSON body |
| GET | `/docs` | Swagger UI — auto-generated API documentation |

---

## Infrastructure Overview

### Security Groups (Network Firewall)
Two security groups form a chain of trust:
- `alb-sg` — allows port 80 from the internet (`0.0.0.0/0`)
- `ecs-sg` — allows port 8000 **only from `alb-sg`** (containers not directly reachable)

### IAM Roles (Permissions)
Two separate roles following least-privilege principle:
- **Execution Role** — used by AWS to pull the Docker image from ECR and ship logs to CloudWatch
- **Task Role** — used by your application code for any AWS SDK calls (S3, Secrets Manager, etc.)

### ALB Components (Traffic Routing)
Three resources that work together:
- **Load Balancer** — public-facing, spans multiple AZs, has the DNS name
- **Target Group** — pool of ECS task IPs, runs `/health` checks every 30s
- **Listener** — rule that says "port 80 traffic → forward to target group"

### ECS Service (Container Orchestration)
- Runs 2 Fargate tasks at all times (desired count)
- Rolling deploys: starts new tasks before stopping old ones (zero downtime)
- Auto-replaces unhealthy tasks detected by ALB health checks

---

## Key Concepts Learned

### Infrastructure as Code with Pulumi
- Write AWS infrastructure in Python — same language as the app
- `pulumi preview` — dry run, shows what will change (like `terraform plan`)
- `pulumi up` — deploy changes, only touches what changed
- `pulumi destroy` — tear down all resources cleanly
- Stack configs (`Pulumi.dev.yaml`) — environment-specific values without hardcoding

### Docker & ECR
- Multi-stage Dockerfile keeps final image small and secure
- Non-root user inside container is a security baseline requirement
- Pulumi builds and pushes the image to ECR automatically as part of `pulumi up`
- ECR uses temporary tokens (12hr) derived from your IAM credentials — no separate Docker login needed

### ECS Fargate
- No EC2 instances to manage — AWS handles the underlying compute
- Task Definition = blueprint (image, CPU, memory, ports, env vars, logging)
- Service = keeps N tasks running, handles rolling deploys and self-healing
- `target_type="ip"` is required for Fargate (not `instance`)

### Networking
- ALB must span at least 2 subnets in 2 different Availability Zones
- Security groups reference each other (not just CIDRs) for tighter access control
- `assign_public_ip=True` needed in default VPC; use `False` with private subnets + NAT Gateway in production

### Debugging & Operations
- CloudTrail records every API action — use it to audit who changed/deleted resources
- CloudWatch log groups stream container stdout/stderr in real time
- `pulumi refresh` syncs state after partial failures
- Default VPC subnets can be deleted and recreated with `aws ec2 create-default-subnet`

---

## Deployment Commands

```bash
# Setup (first time)
cd infra
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
pulumi login --local
pulumi stack init dev

# Deploy
pulumi preview          # dry run
pulumi up               # deploy
pulumi stack export --stack alpha > state.json

# Test
curl $(pulumi stack output app_url)/health
curl $(pulumi stack output app_url)/info
aws logs tail $(pulumi stack output cloudwatch_log_group) --follow --region us-east-2

# Teardown
pulumi destroy
```

---

## Production Hardening (Next Steps)

- **HTTPS** — Add ACM certificate + HTTPS listener on port 443
- **Custom VPC** — Private subnets + NAT Gateway instead of default VPC
- **Secrets Manager** — Pull DB passwords and API keys into task definition
- **Auto Scaling** — Scale task count based on CPU/memory metrics
- **CI/CD** — Run `pulumi up` from GitHub Actions on push to `main`
- **Multi-environment** — Separate `Pulumi.staging.yaml` and `Pulumi.prod.yaml` stacks

